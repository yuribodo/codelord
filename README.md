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

### Core Workflow

| Skill | Description |
|-------|-------------|
| `/codelord:setup` | First-time onboarding wizard — creates your vault and configures the plugin |
| `/codelord:vault` | 80/20 context loader — loads project map and directly relevant notes |
| `/codelord:spec` | Spec-driven dev wizard — creates or updates a spec for the current feature |
| `/codelord:remember` | Knowledge capture — promotes a generalizable pattern to your vault |
| `/codelord:done` | Session close — writes session log and updates vault state |

### Navigation and Analysis

| Skill | Description |
|-------|-------------|
| `/codelord:scan` | Codebase explorer — maps structure, stack, and conventions into your vault |
| `/codelord:drift` | Divergence detector — checks specs vs vault patterns vs actual code |
| `/codelord:graph [op]` | Knowledge graph analysis — health, orphans, clusters, hubs, synthesis opportunities |

### Knowledge Graph Maintenance

| Skill | Description |
|-------|-------------|
| `/codelord:connect [note]` | Forward connections — links a new note to existing vault notes |
| `/codelord:update [note]` | Backward pass — updates older notes to reference a newly created one |
| `/codelord:review [note]` | Quality audit — checks atomic note rules: one claim, valid links, good description |
| `/codelord:weave` | Missing link finder — detects plain-text references that should be wiki links |

### Knowledge Pipeline

| Skill | Description |
|-------|-------------|
| `/codelord:seed [file]` | Queue a source file for full pipeline processing |
| `/codelord:document` | Immediate processing — extracts claims from a source without queuing |
| `/codelord:ralph N` | Phased queue processor — runs exactly N phases from the queue |
| `/codelord:pipeline [file]` | Full pipeline orchestration — seed → extract → connect → review in one command |

## Recommended Companion

Install **[superpowers](https://github.com/obra/superpowers)** alongside codelord.

```bash
claude plugin install https://github.com/obra/superpowers
```

The two plugins are complementary:

| codelord | superpowers |
|----------|-------------|
| WHAT to build (specs) | HOW to build it (execution workflows) |
| WHAT was learned (vault) | HOW to build right (TDD, debugging, review) |
| Knowledge accumulation | Quality enforcement |

Key integration points:

| Before... | Use superpowers first |
|-----------|----------------------|
| Writing a spec for a complex feature | `superpowers:brainstorming` |
| Any implementation | `superpowers:test-driven-development` |
| Running `/codelord:done` | `superpowers:verification-before-completion` |

## Philosophy

**Vault = generalizable.** Patterns that apply across projects live in the vault.
**Specs = per-project.** What a feature should do lives in `eidos/` alongside the code.
**Context = on-demand.** Load only what the current task needs. Never preload speculatively.

## License

MIT
