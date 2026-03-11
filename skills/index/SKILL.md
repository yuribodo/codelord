---
name: index
description: Build or update the GraphRAG knowledge index for semantic vault search. Uses bridge mode so Claude Code handles LLM calls — no API key needed.
user-invocable: true
allowed-tools: Read, Write, Bash, Glob
metadata:
  author: codelord
  version: "2.0.0"
---

# codelord:index

Build or update the GraphRAG knowledge index for semantic vault search. This enables `/codelord:vault [query]` to use graph-based retrieval instead of grep.

Uses **bridge mode**: the Python pipeline handles data processing, Claude Code handles LLM calls. No external API key required.

## EXECUTE NOW

Run this immediately on invocation.

---

## Step 1: Read Configuration

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If VAULT_PATH is empty:
```
--=={ codelord:index }==--

  Vault not configured. Run /codelord:setup first.
```
Then stop.

---

## Step 2: Check Python Environment

```bash
GRAPHRAG_DIR="${CLAUDE_PLUGIN_ROOT}/generators/graphrag"

# Platform-aware Python path
if [ -f "$GRAPHRAG_DIR/venv/Scripts/python.exe" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/Scripts/python.exe"
elif [ -f "$GRAPHRAG_DIR/venv/Scripts/python" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/Scripts/python"
elif [ -f "$GRAPHRAG_DIR/venv/bin/python" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/bin/python"
else
  PYTHON=""
fi

echo "PYTHON=$PYTHON"
```

If PYTHON is empty:
```
--=={ codelord:index }==--

  GraphRAG environment not set up.
  Run: bash generators/graphrag/setup.sh
```
Then stop.

---

## Step 3: Parse Arguments

Check `$ARGUMENTS` for flags:

- **`--status`**: Show index health without re-indexing. Go to Step 4.
- **`--reset`**: Delete and rebuild the entire index. Pass `--reset` to pipeline.
- **`--note PATH`**: Index a single note. Pass `--note PATH` to pipeline.
- **`--no-bridge`**: Use direct API calls instead of bridge mode (requires `ANTHROPIC_API_KEY`).
- **No flags**: Full reindex with bridge mode.

---

## Step 4: Status Mode (--status only)

```bash
VAULT_PATH="$VAULT_PATH" "$PYTHON" -c "
import os, sqlite3, time
vault_path = os.environ['VAULT_PATH']
db_path = os.path.join(vault_path, '.graphrag', 'index.db')
if not os.path.exists(db_path):
    print('No index found. Run /codelord:index to create one.')
else:
    conn = sqlite3.connect(db_path)
    meta = dict(conn.execute('SELECT key, value FROM index_meta').fetchall())
    notes = meta.get('note_count', '0')
    entities = meta.get('entity_count', '0')
    communities = meta.get('community_count', '0')
    last_run = float(meta.get('last_run', '0'))
    age_days = (time.time() - last_run) / 86400 if last_run else -1
    stale = ' (STALE — run /codelord:index)' if age_days > 7 else ''
    print(f'Notes indexed: {notes}')
    print(f'Entities: {entities}')
    print(f'Communities: {communities}')
    print(f'Last indexed: {age_days:.1f} days ago{stale}')
"
```

Output:
```
--=={ codelord:index }==--

  Notes indexed: N
  Entities: M
  Communities: K
  Last indexed: X days ago [STALE warning if > 7 days]
```
Then stop.

---

## Step 5: Run Pipeline (Bridge Mode)

Build the base command:

```bash
OUTPUT_DIR="$VAULT_PATH/.graphrag"
BRIDGE_DIR="$OUTPUT_DIR/bridge"

# Base command — bridge mode is the default (use array, not eval)
CMD=("$PYTHON" "$GRAPHRAG_DIR/pipeline.py" --vault "$VAULT_PATH" --output "$OUTPUT_DIR" --bridge)

# Add flags from arguments:
# --reset → CMD+=(--reset)
# --note PATH → CMD+=(--note "PATH")
# No flags → CMD+=(--no-incremental) for full reindex
# --no-bridge → rebuild CMD without --bridge (requires ANTHROPIC_API_KEY)
```

### 5a: Run the pipeline

```bash
"${CMD[@]}"
```

Capture the exit code. If exit code is **0**: pipeline completed without needing LLM calls (all cached). Skip to Step 6.

If exit code is **42**: the pipeline has paused and exported prompts. Continue to Step 5b.

If any other exit code: report the error and stop.

### 5b: Process Bridge Prompts

Read the prompts file:

```bash
cat "$BRIDGE_DIR/prompts.json"
```

The file contains a JSON array. Each entry has:
- `id`: chunk or community ID
- `stage`: `"extract"` or `"summarize"`
- `prompt`: the full prompt text to process

**For each prompt entry**, process the prompt as the LLM. You ARE the LLM — respond to each prompt directly:

- **Extract prompts** (`stage: "extract"`): The prompt asks you to extract entities and relationships from a text chunk. Respond in the exact format:
  ```
  ENTITIES:
  Name | type | one-sentence description
  ...
  RELATIONSHIPS:
  Source | verb_phrase | Target | one-sentence description
  ...
  ```
  Valid entity types: `pattern | decision | technology | concept | project | person`
  If nothing to extract, respond with `ENTITIES: none\nRELATIONSHIPS: none`

- **Summarize prompts** (`stage: "summarize"`): The prompt asks you to summarize a cluster of entities. Respond with a single paragraph (max 200 words).

Build a responses array and write it:

```json
[
  {"id": "chunk_or_community_id", "response": "your response text"},
  ...
]
```

Write to `$BRIDGE_DIR/responses.json` using the Write tool.

**Batch processing guidance:**
- Process prompts in batches of 10-20 to manage context
- For extract prompts: read the prompt's `prompt` field, generate the structured extraction, add to responses
- For summarize prompts: read the prompt's `prompt` field, write the summary paragraph, add to responses
- Be thorough but concise — these populate a knowledge graph

### 5c: Resume Pipeline

```bash
"${CMD[@]}" --continue
```

Check exit code again:
- **0**: Pipeline completed. Go to Step 6.
- **42**: Another bridge pause (stage 6 after stage 3, or vice versa). Go back to Step 5b.
- **Other**: Report error and stop.

This loop runs at most twice: once for extract (stage 3), once for summarize (stage 6).

---

## Step 6: Report

```
--=={ codelord:index }==--

  Indexed N notes -> M entities -> K communities (L0/L1/L2)
  Index location: $VAULT_PATH/.graphrag/index.db
  Mode: bridge (Claude Code processed LLM calls)

  Run /codelord:vault [query] to search.
```
