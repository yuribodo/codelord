---
name: setup
description: First-time onboarding wizard. Creates the user's vault, scaffolds initial files, and configures codelord. Run once when installing the plugin for the first time.
user-invocable: true
allowed-tools: Read, Write, Edit, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:setup

Welcome to codelord — the supreme being of code. This wizard creates your personal knowledge vault and configures the plugin. It takes about 5 minutes.

## EXECUTE NOW

Run this wizard step by step. Do not skip steps.

---

## Step 1: Welcome

Output exactly:

```
--=={ codelord:setup }==--

          ╭──────────────╮
         ╱  ◉          ◉  ╲
        │      ────────     │
         ╲                 ╱
          ╰──────┬─────────╯
    ═════════════╪═════════════
                 ║
         T H E   L O R D

  I am the Lord. Spec-first. Vault-driven. Context-aware.

  I will:
  1. Create your personal vault — a git repo for your dev knowledge
  2. Configure codelord with your stack and preferences
  3. Teach you the three daily habits that close the loop between code and knowledge

  This takes about 5 minutes. Let's start.
```

---

## Step 2: Discover Stack

Ask five questions. One at a time — wait for the answer before asking the next.
Every question offers options. If they pick "Other", ask them to describe — use their words verbatim.

**Question 1:** "What kind of developer?"
- Frontend
- Backend
- Fullstack
- Mobile
- Other — ask them to describe

**Question 2:** "What are you building right now?"
- Web app
- API / backend service
- CLI tool
- Mobile app
- Library / package
- Other — ask them to describe

Follow up: "What's it called?" (short text — just the project name)

**Question 3:** "Primary stack?"
- TypeScript + React / Next.js
- TypeScript + Node.js / Express
- Python + FastAPI / Django
- Go
- Java / Kotlin
- Ruby on Rails
- Other — ask them to describe

**Question 4:** "How do you work?"
- Spec first — always plan before coding
- Pragmatic — spec when it's complex, move fast otherwise
- Exploratory — code first, document what worked
- Other — ask them to describe

Store these answers as variables for use in later steps:
- STACK_TYPE (frontend/backend/fullstack/mobile/other)
- CURRENT_FOCUS (what they're building — their words or the option they picked)
- CURRENT_PROJECT (name from the follow-up to Q2)
- LANGUAGES (comma-separated list, extracted from Q3)
- FRAMEWORKS (comma-separated list, extracted from Q3)
- WORKING_STYLE (methodical/pragmatic/exploratory)

---

## Step 2.5: Suggest Companion Skills

Immediately after Step 2 — before vault setup. Do not ask. Build the list from STACK_TYPE and FRAMEWORKS, then output it.

**Build recommendation list:**

Always include:
- **superpowers** — TDD, systematic debugging, code review, git worktrees. The HOW to codelord's WHAT.
  `claude plugin install https://github.com/obra/superpowers`

Include if STACK_TYPE is frontend or fullstack, OR FRAMEWORKS contains React / Next.js / Vue / Svelte:
- **frontend-design** — production-grade UI components, premium design patterns.
  (discoverable via find-skills)

Include if FRAMEWORKS contains React or Next.js:
- **vercel-react-best-practices** — React/Next.js performance patterns from Vercel Engineering.
  (discoverable via find-skills)

Always include as last item:
- **find-skills** — discover skills for any tool or workflow in your stack.
  (discoverable via find-skills)

**Output format** (adapt list to what applies):

```
--=={ codelord:setup — companion skills }==--

  Based on your stack:

  [1] superpowers
      codelord handles WHAT to build. superpowers handles HOW.
      TDD, debugging, code review, worktrees.
      → claude plugin install https://github.com/obra/superpowers

  [2] frontend-design                        (if applicable)
      Production-grade UI components and design patterns.

  [3] vercel-react-best-practices            (if applicable)
      React/Next.js performance patterns from Vercel Engineering.

  [2/3/4] find-skills
      Discover skills for any tool in your stack.

  For skills without an install URL above, run /find-skills after setup.

  Install superpowers now? (yes / skip)
```

If yes: run `claude plugin install https://github.com/obra/superpowers`
After install or skip: continue to Step 3.

---

## Step 3: Configure Vault Location

Ask:
> Where should I create your vault repository?
> Default: `~/vault`

Accept their answer. If they press Enter or say "default", use `~/vault`.

Also ask:
> What should the vault repo be named?
> Default: `vault`

Store as:
- VAULT_PARENT (directory where vault will live, e.g. `~/` or `/Users/mario/`)
- VAULT_NAME (repo name, e.g. `vault`)
- VAULT_PATH (full path: VAULT_PARENT + VAULT_NAME)

Expand `~` to the actual home directory using:
```bash
VAULT_PATH=$(eval echo "$VAULT_PATH")
```

---

## Step 4: Create the Vault

Run these commands:

```bash
mkdir -p "$VAULT_PATH"
git init "$VAULT_PATH"
mkdir -p "$VAULT_PATH/notes" "$VAULT_PATH/projects" "$VAULT_PATH/self" "$VAULT_PATH/ops/sessions"

# Create inbox and queue infrastructure
mkdir -p "$VAULT_PATH/inbox/archive"
mkdir -p "$VAULT_PATH/ops/queue/archive"

# Create empty queue
cat > "$VAULT_PATH/ops/queue/queue.json" << 'QEOF'
{
  "phase_order": {
    "claim": ["create", "connect", "update", "review"],
    "enrichment": ["enrich", "connect", "update", "review"]
  },
  "tasks": []
}
QEOF
```

Create `projects/_template.md` by reading the template from the plugin:
```bash
# The plugin root is accessible via CLAUDE_PLUGIN_ROOT env var
# Read generators/project-template.md from the plugin directory
cat "${CLAUDE_PLUGIN_ROOT}/generators/project-template.md"
```
If the file exists: write that content to `$VAULT_PATH/projects/_template.md`.

If the file does NOT exist: use the Write tool to create `$VAULT_PATH/projects/_template.md` with this minimal template:
```markdown
---
description: Project map for PROJECT
type: project-map
created: YYYY-MM-DD
---

# PROJECT

## Overview

(Brief description of what this project does and why it exists)

## Tech Stack

(Languages, frameworks, key libraries)

## Vault Knowledge Applied Here

(Links to vault notes relevant to this project — added as you work)

## Active Branch Context

**Branch:** main

## Session History

(One-line summaries added by /codelord:done)

## Open Items

- [ ] (Tasks, questions, decisions pending)
```
Replace `PROJECT` with the actual project name and `YYYY-MM-DD` with today's date.

Create `self/identity.md` with the user's profile from Step 2:
```markdown
---
description: Developer identity and working preferences for codelord
type: identity
created: YYYY-MM-DD
---

# identity

**Stack:** [how the user described their stack in Q2, verbatim or lightly normalized]
**Working style:** WORKING_STYLE

## Currently building

CURRENT_FOCUS

## Preferences

(Populated as sessions accumulate)
```
Replace placeholders with actual values from Step 2. Use the user's own words for the stack description — do not normalize to a generic label.

Create `self/goals.md`:
```markdown
---
description: Current development goals and focus areas
type: goals
created: YYYY-MM-DD
---

# goals

## Current Focus

CURRENT_FOCUS

## Active Projects

- [[CURRENT_PROJECT]] — in progress

## Skills to Develop

(Captured via /codelord:remember as sessions accumulate)

## Habits to Build

- Run /codelord:vault at every session start
- Write a spec before implementing any feature
- Run /codelord:done at the end of every session
```
Replace CURRENT_FOCUS and CURRENT_PROJECT with actual values from Step 2.

Create `self/methodology.md`:
```markdown
---
description: How codelord processes, connects, and maintains development knowledge
type: methodology
created: YYYY-MM-DD
---

# methodology

## Principles

- Prose-as-title: every note is a statement about how something works — a claim, not a label
- Wiki links: connections between notes form a navigable knowledge graph
- Vault = generalizable. Project = specific. Never duplicate across the boundary.
- Capture fast, process slow — inbox is for speed, notes/ is for quality
- Context is finite. Load only what the current task needs.

## Process

### Document
When encountering a pattern, reference, or technique, extract the core knowledge and create a structured note. Each note gets a prose title that works as a standalone statement: "useCallback prevents unnecessary re-renders in list components" — not "useCallback notes."

### Connect
After documenting, look for connections to existing knowledge. Does this React pattern relate to a performance decision on another project? Does this technique link to an existing note? Cross-project connections are the highest-value links. Run `/codelord:connect` after creating any note.

### Update
When new information changes or extends existing notes, revisit and update them. Tech moves fast — a note about a deprecated API should get flagged and updated, not left to mislead. Run `/codelord:update` to do the backward pass.

### Review
Quality check: does the note have a good description? Does the title work as a prose sentence? Are the connections meaningful? Is the schema complete? Run `/codelord:review` to audit.

## Session Rhythm

1. **Start** → `/codelord:vault` — load project map and relevant notes
2. **Before coding** → `/codelord:spec` — spec describes behaviour, not implementation
3. **Mid-session discovery** → `/codelord:remember` — promote generalizable patterns now
4. **End** → `/codelord:done` — write session log, update project map, persist patterns

## Related

- [[identity]]
- [[goals]]
```
Replace `YYYY-MM-DD` with today's date.

Create `ops/config.yaml`:
```yaml
vault:
  created: YYYY-MM-DD
  owner: ""

stack:
  type: STACK_TYPE
  languages: [LANGUAGES_LIST]
  frameworks: [FRAMEWORKS_LIST]
  working_style: WORKING_STYLE

codelord:
  spec_dir: decrees
  vault_path: VAULT_PATH
  current_project: CURRENT_PROJECT
```
Replace all placeholders with actual values from Step 2.

Create `vault/README.md` with today's date substituted for `YYYY-MM-DD`:
```markdown
---
description: Vault structure, growth mechanics, and daily use reference
type: orientation
created: YYYY-MM-DD
---

# vault

A dev knowledge graph. One claim per file. Every link is a discovered relationship.

## Directories

| Directory | What goes here |
|-----------|----------------|
| `notes/` | Atomic vault notes — generalizable patterns, one claim per file |
| `projects/` | Per-project maps — decisions, session history, active context |
| `self/` | Developer identity, goals, current focus |
| `ops/` | Sessions, queue, config — operational infrastructure |
| `inbox/` | Sources waiting to be processed into notes |

## Vault vs. Project

**Vault = generalizable.** A pattern that applies to more than one project belongs in `notes/`.
**Project = specific.** Specs, decisions, and session history belong in `projects/` and `decrees/`.

Never duplicate: if something lives in vault, don't repeat it in the project.

## How it grows

1. `/codelord:vault` — loads project map + relevant notes at session start
2. Work. When you discover something generalizable: `/codelord:remember` → promotes to `notes/`
3. `/codelord:done` — writes session log, updates project map, promotes patterns

Notes accumulate in `notes/`. Projects accumulate in `projects/`. Graph grows denser over time.

## The atomic note model

One file = one claim. Title works as a prose sentence:

- "Optimistic UI updates require server reconciliation on failure"
- "TypeScript discriminated unions eliminate impossible states at the type level"

Required YAML: `description` (one sentence adding info beyond the title), `type: note`, `created: YYYY-MM-DD`.
Every note links to at least one other note or knowledge map.

## Three daily habits

1. `/codelord:vault` — load context
2. `/codelord:spec` — spec before code
3. `/codelord:done` — persist what was learned
```

Create a seed note in `vault/notes/` — one atomic note generated from the user's stack:

**LLM instruction:** Generate ONE real, specific technical insight based on LANGUAGES, FRAMEWORKS, and CURRENT_FOCUS. The insight must be a true, non-obvious claim applicable to this stack — not a placeholder. Title is a prose sentence stating the claim.

Examples by stack (adapt to actual values):
- TypeScript + React/Next.js → `TypeScript discriminated unions eliminate impossible states in React component props.md`
- Python + FastAPI → `FastAPI dependency injection separates validation logic from route handlers.md`
- Go → `Go's explicit error return forces failure paths to be first-class code.md`
- Node.js → `Event loop blocking in Node.js degrades all concurrent requests equally.md`

Write the note to `$VAULT_PATH/notes/<generated-title>.md` using this format:

```markdown
---
description: [one sentence adding context beyond the title — no period at end]
type: note
created: YYYY-MM-DD
tags: [LANGUAGES, FRAMEWORKS]
---

# [title as prose assertion]

[2-3 paragraphs explaining the claim with practical examples from the user's stack]

## Related

(Links to other notes added via /codelord:connect)
```

Replace `YYYY-MM-DD` with today's date. Make the content specific — this note demonstrates the atomic model with real knowledge, not a template.

Initial git commit:
```bash
git -C "$VAULT_PATH" add .
git -C "$VAULT_PATH" commit -m "init: codelord vault"
```

---

## Step 5: Configure Plugin

Write the vault path to the plugin's config file:

```bash
echo "vault_path=$VAULT_PATH" > "${CLAUDE_PLUGIN_ROOT}/.codelord-config"
```

This file is gitignored — each user has their own local copy.
The line `vault_path=VAULT_PATH` stores the path for all future sessions.

---

## Step 6: Explain the Three Daily Habits

Output:
```
--=={ codelord:setup — vault ready }==--

  Your vault is ready at: VAULT_PATH

  Three habits that make this system work:

  1. START  ->  /codelord:vault
     Loads your project's knowledge map and relevant notes.
     Takes 10 seconds. Sets up your context for the session.

  2. CODE   ->  /codelord:spec
     Creates or reads a spec before you write a single line of code.
     Specs describe behaviour, not implementation.

  3. END    ->  /codelord:done
     Writes a session log and updates your vault.
     Your future self will thank you.

  Optional:  /codelord:remember
     For patterns discovered mid-session, outside of a /codelord:done run.
     (done promotes patterns automatically at session end.)

  Pipeline:  /codelord:pipeline [file]
     For articles, docs, or posts worth capturing: drop in vault/inbox/,
     then run /codelord:pipeline to extract and connect all insights.
```

---

## Step 7: Discover More Skills

If the user wants to explore beyond the suggestions from Step 2.5, invoke the `find-skills` skill with their stack as context (install from https://skills.sh/vercel-labs/skills/find-skills if not available).

Skip this step if the user didn't ask for more suggestions — Step 2.5 already covered the essentials.

---

## Step 8: Scan Current Project

After vault is configured, offer to map the current project immediately:

```
Would you like me to scan this project now?
This creates a project map in your vault so /codelord:vault has context to load next session.

(yes / no / later)
```

If yes: invoke `/codelord:scan` immediately.
If no or later: skip and report.
If later: inform user to run `/codelord:scan` at the start of their next session.

Output:

```
--=={ codelord:setup — complete }==--

  Vault configured: VAULT_PATH
  [Project scanned: vault/projects/PROJECT.md created]
  [Project scan: skipped — run /codelord:scan when ready]

  Three daily habits:
    1. /codelord:vault  — load context at session start
    2. /codelord:spec   — spec before implementation
    3. /codelord:done   — persist at session end
```
