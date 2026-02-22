# Vault Structure Template

This template describes the folder structure and initial files created by `/codelord:setup`.

## Directory Layout

```
vault/
├── notes/           ← atomic dev knowledge notes (one insight per file)
├── projects/        ← project knowledge maps
│   └── _template.md ← project map template
├── self/
│   ├── identity.md  ← user profile: stack, preferences, working style
│   └── goals.md     ← dev goals and current focus areas
└── ops/
    ├── config.yaml  ← vault configuration
    └── sessions/    ← session logs (written by /codelord:done)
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
