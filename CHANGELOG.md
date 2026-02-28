# Changelog

All notable changes to codelord are documented here.

Format: [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

---

## [1.0.0] — 2026-02-28

Initial public release.

### Core workflow skills

- `/codelord:setup` — First-time onboarding wizard. Creates the vault, scaffolds initial files, configures the plugin.
- `/codelord:vault` — 80/20 context loader. Loads project map and directly relevant notes at session start.
- `/codelord:spec` — Spec-driven dev wizard. Creates or updates a spec before any implementation.
- `/codelord:remember` — Knowledge capture. Promotes a generalizable pattern to the vault.
- `/codelord:done` — Session close. Writes session log, updates project map branch context.

### Knowledge pipeline skills

- `/codelord:document` — Extracts dev knowledge from external sources (URLs, files, pasted text) into vault atomic notes.
- `/codelord:seed` — Queues a source file for full pipeline processing.
- `/codelord:ralph N` — Processes N tasks from the vault queue with isolated subagent context per phase.
- `/codelord:pipeline` — End-to-end source processing: seed → extract → connect → review.

### Navigation and analysis skills

- `/codelord:search` — Vault search with intent classification and LLM reranking.
- `/codelord:scan` — Scans an unfamiliar codebase and extracts its patterns into the vault.
- `/codelord:drift` — Detects divergence between vault knowledge and project reality.
- `/codelord:health` — Consolidated vault and project health check.
- `/codelord:graph` — Knowledge graph analysis: density, orphans, synthesis gaps, influence ranking.

### Graph maintenance skills

- `/codelord:connect` — Forward connections phase. Finds connections between a new note and existing notes.
- `/codelord:update` — Backward connections phase. Updates old notes to reference a new one.
- `/codelord:review` — Quality verification: recite, validate, check.
- `/codelord:weave` — Discover missing links and prune broken ones across the vault.

### Hooks

- `SessionStart` — Loads vault context automatically at session start.
- `UserPromptSubmit` — Enforces skill routing on every prompt.

### Specs

- `decrees/spec - core workflow` — session habits close the loop between vault and code
- `decrees/spec - knowledge pipeline` — phased processing respects context limits
- `decrees/spec - knowledge graph maintenance` — vault notes stay connected through four dedicated skills
- `decrees/spec - navigation and analysis` — spec and vault health are complementary views of drift
