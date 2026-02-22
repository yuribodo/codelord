---
name: scan
description: Scan a codebase and extract its patterns, conventions, and architecture into the vault. Creates a project map and surfaces generalizable patterns. Run when starting work in an unfamiliar codebase or onboarding to an existing project.
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:scan

Starting in a codebase you don't know? Run this. It reads the structure, identifies the patterns and conventions the project uses, creates a project map in your vault, and surfaces anything generalizable for promotion.

## EXECUTE NOW

Run immediately on invocation.

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: `Run /codelord:setup first.` Then stop.

---

## Step 2: Identify the Project

```bash
# Project identity
if git rev-parse --git-dir > /dev/null 2>&1; then
  PROJECT=$(basename "$(git rev-parse --show-toplevel)")
  REPO_ROOT=$(git rev-parse --show-toplevel)
  BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
  COMMIT_COUNT=$(git rev-list --count HEAD 2>/dev/null || echo "unknown")
  LAST_COMMIT=$(git log -1 --pretty="%s" 2>/dev/null || echo "unknown")
else
  PROJECT=$(basename "$(pwd)")
  REPO_ROOT=$(pwd)
  BRANCH="no-git"
fi

echo "PROJECT=$PROJECT"
echo "REPO_ROOT=$REPO_ROOT"
echo "BRANCH=$BRANCH"
```

---

## Step 3: Map the Project Structure

Explore the repository systematically. Run these in parallel:

```bash
# Top-level structure
ls -la "$REPO_ROOT"

# Package/dependency files — reveals stack
find "$REPO_ROOT" -maxdepth 2 -name "package.json" -o -name "requirements.txt" -o -name "Cargo.toml" -o -name "go.mod" -o -name "pom.xml" -o -name "Gemfile" -o -name "pyproject.toml" -o -name "composer.json" 2>/dev/null | head -10

# Config files — reveals tooling
find "$REPO_ROOT" -maxdepth 2 -name "*.config.*" -o -name ".eslintrc*" -o -name "tsconfig.json" -o -name "vite.config*" -o -name "next.config*" -o -name "webpack.config*" -o -name "jest.config*" -o -name "vitest.config*" 2>/dev/null | head -20

# Source directory depth
find "$REPO_ROOT/src" -maxdepth 3 -type d 2>/dev/null || find "$REPO_ROOT" -maxdepth 3 -type d -not -path "*/node_modules/*" -not -path "*/.git/*" -not -path "*/dist/*" -not -path "*/build/*" 2>/dev/null | head -40

# Test structure
find "$REPO_ROOT" -maxdepth 4 -type d -name "__tests__" -o -name "tests" -o -name "test" -o -name "spec" -o -name "__spec__" 2>/dev/null | grep -v node_modules | head -10

# Spec/decrees directory (existing spec-driven setup)
ls "$REPO_ROOT/specs" 2>/dev/null || ls "$REPO_ROOT/decrees" 2>/dev/null || echo "no-specs-dir"
```

Read key files based on what was found:
- `package.json` or equivalent → extract dependencies, scripts, engine requirements
- `README.md` or `README` → project description, setup instructions
- Main config file → build setup, aliases, environment config

---

## Step 4: Identify Tech Stack

From the dependency and config files discovered in Step 3, determine:

| Dimension | What to identify |
|-----------|-----------------|
| **Languages** | TypeScript / JavaScript / Python / Go / Rust / etc. |
| **Runtime** | Node / Bun / Deno / Python / etc. |
| **Framework** | React / Next.js / Vue / FastAPI / Rails / etc. |
| **Styling** | CSS Modules / Tailwind / styled-components / etc. |
| **State** | Redux / Zustand / Context / Jotai / etc. |
| **Data layer** | Prisma / Drizzle / SQLAlchemy / raw SQL / etc. |
| **Testing** | Jest / Vitest / Pytest / Playwright / Cypress / etc. |
| **Build** | Vite / webpack / esbuild / Turbo / etc. |
| **Deployment** | Vercel / Railway / Docker / k8s / etc. |

---

## Step 5: Extract Conventions and Patterns

Scan the source code for the conventions this project uses. Look for:

### File and Folder Conventions
```bash
# Naming convention for components/modules
find "$REPO_ROOT/src" -name "*.tsx" -o -name "*.ts" 2>/dev/null | grep -v node_modules | head -30
# Are files PascalCase, kebab-case, camelCase?

# Barrel exports
find "$REPO_ROOT/src" -name "index.ts" -o -name "index.tsx" 2>/dev/null | grep -v node_modules | head -10

# Feature folders vs type folders (components/Button vs features/auth/components)
find "$REPO_ROOT/src" -maxdepth 3 -type d 2>/dev/null | grep -v node_modules | head -30
```

### Code Conventions
Read 2-3 representative source files from different areas (a component, a utility, a service/API route):

Look for:
- **Import style** — absolute paths with aliases? Relative? Path alias prefix (`@/`, `~/`)?
- **Component pattern** — function declarations or arrow functions? Named or default exports?
- **Error handling** — try/catch, Result types, error boundaries, custom error classes?
- **Async pattern** — async/await everywhere? Promises? Both?
- **Type strategy** — strict TypeScript? Loose? JSDoc only?
- **Testing style** — unit tests per file? Integration-heavy? Test doubles style (mocks vs stubs)?
- **State management pattern** — how is state structured and shared?

### Architecture Patterns
```bash
# API route structure
find "$REPO_ROOT" -path "*/api/*" -name "*.ts" 2>/dev/null | grep -v node_modules | head -20
find "$REPO_ROOT" -path "*/pages/api/*" 2>/dev/null | head -10
find "$REPO_ROOT/src" -name "route.ts" -o -name "handler.ts" 2>/dev/null | head -10

# Database access layer
find "$REPO_ROOT" -name "*.prisma" -o -name "schema.sql" 2>/dev/null | head -5
find "$REPO_ROOT/src" -type d -name "db" -o -name "database" -o -name "repositories" 2>/dev/null

# Service/domain layer
find "$REPO_ROOT/src" -type d -name "services" -o -name "domain" -o -name "lib" 2>/dev/null
```

---

## Step 6: Check for Existing Specs

```bash
ls "$REPO_ROOT/specs"/*.md 2>/dev/null | head -20
ls "$REPO_ROOT/decrees"/*.md 2>/dev/null | head -20
ls "$REPO_ROOT/memory"/*.md 2>/dev/null | head -10
```

If specs exist: read 1-2 to understand what has already been documented. Note what appears specced vs. what appears undocumented.

---

## Step 7: Report Findings

Present a structured summary before writing anything:

```
--=={ codelord:scan }==--

  Project: PROJECT (BRANCH)
  Location: REPO_ROOT

  Stack:
    Runtime:    [node/bun/python/etc]
    Language:   [TypeScript/Python/etc]
    Framework:  [Next.js/FastAPI/etc]
    Styling:    [Tailwind/CSS Modules/etc]
    Testing:    [Vitest/pytest/etc]
    Build:      [Vite/etc]

  Structure: [brief description — e.g. "Next.js App Router, src/ layout, feature-based folders"]

  Conventions detected:
    - [convention 1: e.g. "kebab-case file names, PascalCase components"]
    - [convention 2: e.g. "absolute imports via @/ alias"]
    - [convention 3: e.g. "async/await throughout, no Promises directly"]
    - [convention 4: e.g. "co-located tests: *.test.ts next to source"]

  Architecture patterns:
    - [pattern 1: e.g. "API routes in app/api/, one route.ts per endpoint"]
    - [pattern 2: e.g. "Prisma as the only database access layer"]
    - [pattern 3: e.g. "Server Components by default, Client Components opt-in"]

  Specs: [N specs found in specs/ | no spec dir found]

  Generalizable patterns (worth promoting to vault):
    - [pattern if clearly generalizable — e.g. "co-located tests reduce navigation cost"]
    - [or: "none obvious — patterns are project-specific"]

  Create project map in vault? (yes / no)
  [If generalizable patterns found:] Promote patterns to vault? (yes / no / later)
```

**Wait for response before writing anything.**

---

## Step 8: Create Project Map

If the user says yes, write to `$VAULT_PATH/projects/$PROJECT.md` using the project template.

Read the template from `${CLAUDE_PLUGIN_ROOT}/generators/project-template.md` and populate it:

```markdown
---
description: Project knowledge map for PROJECT
type: project
status: active
created: TODAY
---

# project: PROJECT

**Location:** REPO_ROOT
**Stack:** [primary tech summary]
**Status:** active

[One-line description from README or inferred from codebase]

## Vault Knowledge Applied Here

[Leave empty for now — populated as relevant vault notes are identified]
- (none yet — run /codelord:vault after adding notes to vault/notes/)

## Patterns Promoted From This Project

(Populated as insights generalize beyond the project)

## Active Branch Context

**Branch:** BRANCH
**Phase:** initial scan

Codebase scanned. Conventions and architecture mapped. No active implementation work yet.

### Key Conventions
- [convention 1]
- [convention 2]
- [convention 3]

### Architecture Notes
- [pattern 1]
- [pattern 2]

### Specs Status
[N specs found in specs/ | No spec directory — run /codelord:spec before implementing features]

### Open Items

- [ ] Add relevant vault notes to "Vault Knowledge Applied Here" section
- [ ] Create specs for any features that lack them

## Session History

- TODAY: Initial codebase scan via /codelord:scan
```

---

## Step 9: Promote Generalizable Patterns

For each pattern identified as generalizable (applies beyond this project), offer to create an atomic note via `/codelord:remember`.

A pattern is generalizable if:
- It would apply in any project using the same stack
- It's a design decision with implications beyond this codebase
- It represents a lesson learned that shouldn't be re-learned next project

A pattern is NOT generalizable if:
- It's a project-specific naming convention with no broader implication
- It's a business-logic decision specific to this domain
- It's a framework default that everyone uses

For each promotable pattern, invoke the remember skill flow:
- Claim title (the generalizable insight)
- Description (scope and mechanism)
- Type (pattern / decision / learning)
- Technology (if stack-specific)

---

## Step 10: Output

```
--=={ codelord:scan — complete }==--

  Project map: vault/projects/PROJECT.md [created | already existed]
  Patterns promoted: N [or: none promoted yet]

  You're ready to work. Suggested next steps:

  1. /codelord:vault — load this project's context at future session starts
  2. /codelord:spec  — write a spec before starting any feature implementation
  3. /codelord:graph — after adding vault notes, check graph health
```

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| Not in a git repo | Use directory name as project name; note absence of git |
| Monorepo | Map the workspace root; offer to also scan individual packages |
| Very large codebase | Focus on top-level structure + one representative sample per layer |
| Project map already exists | Show existing map, offer to update conventions section |
| No source code yet (empty project) | Note it's empty; still create project map; suggest running again after first commit |
| Specs already exist | List them; incorporate into project map under "Specs Status" |
