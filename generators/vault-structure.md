# Vault Structure Template

This template describes the folder structure and initial files created by `/codelord:setup`.

## Directory Layout

```
vault/
├── inbox/           ← source files waiting to be processed
│   └── archive/     ← sources after seeding (permanent record)
├── notes/           ← atomic dev knowledge notes (one insight per file)
├── projects/        ← project knowledge maps
│   └── _template.md
├── self/
│   ├── identity.md
│   └── goals.md
└── ops/
    ├── config.yaml
    ├── sessions/    ← session logs (written by /codelord:done)
    └── queue/       ← processing queue for /codelord:ralph pipeline
        └── queue.json ← task queue (phase-tracked per claim)
```

## Initial Files

### notes/
Empty at init. Populated as patterns are discovered and promoted via `/codelord:remember`.

### projects/_template.md
See `generators/project-template.md` for the full template content.

### self/identity.md
Created during `/codelord:setup` with user's profile derived from conversation.

Fields derived from setup conversation:
- Name (optional)
- Tech stack (frontend / backend / fullstack / mobile)
- Primary languages and frameworks
- Working style and preferences

### self/goals.md
Created during `/codelord:setup` with starter dev goals.

Fields:
- Current focus
- Active projects
- Skills to develop
- Habits to build

### ops/config.yaml
Created during `/codelord:setup`.

```yaml
vault:
  created: YYYY-MM-DD
  owner: <name>

stack:
  type: frontend | backend | fullstack | mobile
  languages: []
  frameworks: []

codelord:
  spec_dir: specs
  vault_path: <absolute path to vault>
```

### ops/sessions/
Empty directory at init. Session logs written here by `/codelord:done`.

### inbox/
Drop source files here for processing via `/codelord:pipeline`. Sources are archived after seeding.

### inbox/archive/
Permanent archive of all processed sources. Created by `/codelord:seed`. Format: `YYYY-MM-DD-<slug>/`.

### ops/queue/
Processing queue for the ralph pipeline. Contains:
- `queue.json` — task queue tracking all claims through phases (create → connect → update → review)
- Per-claim task files (`<batch>-NNN.md`) — context and phase state for each claim
- `archive/` — completed task files after processing
