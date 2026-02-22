---
name: remember
description: Knowledge capture. Promotes a generalizable pattern from the current project to the vault as an atomic note. Use when you discover something that applies beyond this project.
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:remember

When you find a pattern that applies beyond this project, promote it. Vault = generalizable. Project = per-project. This skill moves insights from the project into the vault.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse immediately:
- If target contains text: **explicit mode** — user describes the pattern directly
- If target is empty: **session mode** — review conversation for promotable patterns

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: `Run /codelord:setup first.` Then stop.

---

## Step 2a: Explicit Mode

User provides a description: `/codelord:remember "early returns reduce nesting"` or `/codelord:remember always validate at system boundaries not in internals`

### Parse the Pattern

Extract from the user's description:
- **The claim** — the generalizable insight as a prose proposition
- **The scope** — what languages/frameworks/contexts it applies to
- **The category** — what kind of knowledge this is

| Category | When to use |
|----------|-------------|
| pattern | A recurring solution to a recurring problem |
| decision | A design choice with lasting implications |
| learning | Something discovered through trial and error |
| reference | A technique or API to remember |
| how-to | A procedure for accomplishing something |

### Check for Duplicates

```bash
# Search for semantically similar notes in vault
grep -r "KEYWORD" "$VAULT_PATH/notes/" --include="*.md" -l 2>/dev/null
```

Replace KEYWORD with the key term from the pattern. If similar notes exist, read them and determine:
- Is this the same insight? → Extend existing note, don't create duplicate
- Is this a different angle on the same topic? → Create new note, link to existing

### Create Atomic Note

Filename: convert the claim to kebab-case, lowercase, no special characters.
Example: "early returns reduce nesting and improve readability" → `early-returns-reduce-nesting-and-improve-readability.md`

Write to `$VAULT_PATH/notes/<filename>.md`:

```markdown
---
description: <one sentence adding info beyond the title — scope, mechanism, or implication. No period.>
type: pattern | decision | learning | reference | how-to
status: active
technology: <primary tech, or omit if language-agnostic>
topics: ["[[relevant knowledge map]]"]
created: YYYY-MM-DD
---

<2-5 sentences expanding the claim. Not a summary — an expansion. Why is this true? What does it enable? What breaks without it?>

## Related
- [[related note]] — how this connects
```

### Update Project Map

Read `$VAULT_PATH/projects/<current-project>.md`. Find the `## Patterns Promoted From This Project` section. Add:
```
- [[note title]] — promoted on YYYY-MM-DD
```

### Output

```
--=={ codelord:remember }==--

  Captured: <claim as prose>
  Filed to: vault/notes/<filename>.md
  Type: <type>
  [Extended existing: <existing note title>]
  [Project map updated: vault/projects/<project>.md]
```

---

## Step 2b: Session Mode

No argument: `/codelord:remember`

Review the current conversation for patterns worth promoting.

Look for:
- Insights the agent or user articulated that generalize beyond this project
- Debugging discoveries that apply to the technology broadly
- Design decisions that could inform future projects
- "I should remember this" moments in the conversation

For each candidate pattern, present it:

```
--=={ codelord:remember — session review }==--

  Found N potential patterns to promote:

  1. "<pattern claim>"
     Category: <category>
     Promote? (yes / no / modify)

  2. "<pattern claim>"
     ...
```

For each confirmed pattern: create the atomic note (same process as explicit mode).

If no promotable patterns found:
```
  No generalizable patterns found in this conversation.
  Use /codelord:remember "description" to capture a specific insight.
```

---

## Atomic Note Rules (enforced)

- **One claim per file** — never combine two insights
- **Title = the claim** — "Since [[title]], we can safely..."
- **description adds new info** — scope, mechanism, or implication, not a restatement
- **Body expands the claim** — 2-5 sentences, not a how-to or summary
- **Every note links forward** — at least one [[wiki link]] to a related note or map
- **Promote, don't duplicate** — check for existing notes before creating
