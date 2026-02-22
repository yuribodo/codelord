---
name: graph
description: Knowledge graph analysis for the dev vault. Reveals structural properties — density, orphans, synthesis opportunities, critical bridges, topic clusters, and influence ranking. Triggers on "/codelord:graph", "/graph health", "find synthesis opportunities", "what connects to [[X]]".
user-invocable: true
argument-hint: "[operation] [target] — operations: health, triangles, bridges, clusters, hubs, siblings, forward, backward, query"
allowed-tools: Read, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:graph

The vault is a knowledge graph. This skill makes its structure visible — where knowledge is dense, where it's sparse, where synthesis opportunities hide, and which notes hold the graph together.

Every operation produces two things: **findings** (what the structure reveals) and **actions** (what to do about it). Never dump raw data — always interpret results in terms of dev knowledge and suggest concrete next steps.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse the operation from arguments:
- Known operation keyword → route to that operation
- Natural language question → map to closest operation (see Interactive Mode)
- No arguments → enter Interactive Mode

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty:
```
--=={ codelord:graph }==--

  Vault not configured. Run /codelord:setup first.
```
Then stop.

Set `NOTES_DIR="$VAULT_PATH/notes"` for all operations below.

---

## Operations

### health

Full graph health report: density, orphans, dangling links, knowledge map coverage.

**Step 1: Collect raw metrics**

```bash
NOTES_DIR="$VAULT_PATH/notes"

# Total notes vs knowledge maps
TOTAL=$(ls -1 "$NOTES_DIR"/*.md 2>/dev/null | wc -l | tr -d ' ')
MOC_COUNT=$(grep -rl '^type: moc' "$NOTES_DIR"/*.md 2>/dev/null | wc -l | tr -d ' ')
NOTE_COUNT=$((TOTAL - MOC_COUNT))

# All wiki links
LINK_COUNT=$(grep -ohP '\[\[[^\]]+\]\]' "$NOTES_DIR"/*.md 2>/dev/null | wc -l | tr -d ' ')

# Orphan notes (zero incoming links from other notes)
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  INCOMING=$(grep -rl "\[\[$NAME\]\]" "$NOTES_DIR"/ 2>/dev/null | grep -v "$f" | wc -l | tr -d ' ')
  [[ "$INCOMING" -eq 0 ]] && echo "ORPHAN: $NAME"
done

# Dangling links (links to non-existent files)
grep -ohP '\[\[([^\]]+)\]\]' "$NOTES_DIR"/*.md 2>/dev/null | sort -u | while read -r link; do
  NAME=$(echo "$link" | sed 's/\[\[//;s/\]\]//')
  [[ ! -f "$NOTES_DIR/$NAME.md" ]] && echo "DANGLING: $NAME"
done

# Knowledge map coverage: % of notes appearing in at least one map
COVERED=0
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  grep -q '^type: moc' "$f" 2>/dev/null && continue
  if grep -rl '^type: moc' "$NOTES_DIR"/*.md 2>/dev/null | xargs grep -l "\[\[$NAME\]\]" >/dev/null 2>&1; then
    COVERED=$((COVERED + 1))
  fi
done
echo "COVERED=$COVERED NOTE_COUNT=$NOTE_COUNT"
```

**Step 2: Interpret and present**

```
--=={ codelord:graph health }==--

  Notes: [N] (plus [M] knowledge maps)
  Connections: [N] total (avg [X] per note)
  Graph density: [0.XX]
  Knowledge map coverage: [N]% of notes appear in at least one map

  Orphans ([N] — not linked by any other note):
    - [[note name]] — [description from YAML]
    → Run /codelord:graph backward [[note]] to find what should link here
    → Or run /codelord:remember to review if it's truly standalone

  Dangling Links ([N] — links to notes that don't exist):
    - [[missing name]] — referenced from [[source note]]
    → Create the missing note or remove the link

  Knowledge Map Sizes:
    - [[map name]]: [N] notes [OK | WARN: approaching 35-note split threshold]

  Overall: [HEALTHY | NEEDS ATTENTION | FRAGMENTED]
```

**Density benchmarks for a dev vault:**

| Density | Interpretation |
|---------|---------------|
| < 0.02 | Sparse — notes exist but patterns aren't connected yet |
| 0.02–0.06 | Healthy — growing network with genuine connections |
| 0.06–0.15 | Dense — well-connected, verify connections are meaningful |
| > 0.15 | Very dense — check for noise links vs. genuine relationships |

---

### triangles

Find synthesis opportunities — open triadic closures where A links to B and A links to C, but B and C don't link to each other. These are the places where a new connection (or a new synthesis note) would create compound value.

**Step 1: Build adjacency data**

```bash
NOTES_DIR="$VAULT_PATH/notes"
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  LINKS=$(grep -oP '\[\[([^\]]+)\]\]' "$f" 2>/dev/null | sed 's/\[\[//;s/\]\]//' | sort -u)
  echo "FROM:$NAME"
  echo "$LINKS" | while read -r target; do
    [[ -n "$target" ]] && echo "  TO:$target"
  done
done
```

**Step 2: Find open triangles**

For each note A with outgoing links to both B and C:
1. Check if B links to C (in either direction)
2. Check if C links to B (in either direction)
3. If neither: open triangle — synthesis opportunity

**Step 3: Evaluate and rank**

For each open triangle:
1. Read descriptions of B and C
2. Assess: is there a genuine conceptual relationship their common parent suggests?
3. Rank by potential value — how surprising and useful would the connection be?

Skip trivial triangles:
- Both notes are in the same knowledge map (may already be related through the map)
- One note is a knowledge map itself (maps link to everything — triangles with maps are noise)
- Descriptions have no conceptual overlap

**Step 4: Present top findings**

```
--=={ codelord:graph triangles }==--

  Found [N] synthesis opportunities — note pairs that share a common
  reference but don't reference each other:

  1. [[note B]] ↔ [[note C]]
     Common parent: [[note A]]
     B: "[description]"
     C: "[description]"
     → [Why B and C might relate through A's lens — be specific]
     → Add a link in one or both, or promote a synthesis note via /codelord:remember

  2. [[note D]] ↔ [[note E]]
     ...

  [Show top 10. If more: "[N] more triangles. Show all? (yes/no)"]
```

---

### bridges

Identify structurally critical notes whose removal would disconnect graph regions. These notes are load-bearing — if they go stale, large parts of the graph lose their connection path.

**Step 1: Build bidirectional adjacency list**

```bash
NOTES_DIR="$VAULT_PATH/notes"
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  LINKS=$(grep -oP '\[\[([^\]]+)\]\]' "$f" 2>/dev/null | sed 's/\[\[//;s/\]\]//')
  echo "$LINKS" | while read -r target; do
    [[ -n "$target" ]] && echo "$NAME -> $target"
  done
done
```

**Step 2: Find bridge nodes**

A bridge note is one where removing it (and its links) splits a connected component into two or more separate components. For each note, temporarily remove it and check if the remaining graph has more connected components.

**Step 3: Present findings**

```
--=={ codelord:graph bridges }==--

  Found [N] bridge notes — structurally critical, load-bearing connections:

  1. [[bridge note]] — connects [N] notes on one side to [M] on the other
     Description: "[description]"
     Left cluster: [[note1]], [[note2]], ...
     Right cluster: [[note3]], [[note4]], ...
     → Risk: if this note goes stale, [N+M] notes lose their connection path
     → Action: add at least one parallel connection between the clusters

  [If no bridges: "No bridge notes. The graph has redundant paths between all
   connected regions — this is the healthy state to aim for."]
```

---

### clusters

Discover connected components — islands of knowledge that aren't connected to the main graph. Isolated clusters often indicate a domain that needs bridging, or notes captured but never integrated.

**Step 1: Build bidirectional adjacency list** (same as bridges)

**Step 2: Find connected components via BFS**

1. Start with any unvisited note
2. Traverse all reachable notes via wiki links (bidirectional)
3. Mark as one component
4. Repeat until all notes visited

**Step 3: Analyze each cluster**

For each component:
- Size (number of notes)
- Key notes (highest link count within cluster)
- Which knowledge maps are represented
- Cross-cluster link count

**Step 4: Present findings**

```
--=={ codelord:graph clusters }==--

  Found [N] connected components:

  Cluster 1 ([size] notes) — main graph
    Key nodes: [[note1]] (8 links), [[note2]] (6 links)
    Topics: [[topic A]], [[topic B]]
    → This is your main knowledge cluster

  Cluster 2 ([size] notes) — isolated
    Key nodes: [[note3]] (2 links)
    Topics: [[topic C]]
    → Isolated from main graph — consider bridging via /codelord:remember

  Singletons ([N] isolated notes):
    - [[note name]] — [description]
    → No connections at all — check if linked from a knowledge map

  [If 1 cluster: "All notes are in one connected component — fully integrated graph."]
```

---

### hubs

Rank notes by structural influence — authorities (most linked-to) and hubs (most linking-from). Synthesizer notes score high on both — they're the most structurally important nodes in the graph.

**Step 1: Count links**

```bash
NOTES_DIR="$VAULT_PATH/notes"

# Authority score: incoming links per note
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  INCOMING=$(grep -rl "\[\[$NAME\]\]" "$NOTES_DIR"/ 2>/dev/null | grep -v "$f" | wc -l | tr -d ' ')
  echo "AUTH:$INCOMING:$NAME"
done | sort -t: -k2 -rn | head -10

# Hub score: outgoing links per note
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  OUTGOING=$(grep -oP '\[\[[^\]]+\]\]' "$f" 2>/dev/null | wc -l | tr -d ' ')
  echo "HUB:$OUTGOING:$NAME"
done | sort -t: -k2 -rn | head -10
```

**Step 2: Identify synthesizers**

Synthesizer notes score high on BOTH metrics — they absorb many inputs (high authority, many things reference them) and produce many outputs (high hub, they reference many things). These are the most structurally important notes in the dev vault — foundational patterns that everything else builds on.

**Step 3: Present findings**

```
--=={ codelord:graph hubs }==--

  Top Authorities (most-referenced notes):
    1. [[note]] — [N] incoming links — "[description]"
    2. [[note]] — [N] incoming links — "[description]"
    ...

  Top Hubs (notes that link to the most):
    1. [[note]] — [N] outgoing links — "[description]"
    2. [[note]] — [N] outgoing links — "[description]"
    ...

  Synthesizers (high on both — foundational patterns):
    1. [[note]] — [N] in / [M] out — "[description]"
    ...

  [If no synthesizers: "No synthesizer notes yet. These emerge as the graph
   grows and patterns build on other patterns."]
```

---

### siblings [[topic]]

Find notes within a knowledge map that don't link to each other. Same topic, no direct connection — these are the most likely candidates for new relationships.

**Step 1: Read the specified knowledge map**

Find and read the map file matching the argument. Extract all notes linked in its Core Ideas section.

**Step 2: Check pairwise connections**

For each pair of notes in the map:
1. Does A link to B? (grep for `[[B]]` in A's file)
2. Does B link to A? (grep for `[[A]]` in B's file)
3. If neither: unconnected sibling pair

**Step 3: Evaluate pairs**

For each unconnected pair, read both descriptions and assess:
- **Likely connection** — the relationship is obvious or high-value
- **Possible connection** — worth exploring
- **Appropriately separate** — they're in the same topic but genuinely independent

**Step 4: Present findings**

```
--=={ codelord:graph siblings: [[topic]] }==--

  Knowledge map [[topic]] has [N] notes.
  Found [M] unconnected sibling pairs:

  Likely connections:
    1. [[note A]] ↔ [[note B]]
       A: "[description]"
       B: "[description]"
       → [Specific reason these likely relate]

  Possible connections:
    2. [[note C]] ↔ [[note D]]
       → [What the potential relationship might be]

  Appropriately separate: [N] pairs — no connection needed

  → Add links directly in notes, or use /codelord:remember to create a synthesis note
```

---

### forward [[note]] [depth]

N-hop forward traversal from a note. Shows where a pattern leads — what depends on it, what it enables, what it connects to downstream. Default depth: 2.

**Step 1: Read the note and extract outgoing links (hop 1)**

**Step 2: Traverse to specified depth, tracking visited notes to avoid cycles**

**Step 3: Present as annotated tree**

```
--=={ codelord:graph forward: [[note]] (depth [N]) }==--

  [[root note]] — "[description]"
    ├── [[link 1]] — "[description]"
    │   ├── [[link 1a]] — "[description]"
    │   └── [[link 1b]] — "[description]"
    ├── [[link 2]] — "[description]"
    │   └── [[link 2a]] — "[description]"
    └── [[link 3]] — "[description]"

  Reached [N] notes in [depth] hops.
  Dead ends (no outgoing links): [[note X]], [[note Y]]
```

---

### backward [[note]] [depth]

N-hop backward traversal to a note. Shows what builds on a pattern — what references it, what depends on it, what would break if it changed. Default depth: 2.

**Step 1: Find all notes that link to the target (hop 1)**

```bash
NAME="[note name]"
grep -rl "\[\[$NAME\]\]" "$NOTES_DIR"/*.md 2>/dev/null
```

**Step 2: Traverse backward to specified depth, tracking visited notes**

**Step 3: Present as annotated tree**

```
--=={ codelord:graph backward: [[note]] (depth [N]) }==--

  [[root note]] — "[description]"
    ├── [[referrer 1]] — "[description]"
    │   ├── [[referrer 1a]] — "[description]"
    │   └── [[referrer 1b]] — "[description]"
    ├── [[referrer 2]] — "[description]"
    │   └── [[referrer 2a]] — "[description]"
    └── [[referrer 3]] — "[description]"

  [N] notes lead to [[root note]] within [depth] hops.
  Entry points (nothing references them): [[note X]], [[note Y]]
```

---

### query [field] [value]

Schema-level YAML query across all notes. Useful for finding all notes of a given type, technology, status, or topic.

**Supported query patterns:**

| Query | Example | Finds |
|-------|---------|-------|
| `topics [[X]]` | `topics [[typescript]]` | Notes in a topic map |
| `type pattern` | `type decision` | Notes by type |
| `technology react` | `technology nextjs` | Notes by tech |
| `status preliminary` | `status active` | Notes by status |
| `created 2026-02` | `created 2026` | Notes by date |

**Execute:**

```bash
FIELD="[field]"
VALUE="[value]"
grep -rl "^$FIELD:.*$VALUE" "$NOTES_DIR"/*.md 2>/dev/null
```

For each match, extract the description for context.

**Present results:**

```
--=={ codelord:graph query: [field] = [value] }==--

  Found [N] notes:

  1. [[note name]] — "[description]"
  2. [[note name]] — "[description]"
  ...

  [Distribution breakdown if relevant — e.g., by type or technology]
```

---

## Interactive Mode

No arguments: `/codelord:graph`

Ask: "What would you like to know about your knowledge graph?"

Map natural language to operations:

| User says | Routes to | Why |
|-----------|-----------|-----|
| "Where are the synthesis opportunities?" | triangles | Open triadic closures |
| "What are my most important patterns?" | hubs | Authority/hub ranking |
| "Are there isolated areas?" | clusters | Connected component detection |
| "How healthy is my vault?" | health | Full health report |
| "What bridges my topics?" | bridges | Load-bearing bridge nodes |
| "What references [[X]]?" | backward [[X]] | Backward traversal |
| "Where does [[X]] lead?" | forward [[X]] | Forward traversal |
| "Show me all [type] notes" | query type [type] | Schema query |
| "What's disconnected in [[topic]]?" | siblings [[topic]] | Unconnected siblings |

After presenting results, offer: "Want to explore any of these further?"

---

## Edge Cases

### Small vault (< 10 notes)

Run all operations but contextualize: "With [N] notes, graph analysis is mostly baseline. Graph operations become more valuable as patterns accumulate. Current state is a starting point."

### Note not found (for forward/backward/siblings)

Search for partial matches:
```bash
ls "$NOTES_DIR"/*${QUERY}*.md 2>/dev/null
```
If matches: "Did you mean: [[match1]], [[match2]]?"
If none: "Note '[[name]]' not found. Check the name and try again."

### Empty vault

"No notes found in vault/notes/. Start by promoting patterns with /codelord:remember to build your knowledge graph."
