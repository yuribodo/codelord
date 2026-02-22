---
name: weave
description: Maintain the wiki-link graph in the vault. Two modes — discover missing links between notes that reference each other without linking, and prune broken/redundant links. Adapted from eidos:weave for the knowledge vault. Triggers on "/codelord:weave", "/weave", "find missing links", "prune broken links".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:weave

Maintain the vault's link graph. Two modes:
- **weave** (default): discover links that should exist but don't
- **prune**: find broken, stale, or redundant links and remove them

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- No args or `weave` → weave mode (discover missing links)
- `prune` → prune mode (find and remove problem links)

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: stop.

---

## Weave Mode — Discover Missing Links

### Step 1: Load All Notes

```bash
NOTES_DIR="$VAULT_PATH/notes"
for f in "$NOTES_DIR"/*.md; do
  NAME=$(basename "$f" .md)
  LINKS=$(grep -oP '\[\[([^\]]+)\]\]' "$f" 2>/dev/null | sed 's/\[\[//;s/\]\]//')
  CONTENT=$(cat "$f")
  echo "NOTE: $NAME"
  echo "LINKS: $LINKS"
done
```

For each note, extract:
- Title (filename)
- Existing `[[wiki links]]`
- Key concepts and technology terms in body
- Domain type (from YAML `type` and `technology` fields)

### Step 2: Find Missing Links

For each note, scan its body for concepts that other notes articulate:

**Signal patterns to find:**
- Note A mentions a concept BY NAME that note B is titled after — but doesn't link to B
- Note A describes a relationship ("X enables Y") where both X and Y are separate notes
- Note A uses a technique that another note explains — without citing it
- Note A is in the same knowledge map as Note B and their content overlaps conceptually

```bash
# For each note, check if any other note's title appears in its content without a link
for f in "$NOTES_DIR"/*.md; do
  SOURCE=$(basename "$f" .md)
  for g in "$NOTES_DIR"/*.md; do
    [[ "$f" == "$g" ]] && continue
    TARGET=$(basename "$g" .md)
    # Check if target title words appear in source content (not as a link)
    TITLE_WORDS=$(echo "$TARGET" | tr ' ' '\n' | grep -E '.{4,}')
    # Check source body mentions target concept without linking
    grep -qi "$TARGET" "$f" 2>/dev/null && \
    ! grep -q "\[\[$TARGET\]\]" "$f" 2>/dev/null && \
    echo "CANDIDATE: $SOURCE → $TARGET"
  done
done | sort -u | head -30
```

### Step 3: Evaluate Candidates

For each candidate pair (A mentions B's concept without linking), read both notes fully.

**Add link when:**
- A genuinely references B's claim (not just same topic area)
- The link would help a reader navigating from A
- The relationship is articulable: "A links to B because [specific reason]"

**Skip when:**
- The concept mention is incidental (passing reference, not a dependency)
- Both are in the same knowledge map (already navigable without direct link)
- Adding the link would feel forced

### Step 4: Build Suggestion List

Present findings before acting:

```
--=={ codelord:weave }==--

  Found N potential missing links:

  1. [[note A]] → [[note B]]
     Reason: A mentions "[concept]" which B articulates as its core claim
     Suggested placement: [section in A]

  2. [[note C]] → [[note D]]
     ...

  Act on all? (yes / select numbers / no)
```

**Never act without confirmation.**

### Step 5: Add Links

For each confirmed link:
1. Find the specific sentence in A where B's concept appears
2. Add `[[B]]` inline at that point
3. Add to A's `## Related` footer: `[[B]] — [relationship]`
4. If bidirectional: add reverse link in B as well

Report after each addition:
- `Added [[A]] → [[B]] in [section]`

---

## Prune Mode — Remove Problem Links

### Step 1: Scan All Links

```bash
NOTES_DIR="$VAULT_PATH/notes"

# Broken links: targets that don't exist as files
grep -ohP '\[\[([^\]]+)\]\]' "$NOTES_DIR"/*.md | sed 's/\[\[//;s/\]\]//' | sort -u | while read -r link; do
  [[ ! -f "$NOTES_DIR/$link.md" ]] && echo "BROKEN: $link"
done

# Redundant links: same note linked multiple times in same file
for f in "$NOTES_DIR"/*.md; do
  grep -oP '\[\[([^\]]+)\]\]' "$f" | sort | uniq -d | while read -r dup; do
    echo "REDUNDANT in $(basename $f): $dup"
  done
done
```

### Step 2: Build Prune List

```
--=={ codelord:weave prune }==--

  Broken links (N — link targets don't exist):
  1. [[missing note]] — referenced in [[source note]]
     → Remove link or create the missing note

  Redundant links (N — same note linked multiple times):
  2. [[note X]] — linked 3 times in [[source note]]
     → Keep most contextual occurrence, remove duplicates

  Remove all? (yes / select numbers / no)
```

### Step 3: Execute Pruning

For each confirmed item:
- Broken: remove the `[[link]]` from the note
- Redundant: keep the occurrence with the most context, remove extras

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| Small vault (<10 notes) | Run weave but contextualize: "few candidates with sparse vault" |
| All notes well-connected | "No missing links found — vault is well-connected" |
| No broken links | "No broken links — all link targets exist" |
| Note title changed (stale link) | Flag as broken; suggest using /codelord:graph backward to find referrers |
