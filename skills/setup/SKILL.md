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

Ask these questions conversationally (not as a form). Wait for responses before continuing.

**Question 1:** What kind of developer are you?
- Frontend
- Backend
- Fullstack
- Mobile
- Other (ask them to describe)

**Question 2:** What are your primary languages?
(Examples: TypeScript, Python, Go, Rust, Swift — let them answer freely)

**Question 3:** What frameworks or platforms do you use most?
(Examples: React, Next.js, FastAPI, Rails, Flutter — let them answer freely)

**Question 4:** How do you prefer to work?
- Methodical (spec first, always plan before coding)
- Pragmatic (spec when the feature is complex, move fast otherwise)
- Exploratory (code first, document what worked)

Store these answers as variables for use in later steps:
- STACK_TYPE (frontend/backend/fullstack/mobile/other)
- LANGUAGES (comma-separated list)
- FRAMEWORKS (comma-separated list)
- WORKING_STYLE (methodical/pragmatic/exploratory)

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
cd "$VAULT_PATH"
git init
mkdir -p notes projects self ops/sessions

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
Write that content to `$VAULT_PATH/projects/_template.md`.

Create `self/identity.md` with the user's profile from Step 2:
```markdown
---
description: Developer identity and working preferences for codelord
type: identity
created: YYYY-MM-DD
---

# identity

**Stack:** STACK_TYPE
**Languages:** LANGUAGES
**Frameworks:** FRAMEWORKS
**Working style:** WORKING_STYLE

## Preferences

(Add preferences as you discover them)

## Notes

(Anything else worth remembering about how you work)
```
Replace placeholders with actual values from Step 2.

Create `self/goals.md`:
```markdown
---
description: Current development goals and focus areas
type: goals
created: YYYY-MM-DD
---

# goals

## Current Focus

(What are you building right now?)

## Active Projects

(List your active projects)

## Skills to Develop

(What do you want to get better at?)

## Habits to Build

- Run /codelord:vault at every session start
- Write a spec before implementing any feature
- Run /codelord:done at the end of every session
```

Create `ops/config.yaml`:
```yaml
vault:
  created: YYYY-MM-DD
  owner: ""

stack:
  type: STACK_TYPE
  languages: [LANGUAGES_LIST]
  frameworks: [FRAMEWORKS_LIST]

codelord:
  spec_dir: specs
  vault_path: VAULT_PATH
```

Initial git commit:
```bash
cd "$VAULT_PATH"
git add .
git commit -m "init: codelord vault"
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
--=={ codelord:setup — complete }==--

  Your vault is ready at: VAULT_PATH

  Three habits that make this system work:

  1. START  →  /codelord:vault
     Loads your project's knowledge map and relevant notes.
     Takes 10 seconds. Sets up your context for the session.

  2. CODE   →  /codelord:spec
     Creates or reads a spec before you write a single line of code.
     Specs describe behaviour, not implementation.

  3. END    →  /codelord:done
     Writes a session log and updates your vault.
     Your future self will thank you.

  Optional:  /codelord:remember
     When you find a pattern that applies beyond this project,
     promote it to your vault as an atomic note.

  Pipeline:  /codelord:pipeline [file]
     When you read something worth capturing � drop it in vault/inbox/,
     then run /codelord:pipeline to extract and connect all insights automatically.

  You're ready. Start your next session with /codelord:vault.
```

---

## Step 7: Recommend superpowers

Output:
```
  Recommended companion: superpowers

  codelord handles WHAT to build (specs) and WHAT was learned (vault).
  superpowers handles HOW to build it — TDD, debugging, code review, worktrees.

  Install with:
    claude plugin install https://github.com/obra/superpowers

  Key integration points once installed:
    - Run /superpowers:brainstorming before writing a spec for any complex feature
    - Run /superpowers:test-driven-development during any implementation
    - Run /superpowers:verification-before-completion before /codelord:done
```

Then ask:
> Would you also like me to suggest other skills for your stack? (yes / no)

If yes: invoke the `find-skills` skill (from Vercel Labs —
install from https://skills.sh/vercel-labs/skills/find-skills if not available)
with their stack as context.
If no: end the setup.
