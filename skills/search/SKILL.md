---
name: search
description: Vault search. Finds relevant notes through intent classification, multi-dimensional grep, and LLM reranking. Run when the user describes a task, problem, or technical question.
user-invocable: true
allowed-tools: Read, Bash, Glob, Grep
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:search

The vault knows more than what's linked. This skill finds it.

## EXECUTE NOW

**Query: $ARGUMENTS**

Run all steps immediately. Do not ask for clarification first.

> Run this when starting a new task or topic. Do not re-invoke mid-conversation if you have already searched for the same query this session.

---

## Step 1: Load vault path and repo root

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
NOTES_DIR="$VAULT_PATH/notes"
```

If VAULT_PATH is empty:
  output:
  ```
  --=={ codelord:search }==--

    Vault not configured. Run /codelord:setup first.
  ```
  Then stop.

If NOTES_DIR does not exist or is empty:
  output:
  ```
  --=={ codelord:search }==--

    No notes in vault yet.
  ```
  Then stop.

---

## Step 2: Classify intent

From `$ARGUMENTS`, classify the user's intent into one of these categories:

| Intent | Description | Note types to prioritize | Fields to prioritize |
|--------|-------------|--------------------------|------------------|
| `implementation` | Building or adding a feature | `pattern`, `how-to` | technology, topics |
| `design` | Architecture or trade-off decision | `decision`, `trade-off` | topics |
| `debug` | Diagnosing or fixing a problem | `learning`, `anti-pattern` | technology, body |
| `learning` | Understanding a concept | `reference` | title, topics, body |

Output the classified intent before continuing:
```
Intent: implementation
```

---

## Step 3: Extract keywords

Extract 3–5 search terms from `$ARGUMENTS`. Rules:
- Use the nouns and technical terms — not verbs or filler words
- Include abbreviations if they're likely to appear in notes (e.g. "jwt" not "json web token")
- Singular form preferred (e.g. "token" not "tokens"), unless the plural is the canonical technical term (e.g. "migrations")

Output the keywords before continuing:
```
Keywords: jwt, auth, token, stateless
```

---

## Step 4: Multi-dimensional search

Run three grep passes using the keywords from Step 3. For each keyword, run:

**Layer 1 — filename (weight: high)**
```bash
find "$NOTES_DIR" -maxdepth 1 -iname "*KEYWORD*" -type f 2>/dev/null
```

**Layer 2 — frontmatter (weight: high)**
```bash
grep -Erl "topics:.*KEYWORD|technology:.*KEYWORD" "$NOTES_DIR/" 2>/dev/null
```

**Layer 3 — body (weight: medium)**
```bash
grep -ril "KEYWORD" "$NOTES_DIR/" 2>/dev/null
```

Repeat for each keyword. Collect all file paths. Deduplicate. Assign weights:
- Found in Layer 1 or 2: high priority
- Found only in Layer 3: medium priority
- Not found: discard

If no candidates found after all keywords: output `No matching notes found for: KEYWORDS` and stop.

Note: Layer 1 and Layer 2 return full file paths. When presenting results in Step 6, convert to wiki link format: strip the `$NOTES_DIR/` prefix and the `.md` extension. Example: `/Users/mario/vault/notes/jwt-auth-pattern.md` → `[[jwt-auth-pattern]]`.

---

## Step 5: LLM reranking

For each candidate file (highest priority first, cap at 10 candidates):

1. Read the file
2. Evaluate its connection to `$ARGUMENTS` — ask: "Does this note directly inform what the user is trying to do?"
3. Classify as one of:
   - **Direct** — genuinely addresses the user's task or problem
   - **Related** — useful context that might apply
   - **Superficial** — keyword overlap only, not actually relevant

Discard "Superficial" candidates silently. Keep "Direct" and "Related".

If qmd MCP tool is available (`mcp__qmd__vector_search`):
- Run `mcp__qmd__vector_search` with the user's description as query
- Merge results with grep candidates before reranking
- Apply same Direct/Related/Superficial classification
- If the qmd call fails, skip silently and continue with grep candidates only

---

## Step 6: Present results

N = count of notes classified as Direct or Related in Step 5.

Output:

```
--=={ codelord:search }==--

  Query: "$ARGUMENTS"
  Intent: INTENT
  Keywords: KEYWORDS

  Found N relevant notes:

  [direct]
  1. [[note-filename]]
     "One sentence: why this note is directly relevant"

  [related]
  2. [[note-filename]]
     "One sentence: how this note applies"

  Load direct automatically. Load related? (yes / no / 1 2 3)
```

If no "related" notes exist, omit that section and the prompt.
If no notes at all passed reranking: output `No relevant notes found.` and stop.

---

## Step 7: Load confirmed notes into context

- **Direct** notes: read immediately, no confirmation needed
- **Related** notes: read only the ones the user confirms (by "yes", "no", or space-separated numbers matching the list above)

After loading, output:
```
  Loaded: N notes into context

  Proceed with your task — relevant vault knowledge is now active.
```

Do not summarize the loaded notes. Just confirm they are in context.
