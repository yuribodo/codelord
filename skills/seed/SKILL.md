---
name: seed
description: Add a source file to the processing queue. Checks for duplicates, creates archive folder, moves source, creates extract task, updates queue. Run before /codelord:ralph to queue a source for full pipeline processing. Triggers on "/codelord:seed", "/seed [file]", "queue this for processing".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:seed

Add a source to the processing queue. The source will be processed end-to-end by `/codelord:ralph`: extract claims → create notes → connect → update → review.

## EXECUTE NOW

**Target: $ARGUMENTS**

If no target: ask "What source would you like to queue? Provide a file path or URL."

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: `Run /codelord:setup first.` Stop.

---

## Step 1: Validate Source

```bash
SOURCE="$ARGUMENTS"
# Check file exists
[[ -f "$SOURCE" ]] || { echo "ERROR: File not found: $SOURCE"; exit 1; }
# Get basename for task naming
BASENAME=$(basename "$SOURCE" .md)
SLUG=$(echo "$BASENAME" | tr '[:upper:]' '[:lower:]' | tr ' ' '-' | tr -cd 'a-z0-9-')
TODAY=$(date +%Y-%m-%d)
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
```

---

## Step 2: Duplicate Detection

Check if this source has already been seeded.

```bash
# Check queue for existing task with same source basename
grep -r "$SLUG" "$VAULT_PATH/ops/queue/queue.json" 2>/dev/null && echo "DUPLICATE_IN_QUEUE=true"

# Check archive for same filename
ls "$VAULT_PATH/inbox/archive/"*"/$BASENAME"* 2>/dev/null && echo "DUPLICATE_IN_ARCHIVE=true"
```

If duplicate found:
```
--=={ codelord:seed }==--

  Source already queued or processed: $BASENAME
  Found in: [queue | archive path]

  To reprocess, remove the existing entry first.
  To add anyway: /codelord:seed $SOURCE --force
```
Stop (unless --force flag).

---

## Step 3: Determine Claim Number Start

Find the highest existing claim number to avoid reuse:

```bash
# Check queue for highest claim number
HIGHEST_QUEUE=$(grep '"id": "claim-' "$VAULT_PATH/ops/queue/queue.json" 2>/dev/null | grep -oP 'claim-\K[0-9]+' | sort -n | tail -1)

# Check archived task files for highest claim number
HIGHEST_ARCHIVE=$(ls "$VAULT_PATH/ops/queue/archive/"*.md 2>/dev/null | grep -oP '\d+(?=\.md)' | sort -n | tail -1)

# Take max + 1, default to 001
NEXT_CLAIM=$(( (${HIGHEST_QUEUE:-0} > ${HIGHEST_ARCHIVE:-0} ? ${HIGHEST_QUEUE:-0} : ${HIGHEST_ARCHIVE:-0}) + 1 ))
NEXT_CLAIM_PADDED=$(printf "%03d" $NEXT_CLAIM)
echo "NEXT_CLAIM_START=$NEXT_CLAIM_PADDED"
```

---

## Step 4: Create Archive Folder and Move Source

```bash
ARCHIVE_DIR="$VAULT_PATH/inbox/archive/$TODAY-$SLUG"
mkdir -p "$ARCHIVE_DIR"

# If source is in inbox/, move it. Otherwise copy (living docs stay in place).
if [[ "$SOURCE" == *"inbox/"* ]]; then
  mv "$SOURCE" "$ARCHIVE_DIR/$(basename $SOURCE)"
  SOURCE_ARCHIVE="$ARCHIVE_DIR/$(basename $SOURCE)"
else
  cp "$SOURCE" "$ARCHIVE_DIR/$(basename $SOURCE)"
  SOURCE_ARCHIVE="$ARCHIVE_DIR/$(basename $SOURCE)"
fi
echo "SOURCE_ARCHIVE=$SOURCE_ARCHIVE"
```

---

## Step 5: Create Extract Task File

Write to `$VAULT_PATH/ops/queue/$SLUG.md`:

```markdown
---
id: SLUG
type: extract
status: pending
source: SOURCE_ARCHIVE (relative to vault root)
created: TIMESTAMP
next_claim_start: NEXT_CLAIM_PADDED
---

# Extract Task: SLUG

**Source:** SOURCE_ARCHIVE
**Next claim start:** NEXT_CLAIM_PADDED

## Extract
(to be filled by /codelord:document --handoff)
```

---

## Step 6: Update Queue

Read `$VAULT_PATH/ops/queue/queue.json` (create if missing). Add extract task entry:

```json
{
  "id": "SLUG",
  "type": "extract",
  "status": "pending",
  "source": "SOURCE_ARCHIVE",
  "file": "SLUG.md",
  "created": "TIMESTAMP"
}
```

If queue.json doesn't exist, create it with structure:
```json
{
  "phase_order": {
    "claim": ["create", "connect", "update", "review"],
    "enrichment": ["enrich", "connect", "update", "review"]
  },
  "tasks": [
    { ...extract task entry... }
  ]
}
```

---

## Step 7: Output

```
--=={ codelord:seed }==--

  Queued: BASENAME
  Archive: $VAULT_PATH/inbox/archive/TODAY-SLUG/
  Task file: $VAULT_PATH/ops/queue/SLUG.md
  Claim numbers start at: NEXT_CLAIM_PADDED

  Run /codelord:ralph to process the queue.
  Or /codelord:pipeline ORIGINAL_SOURCE for full end-to-end.
```
