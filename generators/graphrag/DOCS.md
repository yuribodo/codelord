# GraphRAG — Code Documentation

Technical documentation of each module in the codelord GraphRAG pipeline.
Explains what each file does, how it works internally, and how the pieces connect.

---

## Table of Contents

1. [Architecture overview](#1-architecture-overview)
2. [db_schema.py — Database](#2-db_schemapy--database)
3. [loader.py — Stage 1: Load notes](#3-loaderpy--stage-1-load-notes)
4. [chunker.py — Stage 2: Split into chunks](#4-chunkerpy--stage-2-split-into-chunks)
5. [extractor.py — Stage 3: Extract entities via LLM](#5-extractorpy--stage-3-extract-entities-via-llm)
6. [graph_builder.py — Stage 4: Build the graph](#6-graph_builderpy--stage-4-build-the-graph)
7. [community.py — Stage 5: Detect communities](#7-communitypy--stage-5-detect-communities)
8. [summarizer.py — Stage 6: Summarize communities](#8-summarizerpy--stage-6-summarize-communities)
9. [embedder.py — Stage 7: Generate vectors](#9-embedderpy--stage-7-generate-vectors)
10. [pipeline.py — Orchestrator](#10-pipelinepy--orchestrator)
11. [query.py — Search engine](#11-querypy--search-engine)
12. [Tests](#12-tests)
13. [Skills (Claude Code integration)](#13-skills-claude-code-integration)

---

## 1. Architecture overview

GraphRAG transforms a vault of markdown notes into a searchable knowledge graph.
There are two separate phases:

**Indexing (offline)** — runs once, costs ~$0.25 for 200 notes:
```
.md notes → loader → chunker → extractor → graph_builder → community → summarizer → embedder
                                  (LLM)                                    (LLM)      (local)
```

**Query (online)** — runs per question, <3 seconds:
```
question → classify → local search (KNN + graph) or global search (MAP-REDUCE)
```

Everything lives in a single SQLite file: `{vault}/.graphrag/index.db`

### Module dependencies

```
db_schema.py  ← all other modules use this (database schema)
     |
loader.py     ← chunker.py (Note → TextUnit)
     |              |
     |         extractor.py (TextUnit → Entity, Relationship)
     |              |
     +-----> graph_builder.py (Entity + Relationship + Note → graph in SQLite)
                    |
              community.py (SQLite graph → Leiden communities)
                    |
              summarizer.py (communities → LLM-generated summaries)
                    |
              embedder.py (everything → 384-dim vectors in sqlite-vec)
                    |
              pipeline.py (connects everything in the right order)
                    |
              query.py (searches the built index)
```

---

## 2. db_schema.py — Database

**File:** `generators/graphrag/db_schema.py`
**Role:** Defines the database schema and provides a function to open a connection with sqlite-vec loaded.

### open_db(db_path) → Connection

```python
def open_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.enable_load_extension(True)  # Required before loading extensions
    sqlite_vec.load(conn)             # Loads the vector extension
    conn.execute("PRAGMA journal_mode=WAL")   # Write-Ahead Log = better concurrency
    conn.execute("PRAGMA foreign_keys=ON")    # Enables foreign keys (off by default in SQLite)
    return conn
```

**Why `enable_load_extension(True)`?**
SQLite blocks extensions by default as a security measure. Without this line, `sqlite_vec.load()` fails with "not authorized". This was a bug that surfaced in tests and was fixed.

**Why WAL?**
WAL (Write-Ahead Logging) allows simultaneous reads and writes. Without WAL, any write blocks all reads. Since the pipeline may run while queries are happening, WAL prevents locks.

### create_schema(db_path)

Creates 8 tables:

| Table | Type | What it stores |
|-------|------|----------------|
| `nodes` | regular | Graph entities (JWT, Redis, etc). Each node has name, type, description, and which community it belongs to (L0/L1/L2) |
| `edges` | regular | Connections between entities. Can be LLM-extracted relationships or wiki-links (weight 2.0) |
| `communities` | regular | Clusters of related nodes, with LLM-generated summaries |
| `chunks` | regular | Text pieces from the original notes |
| `index_meta` | regular | Metadata: version, last run, counts |
| `entity_embeddings` | vec0 virtual | 384-dim vectors of entity descriptions |
| `community_embeddings` | vec0 virtual | 384-dim vectors of community summaries |
| `chunk_embeddings` | vec0 virtual | 384-dim vectors of chunk texts |

**vec0 tables** are sqlite-vec virtual tables. They enable similarity search:
```sql
SELECT entity_id, distance
FROM entity_embeddings
WHERE embedding MATCH ?    -- ? is the query vector serialized as bytes
ORDER BY distance
LIMIT 5
```
This finds the 5 nearest vectors to the query vector. `distance` is Euclidean distance (lower = more similar).

---

## 3. loader.py — Stage 1: Load notes

**File:** `generators/graphrag/loader.py`
**Role:** Reads all `.md` files from the vault and extracts metadata.

### Dataclass Note

```python
@dataclass
class Note:
    id: str              # sha256(path)[:8] — deterministic ID
    path: str            # path relative to vault ("auth-jwt.md")
    title: str           # first # H1 or filename
    body: str            # body without frontmatter
    frontmatter: dict    # YAML between --- and --- at the start
    outgoing_links: List[str]  # targets of [[wiki-links]]
    mtime: float         # file modification timestamp
```

### Three pre-compiled regexes

```python
_WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
# Captures content inside [[ ]]. E.g.: "[[auth-jwt]]" → "auth-jwt"

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
# Captures the YAML block between --- at the start of the file. re.DOTALL makes . match \n

_H1_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)
# Captures the first line starting with "# ". re.MULTILINE makes ^ match line start
```

### _parse_frontmatter(text) → (dict, body)

```python
def _parse_frontmatter(text):
    match = _FRONTMATTER_RE.match(text)  # .match() only matches at the START of text
    if not match:
        return {}, text  # no frontmatter: return empty dict + full text

    fm = yaml.safe_load(match.group(1))  # parse the YAML
    body = text[match.end():]            # grab everything AFTER the frontmatter
    return fm, body
```

Example input:
```markdown
---
tags: [security, auth]
created: 2024-01-15
---

# JWT Authentication
Note body here...
```

Output: `({"tags": ["security", "auth"], "created": "2024-01-15"}, "\n# JWT Authentication\nBody...")`

### _note_id(path) → str

```python
def _note_id(path):
    return hashlib.sha256(path.encode()).hexdigest()[:8]
```

Generates an 8-character hex ID from the path. Deterministic: same path = same ID always.
E.g.: `"auth-jwt.md"` → `"a3f2b1c8"`

### load_vault(vault_path, since=0.0) → List[Note]

```python
for md_file in vault.rglob("*.md"):     # recursively find all .md files
    rel = md_file.relative_to(vault)
    if rel.parts[0] == ".graphrag":       # skip the index folder
        continue
    mtime = md_file.stat().st_mtime       # modification timestamp
    if since > 0 and mtime <= since:      # incremental filtering
        continue
```

**Incremental:** if `since > 0`, only returns notes modified after that timestamp. This allows re-indexing only what changed.

**Path normalization:** `str(rel).replace("\\", "/")` — converts Windows `\` to `/` for consistent IDs across platforms.

---

## 4. chunker.py — Stage 2: Split into chunks

**File:** `generators/graphrag/chunker.py`
**Role:** Splits long notes into ~800 token pieces for LLM processing.

### Why chunk?

The LLM needs to process each piece to extract entities. If the note is too large:
- The LLM may "forget" information from the beginning
- Token cost is higher
- Extraction becomes less precise

800 tokens is the sweet spot: large enough to maintain context, small enough for precise extraction.

### Dataclass TextUnit

```python
@dataclass
class TextUnit:
    id: str           # sha256("{note_id}:{position}")[:12]
    note_id: str      # ID of the source note
    note_path: str    # path of the source note
    text: str         # chunk text
    position: int     # chunk index within the note (0, 1, 2...)
    token_count: int  # how many tokens this chunk has
```

### Tokenizer

```python
_ENCODING = None

def _get_encoding():
    global _ENCODING
    if _ENCODING is None:
        _ENCODING = tiktoken.get_encoding("cl100k_base")
    return _ENCODING
```

Uses `cl100k_base` — the same tokenizer as GPT-4/Claude models. The global variable avoids reloading the tokenizer on each call (lazy singleton).

**Why tiktoken and not `len(text.split())`?**
Because `split()` counts words, not tokens. The LLM counts tokens. "authentication" is 1 word but can be 2-3 tokens. Precise counting avoids exceeding the LLM's limit.

### Sliding window algorithm

```python
if total <= max_tokens:
    # Short note: single chunk, no splitting
    chunks.append(...)
else:
    position = 0
    start = 0
    while start < total:
        end = min(start + max_tokens, total)        # grab up to 800 tokens
        chunk_tokens = tokens[start:end]
        text = enc.decode(chunk_tokens)              # convert tokens back to text

        chunks.append(TextUnit(...))

        position += 1
        start += max_tokens - overlap                # advance 700 tokens (800 - 100 overlap)
        if end == total:                             # reached the end
            break
```

**Overlap:** the last 100 tokens of chunk N appear at the start of chunk N+1. This prevents entities at the boundary between two chunks from being lost.

Visual example (tokens):
```
Note with 1800 tokens:
Chunk 0: [0 ................ 800]
Chunk 1:              [700 ................ 1500]
Chunk 2:                            [1400 ........ 1800]
                       ^^^                 ^^^
                     overlap             overlap
```

---

## 5. extractor.py — Stage 3: Extract entities via LLM

**File:** `generators/graphrag/extractor.py`
**Role:** Sends each chunk to Claude Haiku and extracts entities + relationships.

### Dataclasses

```python
@dataclass
class Entity:
    name: str              # "JWT", "Redis", "RS256"
    type: str              # pattern|decision|technology|concept|project|person
    description: str       # "JSON Web Token for stateless authentication"
    source_chunk_id: str   # which chunk it came from

@dataclass
class Relationship:
    source_name: str       # "JWT"
    target_name: str       # "Redis"
    description: str       # "JWT tokens are cached in Redis"
    source_chunk_id: str   # which chunk it came from
```

### The prompt

The prompt asks the LLM to return structured data in pipe-delimited format:

```
ENTITIES:
JWT | technology | JSON Web Token for stateless authentication
Redis | technology | In-memory data store

RELATIONSHIPS:
JWT | cached_in | Redis | Validated tokens are cached in Redis
```

**Why pipe-delimited and not JSON?**
- Simpler and more robust parsing
- Fewer tokens in the response (JSON spends tokens on `{`, `"`, etc)
- More tolerant of LLM errors (one malformed line doesn't break everything)

### _parse_response(text, chunk_id) → (entities, relationships)

```python
lines = text.strip().split("\n")
section = None                           # tracks which section we're in

for line in lines:
    if line.upper().startswith("ENTITIES:"):
        section = "entities"             # from here on, lines are entities
        rest = line[len("ENTITIES:"):].strip()
        if rest.lower() == "none":
            section = None               # "ENTITIES: none" → skip
        continue
    elif line.upper().startswith("RELATIONSHIPS:"):
        section = "relationships"        # switch section
        continue

    if section == "entities":
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 3:              # needs at least NAME | TYPE | DESC
            entity_type = parts[1].lower()
            if entity_type not in VALID_TYPES:
                entity_type = "concept"  # invalid type → fallback to "concept"
            entities.append(Entity(...))
```

**Simple state machine:** a `section` variable tracks whether we're reading entities or relationships. Lines outside these sections are ignored. Malformed lines (fewer than 3 parts after splitting by `|`) are also silently ignored.

### extract_from_chunk(chunk, client, db_path, max_retries) → (entities, relationships)

```python
# 1. Idempotency check
if db_path:
    conn = sqlite3.connect(db_path)
    existing = conn.execute("SELECT 1 FROM chunks WHERE id = ?", (chunk.id,)).fetchone()
    if existing:
        return [], []    # already processed, don't call the LLM
```

**Idempotency:** before calling the LLM (which costs money), checks if this chunk was already processed. If chunk.id is already in the `chunks` table, returns empty lists without making an API call. This allows re-running the pipeline without reprocessing what's already done.

```python
# 2. LLM call with retry
last_error = None
for attempt in range(max_retries):      # 3 attempts
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20241022",
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
        return _parse_response(text, chunk.id)
    except Exception as e:
        last_error = e
        if attempt < max_retries - 1:
            time.sleep(2**attempt)       # backoff: 1s, 2s, 4s
raise last_error
```

**Exponential backoff:** if the API fails (rate limit, timeout), waits 1s, then 2s, then 4s. After 3 failures, raises the exception. `2**attempt` produces: `2^0=1`, `2^1=2`, `2^2=4`.

---

## 6. graph_builder.py — Stage 4: Build the graph

**File:** `generators/graphrag/graph_builder.py`
**Role:** Combines extracted entities, deduplicates, adds wiki-links as edges, and persists to SQLite.

### _node_id(name) → str

```python
def _node_id(name):
    return hashlib.sha256(name.lower().encode()).hexdigest()[:12]
```

12-char ID based on the lowercase name. `"JWT"` and `"jwt"` generate the same ID — essential for deduplication.

### _dedup_entities(entities) → List[dict]

Deduplication at two levels:

```python
for e in entities:
    key = e.name.lower().strip()

    # Level 1: Exact case-insensitive match
    if key in merged:
        merged[key]["descriptions"].append(e.description)
        continue

    # Level 2: Fuzzy match (rapidfuzz)
    for existing_key in list(merged.keys()):
        if fuzz.ratio(key, existing_key) >= 85:     # 85% similarity
            merged[existing_key]["descriptions"].append(e.description)
            matched = True
            break
```

**Level 1 — Exact:** `"JWT"` and `"jwt"` → immediate match, merge.

**Level 2 — Fuzzy:** `"PostgreSQL"` and `"Postgres"` → `fuzz.ratio` calculates the normalized Levenshtein similarity. If >= 85%, considers them the same entity and merges descriptions.

**Description merge:** when two entities are merged, their descriptions are concatenated with ` | `:
```python
desc = " | ".join(dict.fromkeys(data["descriptions"]))
# dict.fromkeys preserves order and removes duplicates
```

### build_graph(entities, relationships, notes, db_path, client)

The full flow:

**1. Insert deduplicated nodes:**
```python
deduped = _dedup_entities(entities)
for node in deduped:
    conn.execute("INSERT OR REPLACE INTO nodes (...) VALUES (...)")
```
`INSERT OR REPLACE` — if the ID already exists, updates it. This ensures idempotency.

**2. Insert relationship edges:**
```python
for rel in relationships:
    source_id = _node_id(rel.source_name.lower().strip())
    target_id = _node_id(rel.target_name.lower().strip())
    # Only insert if both nodes exist
    src = conn.execute("SELECT 1 FROM nodes WHERE id = ?", (source_id,)).fetchone()
    tgt = conn.execute("SELECT 1 FROM nodes WHERE id = ?", (target_id,)).fetchone()
    if src and tgt:
        conn.execute("INSERT OR REPLACE INTO edges ...")
```

**3. Wiki-links become automatic edges:**
```python
for note in notes:
    for link in note.outgoing_links:   # e.g.: ["rate-limiting", "session-management"]
        # Create edge with weight 2.0 (stronger than extracted relationships)
        conn.execute("INSERT OR REPLACE INTO edges (..., weight, is_wiki_link) VALUES (..., 2.0, 1)")
```

**Why weight 2.0?** Wiki-links are explicit user intentions ("this note relates to that one"). LLM-extracted relationships have weight 1.0. The higher weight makes Leiden cluster wiki-linked notes more strongly.

**4. Calculate degree:**
```python
for row in conn.execute("SELECT id FROM nodes"):
    degree = conn.execute(
        "SELECT COUNT(*) FROM edges WHERE source_id = ? OR target_id = ?",
        (node_id, node_id)
    ).fetchone()[0]
    conn.execute("UPDATE nodes SET degree = ? WHERE id = ?", (degree, node_id))
```

Degree = number of connections for a node. Nodes with high degree are knowledge "hubs".

---

## 7. community.py — Stage 5: Detect communities

**File:** `generators/graphrag/community.py`
**Role:** Uses the Leiden algorithm to group nodes into hierarchical communities.

### What is the Leiden algorithm?

Leiden is a community detection algorithm for graphs. It finds groups of nodes that are more connected to each other than to the rest of the graph.

**Intuitive example:** in a dev vault, Leiden might find:
- Community "Security": JWT, OAuth, rate-limiting, session-management
- Community "Infrastructure": Docker, Kubernetes, monitoring, deploy
- Community "Data": PostgreSQL, Redis, migrations, cache

### Three resolution levels

```python
RESOLUTIONS = [
    (0, 0.3),   # L0: few large groups (5-10 communities)
    (1, 1.0),   # L1: medium groups (20-40 communities)
    (2, 2.0),   # L2: many small groups (60-100 communities)
]
```

**Low resolution (0.3):** the algorithm prefers few large clusters. L0 captures broad themes ("Security", "Backend").

**High resolution (2.0):** the algorithm creates many small clusters. L2 captures specific sub-themes ("JWT + sessions", "Redis caching", "Docker builds").

### igraph construction

```python
# Create mapping: DB ID → igraph index
node_ids = [n[0] for n in nodes]
node_idx = {nid: i for i, nid in enumerate(node_ids)}
# E.g.: {"a3f2b1c8": 0, "b4c5d6e7": 1, ...}

# Create empty graph with N vertices
g = ig.Graph(n=len(nodes), directed=False)

# Translate DB edges to igraph indices
for src, tgt, w in edges:
    if src in node_idx and tgt in node_idx:
        valid_edges.append((node_idx[src], node_idx[tgt]))
        weights.append(w or 1.0)

g.add_edges(valid_edges)
g.es["weight"] = weights    # weighted edges (wiki-links = 2.0)
```

### Leiden execution

```python
partition = leidenalg.find_partition(
    g,
    leidenalg.RBConfigurationVertexPartition,  # partition type
    resolution_parameter=resolution,            # 0.3, 1.0, or 2.0
    weights="weight",                           # use edge weights
    seed=42,                                    # fixed seed for reproducibility
)
```

`seed=42` ensures that running the algorithm twice with the same data produces exactly the same result. Without it, Leiden has a random component.

### Community hierarchy

```python
# Find parent: which community at the previous level contains the majority of this cluster's nodes
def _find_parent(member_ids, parent_assignments):
    counts = {}
    for nid in member_ids:
        parent = parent_assignments.get(nid)
        counts[parent] = counts.get(parent, 0) + 1
    return max(counts, key=counts.get)    # return the most frequent parent
```

Example:
```
L0-0 (Security)
  ├── L1-0 (Auth)
  │     ├── L2-0 (JWT + sessions)
  │     └── L2-1 (OAuth + tokens)
  └── L1-1 (Network)
        └── L2-2 (rate-limiting + firewall)
```

The parent-child relationship is determined by "majority vote": if 80% of L1-0's nodes are in L0-0, then L0-0 is L1-0's parent.

---

## 8. summarizer.py — Stage 6: Summarize communities

**File:** `generators/graphrag/summarizer.py`
**Role:** Generates natural language summaries for each community, from bottom to top.

### Order: bottom-up

```python
for level in [2, 1, 0]:     # L2 first, L0 last
```

**Why bottom-up?**
- L2 (leaves) are summarized using their own nodes and edges
- L1 and L0 (parents) are summarized using their children's summaries
- If done top-down, parents wouldn't have children's summaries to use

### Leaf summary (L2)

```python
def _summarize_leaf(conn, comm_id, client):
    # 1. Fetch entities in this community
    entities = conn.execute(
        "SELECT name, type, description FROM nodes WHERE community_l2 = ?", (comm_id,)
    ).fetchall()

    # 2. Fetch INTERNAL edges (both nodes in the same community)
    edges = conn.execute(
        "SELECT n1.name, n2.name, e.description FROM edges e "
        "JOIN nodes n1 ON e.source_id = n1.id "
        "JOIN nodes n2 ON e.target_id = n2.id "
        "WHERE e.source_id IN (...) AND e.target_id IN (...)"
    ).fetchall()

    # 3. Build the prompt with entities and relationships
    prompt = LEAF_PROMPT.format(entity_summaries=..., relationship_summaries=...)

    # 4. Claude Sonnet generates the summary (max 200 words)
    response = client.messages.create(model="claude-sonnet-4-6-20250514", ...)
    return response.content[0].text
```

### Parent summary (L0/L1)

```python
def _summarize_parent(conn, comm_id, client):
    # Fetch children's summaries
    children = conn.execute(
        "SELECT summary FROM communities WHERE parent_id = ?", (comm_id,)
    ).fetchall()

    if not children:
        return _summarize_leaf(conn, comm_id, client)  # fallback: treat as leaf

    # Build prompt with children's summaries
    prompt = PARENT_PROMPT.format(child_summaries=...)
    # Claude Sonnet synthesizes (max 150 words — shorter than leaves)
```

### Idempotency

```python
communities = conn.execute(
    "SELECT id FROM communities WHERE level = ? AND (summary IS NULL OR summary = '')",
    (level,)
).fetchall()
```

Only processes communities that DON'T HAVE a summary yet. If run twice, the second time makes zero LLM calls.

---

## 9. embedder.py — Stage 7: Generate vectors

**File:** `generators/graphrag/embedder.py`
**Role:** Transforms texts into 384-dimension vectors for similarity search.

### What are embeddings?

An embedding is a numeric vector that represents the "meaning" of a text. Similar texts end up with nearby vectors in 384-dimensional space.

```
"JWT authentication"  → [0.12, -0.45, 0.78, ..., 0.33]   (384 numbers)
"token-based auth"    → [0.11, -0.44, 0.76, ..., 0.31]   (close to the previous)
"Docker deployment"   → [-0.55, 0.22, -0.11, ..., 0.88]  (far away)
```

### Model: all-MiniLM-L6-v2

```python
model = SentenceTransformer("all-MiniLM-L6-v2")
```

- Runs 100% locally (no API, no cost)
- ~80MB download on first use
- 384 dimensions (small and fast)
- Trained specifically for sentence similarity

### Serialization for sqlite-vec

```python
def _serialize_vector(vec) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec.tolist())
```

sqlite-vec expects vectors as raw bytes (sequence of 32-bit floats). `struct.pack("384f", ...)` converts 384 floats into 1536 bytes.

### _embed_table — generic function

```python
def _embed_table(conn, model, source_query, vec_table, id_column, batch_size=64):
    # 1. Fetch all items from the database
    rows = conn.execute(source_query).fetchall()

    # 2. Filter out already-embedded items (idempotency)
    existing_ids = set()
    for (eid,) in conn.execute(f"SELECT {id_column} FROM {vec_table}"):
        existing_ids.add(eid)
    to_embed = [(rid, text) for rid, text in rows if rid not in existing_ids]

    # 3. Embed in batches of 64
    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i : i + batch_size]
        vectors = model.encode(batch_texts, show_progress_bar=False)  # GPU if available

        for item_id, vec in zip(batch_ids, vectors):
            conn.execute(
                f"INSERT INTO {vec_table} ({id_column}, embedding) VALUES (?, ?)",
                (item_id, _serialize_vector(vec))
            )
    conn.commit()
```

**Batch size 64:** instead of embedding one text at a time, processes 64 at once. This is MUCH faster because it leverages CPU/GPU parallelism.

**embed_all** calls `_embed_table` three times:
1. Entity descriptions → `entity_embeddings`
2. Community summaries → `community_embeddings`
3. Chunk texts → `chunk_embeddings`

---

## 10. pipeline.py — Orchestrator

**File:** `generators/graphrag/pipeline.py`
**Role:** Connects all 7 stages in the right order, with checkpointing and error handling.

### PipelineResult

```python
@dataclass
class PipelineResult:
    success: bool = False
    notes_processed: int = 0
    entities_created: int = 0
    communities_created: int = 0
    stages_completed: List[str] = field(default_factory=list)
```

### Checkpointing

```python
# After each completed stage:
def _save_checkpoint(path, completed):
    path.write_text(json.dumps({
        "completed_stages": completed,     # ["load", "chunk", "extract"]
        "timestamp": time.time(),
    }))

# At startup, read the checkpoint:
if checkpoint_path.exists():
    checkpoint = json.loads(checkpoint_path.read_text())
    completed = checkpoint.get("completed_stages", [])
```

**Scenario:** you're indexing 200 notes. During stage 3 (extraction), the internet connection drops. Without checkpointing, you'd have to start from scratch. With checkpointing:
1. The pipeline saved `["load", "chunk"]` to the checkpoint
2. On re-run, it skips load and chunk
3. Resumes directly from extraction

**On successful completion:** the checkpoint is deleted (`checkpoint_path.unlink()`)

### Incremental

```python
since = 0.0
if incremental:
    row = conn.execute("SELECT value FROM index_meta WHERE key = 'last_run'").fetchone()
    if row:
        since = float(row[0])    # timestamp of the last run
```

`since` is passed to `load_vault(vault_path, since=since)`, which filters notes by `mtime > since`. Result: only processes notes modified since the last run.

### Data flow between stages

```python
# Stage 1: Load
notes = load_vault(vault_path, since=since)

# Stage 2: Chunk (depends on notes)
chunks = chunk_notes(notes)

# Stage 3: Extract (depends on chunks)
for chunk in chunks:
    ents, rels = extract_from_chunk(chunk, llm_client, db_path=db_path)
    entities.extend(ents)
    relationships.extend(rels)
    # Also persists the chunk to the database

# Stage 4: Build Graph (depends on entities + relationships + notes)
all_notes = load_vault(vault_path)    # reloads ALL notes for wiki-links
build_graph(entities, relationships, all_notes, db_path, llm_client)

# Stages 5-7: operate directly on the database, no in-memory data
detect_communities(db_path)
summarize_all_communities(db_path, llm_client)
embed_all(db_path)
```

### Final metadata

```python
conn.execute("INSERT OR REPLACE INTO index_meta (key, value) VALUES ('last_run', ?)", (str(time.time()),))
conn.execute("INSERT OR REPLACE INTO index_meta (key, value) VALUES ('vault_path', ?)", (vault_path,))
conn.execute("INSERT OR REPLACE INTO index_meta (key, value) VALUES ('note_count', ?)", (str(note_count),))
conn.execute("INSERT OR REPLACE INTO index_meta (key, value) VALUES ('entity_count', ?)", ...)
conn.execute("INSERT OR REPLACE INTO index_meta (key, value) VALUES ('community_count', ?)", ...)
```

This metadata is used by `/codelord:index --status` and the staleness check (>7 days) in `/codelord:vault`.

---

## 11. query.py — Search engine

**File:** `generators/graphrag/query.py`
**Role:** Receives a question, classifies it, and executes the appropriate search.

### SearchResult

```python
@dataclass
class SearchResult:
    mode: str = ""                    # "local", "global", or "raw"
    entities: List[dict] = ...        # found entities (local)
    relationships: List[dict] = ...   # connections (local)
    community_summary: str = ""       # cluster summary (local)
    chunks: List[dict] = ...          # excerpts from original notes
    global_answer: str = ""           # synthesized answer (global)
    themes: List[str] = ...           # identified themes (global)
    source_notes: List[str] = ...     # source notes (both)
    query_time_ms: int = 0            # response time
```

### classify_query(query, db_path) → "local" | "global"

```python
# 1. Check for global search signals
GLOBAL_SIGNALS = ["what patterns", "summarize", "overview", "what are my", ...]
for signal in GLOBAL_SIGNALS:
    if signal in query_lower:
        return "global"

# 2. Check if the query mentions a known entity
entities = conn.execute("SELECT name FROM nodes").fetchall()
for (name,) in entities:
    if name.lower() in query_lower:
        return "local"

# 3. Default: local
return "local"
```

Examples:
- `"how does JWT work"` → "JWT" is an entity → **local**
- `"summarize my security patterns"` → "summarize" is a global signal → **global**
- `"how do I approach error handling"` → "how do I approach" is a global signal → **global**

### search(query, vault_path, db_path, mode, llm_client) — entry point

```python
def search(query, vault_path, db_path=None, mode="auto", llm_client=None):
    # Raw: always works, no index needed
    if mode == "raw":
        return _raw_search(query, vault_path, start)

    # If index doesn't exist, fall back to raw
    if not Path(db_path).exists():
        if mode == "auto":
            return _raw_search(query, vault_path, start)

    # Auto-classification
    if mode == "auto":
        mode = classify_query(query, db_path)

    # Route
    if mode == "local":
        return _local_search(...)
    elif mode == "global":
        return _global_search(...)
```

### _local_search — specific search

Step-by-step algorithm:

```
1. Embed the query
   "how does JWT work" → [0.12, -0.45, 0.78, ...]

2. KNN via sqlite-vec
   SELECT entity_id, distance
   FROM entity_embeddings
   WHERE embedding MATCH ?
   ORDER BY distance LIMIT 5
   → Finds: "JWT" (dist=0.3), "OAuth" (dist=0.8), ...

3. Get the nearest entity: "JWT"
   → id, name, type, description, community_l1

4. Depth-2 traversal
   JWT → Redis (direct neighbor)
       → rate-limiting (direct neighbor)
   Redis → PostgreSQL (neighbor of neighbor)
   rate-limiting → logging-pattern (neighbor of neighbor)

5. Community summary
   If JWT is in L1-0, fetch the summary for L1-0

6. Source chunks
   Fetch chunks that mention each found entity
```

**Depth-2 traversal:**
```python
visited = {entity[0]}                         # set of already-visited nodes
neighbors = _get_neighbors(conn, entity[0])   # direct neighbors
for n_id, n_name, ... in neighbors:
    if n_id not in visited:
        visited.add(n_id)
        result.entities.append(...)
        # Depth 2: neighbors of neighbors
        for n2_id, n2_name, ... in _get_neighbors(conn, n_id):
            if n2_id not in visited:
                visited.add(n2_id)
                result.entities.append(...)
```

The `visited` set prevents cycles (A→B→A) and duplicates.

### _get_neighbors — bidirectional lookup

```python
def _get_neighbors(conn, node_id):
    # OUTGOING edges: this node → others
    rows = conn.execute(
        "SELECT n.id, n.name, ... FROM edges e "
        "JOIN nodes n ON e.target_id = n.id "
        "WHERE e.source_id = ?", (node_id,)
    ).fetchall()

    # INCOMING edges: others → this node
    rows += conn.execute(
        "SELECT n.id, n.name, ... FROM edges e "
        "JOIN nodes n ON e.source_id = n.id "
        "WHERE e.target_id = ?", (node_id,)
    ).fetchall()

    return rows
```

Bidirectional lookup because the graph edges aren't conceptually directed: if JWT "uses" Redis, we also want to find Redis when searching from JWT.

### _global_search — thematic search (MAP-REDUCE)

Algorithm:

```
1. Embed the query
2. Find similar communities via sqlite-vec
   → Filter by threshold (distance < 1.4 ≈ cosine > 0.3)

3. MAP (parallel): for each relevant community
   → Claude Haiku receives the community summary + the query
   → Responds with SCORE: [0-100] + partial answer
   → ThreadPoolExecutor(max_workers=5) runs in parallel

4. Filter score=0, sort by score desc

5. REDUCE: Claude Sonnet receives all partial answers
   → Synthesizes into a coherent final response
```

**Parallel MAP:**
```python
with ThreadPoolExecutor(max_workers=5) as executor:
    partial_results = list(executor.map(map_community, communities))
```

This fires up to 5 Haiku calls simultaneously. For a vault with 30 relevant communities, this reduces time from 30 sequential calls to ~6 "rounds" of 5.

**SCORE parsing:**
```python
score_match = re.search(r"SCORE:\s*(\d+)", text)
score = int(score_match.group(1)) if score_match else 0
answer = re.sub(r"SCORE:\s*\d+\s*", "", text).strip()  # remove the SCORE from text
```

### _raw_search — grep fallback

```python
def _raw_search(query, vault_path, start):
    terms = query.lower().split()         # ["how", "does", "jwt", "work"]

    for md_file in vault.rglob("*.md"):
        text = md_file.read_text()
        text_lower = text.lower()
        if any(term in text_lower for term in terms):   # any term present
            result.source_notes.append(rel_path)
```

Simple substring search. Always works, no index needed, no Python needed, no LLM needed.

---

## 12. Tests

### Structure

```
tests/
├── conftest.py       ← pytest fixtures (vault_path, temp_db, mock_claude, etc)
├── helpers.py        ← helper functions (make_note, make_chunk, make_mock_response)
├── fixtures/vault/   ← 15 realistic .md notes with wiki-links between them
├── test_loader.py    ← 6 tests (finds notes, parses title/links/frontmatter, incremental)
├── test_chunker.py   ← 6 tests (single chunk, multiple, max token, overlap, unique IDs)
├── test_extractor.py ← 10 tests (parse entities/rels, empty, malformed, retry, idempotency)
├── test_graph_builder.py ← 5 tests (nodes created, case-insensitive dedup, wiki-links, degree)
├── test_community.py ← 4 tests (3 levels, all assigned, hierarchy, reproducibility)
├── test_summarizer.py ← 4 tests (all summarized, bottom-up, data in prompt, idempotency)
├── test_embedder.py  ← 4 tests (vectors created, 384 dims, cosine similarity, idempotency)
├── test_pipeline.py  ← 4 tests (complete, valid DB, checkpoint resume, incremental)
└── test_query.py     ← 11 tests (parameterized classification, raw, local, global)
```

### Principle: zero LLM calls in tests

- **Pure logic** (loader, chunker, community): direct tests, no mocks
- **LLM-dependent** (extractor, summarizer): LLM mocked via `MagicMock`
- **Embedder**: uses the real sentence-transformers (local, no cost)
- **Pipeline and query**: LLM mocked, real database

### Key fixtures

```python
# conftest.py
@pytest.fixture
def temp_db(tmp_path):
    """Create a temporary database with the full schema."""
    db_path = str(tmp_path / "index.db")
    create_schema(db_path)    # creates all tables + vec0
    return db_path

@pytest.fixture
def temp_vault(tmp_path):
    """Copy fixture vault to a temporary directory."""
    dest = tmp_path / "vault"
    shutil.copytree(VAULT_DIR, dest)
    return str(dest)
```

`tmp_path` is a pytest built-in fixture that creates a unique temporary directory for each test. Ensures isolation: tests don't interfere with each other.

---

## 13. Skills (Claude Code integration)

### /codelord:index (skills/index/SKILL.md)

Markdown instructions that Claude Code reads and executes:
1. Reads vault path from `.codelord-config`
2. Finds the venv Python (Windows: `venv/Scripts/python`, Unix: `venv/bin/python`)
3. Routes flags: `--status`, `--reset`, `--note PATH`, or full reindex
4. Invokes `pipeline.py` with the correct arguments
5. Reports the result

### /codelord:vault (skills/vault/SKILL.md)

Added **Step 1.5: Query Routing** between Step 1 (Find Vault Path) and Step 2 (Determine Current Project):

- If `$ARGUMENTS` has a query → route to GraphRAG:
  1. Check if `index.db` exists
  2. Invoke `query.py` via Python
  3. Present formatted results
  4. **Stop** — don't continue to the original steps

- If `$ARGUMENTS` is empty → continue to Step 2 (original behavior 100% preserved)

This ensures total backward-compatibility: anyone using `/codelord:vault` without arguments notices no difference.
