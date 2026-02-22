---
tldr: Spec for the three navigation and analysis skills — scan, drift, graph
---

# Navigation and Analysis

The navigation skills help orient in unfamiliar codebases, detect divergence
between specs and code, and analyse the structural health of the knowledge vault.
Together they answer: where am I, what has drifted, and how healthy is the vault?

## Target

Codebases drift from their specs. Vault notes drift from the technologies they describe.
Knowledge graphs become fragmented as notes accumulate. These three skills make divergence
and structure visible — none of them modify anything, they only report.

## Behaviour

- `scan` explores an unfamiliar codebase and produces a project summary for vault onboarding
- `scan` reads entry points, directory structure, key files, and outputs a project map draft
- `drift` compares spec claims against current code and Mapping entries
- `drift` has three modes: spec/vault (do specs contradict vault patterns?), vault/code (do vault patterns match actual code?), staleness (are vault notes about current tech up to date?)
- `drift` flags claims with no mapping, mappings to missing files, and implementation that contradicts the spec
- `drift` surfaces divergence explicitly — never silently ignores it
- `graph` analyses the vault's knowledge graph structure across multiple operations: health, triangles, bridges, clusters, hubs, siblings, forward, backward, query
- `graph health` reports density, orphans, dangling links, and knowledge map coverage
- `graph` interprets structural findings in terms of dev knowledge and suggests concrete next steps

## Verification

- Run `/codelord:scan` in a new project — project map draft created at `vault/projects/<name>.md` after confirmation
- Run `/codelord:drift` with a known spec/code mismatch — mismatch reported with severity and action
- Run `/codelord:graph health` — density, orphan count, dangling links, and map coverage all reported
- Run `/codelord:graph forward [[note]]` — tree of outgoing links displayed with descriptions
- All three skills are read-only and never modify specs, vault notes, or code automatically

## Interactions

- Depends on [[spec - core workflow - session habits close the loop between vault and code]] for vault path and spec location
- `drift` reads specs from `decrees/` if present, falls back to `specs/`
- `graph` results feed action suggestions toward [[spec - knowledge graph maintenance - vault notes stay connected through four dedicated skills]]

## Mapping

- `skills/scan/SKILL.md` — implements codebase exploration and project map creation
- `skills/drift/SKILL.md` — implements spec/code divergence detection
- `skills/graph/SKILL.md` — implements knowledge graph analysis operations
