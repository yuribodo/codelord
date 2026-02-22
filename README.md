# codelord

The supreme being of code. Spec-driven development + growing knowledge base in one plugin.

The Lord programs spec-first, accumulates knowledge over time, and loads only what the current task needs. One plugin. One identity. One way to work.

## Install

```bash
claude plugin install https://github.com/yuribodo/codelord
```

## First Run

```
/codelord:setup
```

The setup wizard will:
1. Ask about your tech stack and preferences
2. Create your personal vault repository
3. Configure the plugin with your vault path
4. Explain the three daily habits

## Daily Workflow

| Step | Command | When |
|------|---------|------|
| Start | `/codelord:vault` | Every session — loads project context |
| Spec | `/codelord:spec` | Before any implementation — ensures you have a spec |
| Code | — | Implement against the spec |
| Capture | `/codelord:remember` | When you find a generalizable pattern |
| End | `/codelord:done` | End of session — persists what was learned |

## Skills

| Skill | Description |
|-------|-------------|
| `/codelord:setup` | First-time onboarding wizard — creates your vault and configures the plugin |
| `/codelord:vault` | 80/20 context loader — loads project map and directly relevant notes |
| `/codelord:spec` | Spec-driven dev wizard — creates or updates a spec for the current feature |
| `/codelord:remember` | Knowledge capture — promotes a generalizable pattern to your vault |
| `/codelord:done` | Session close — writes session log and updates vault state |

## Philosophy

**Vault = generalizable.** Patterns that apply across projects live in the vault.  
**Specs = per-project.** What a feature should do lives in `specs/` alongside the code.  
**Context = on-demand.** Load only what the current task needs. Never preload speculatively.

## License

MIT
