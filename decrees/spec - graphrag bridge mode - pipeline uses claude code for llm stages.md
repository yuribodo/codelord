---
description: GraphRAG pipeline delegates LLM-dependent stages to Claude Code via JSON bridge instead of requiring an external API key
created: 2026-03-09
status: active
---

# spec: graphrag bridge mode

## Purpose

The GraphRAG pipeline currently requires an `ANTHROPIC_API_KEY` to run stages 3 (extract) and 6 (summarize). This forces users to manage and pay for a separate API key even though they're already running inside Claude Code — which is itself a Claude instance.

Bridge mode eliminates this dependency. The pipeline exports LLM prompts as structured JSON, Claude Code processes them, and the pipeline ingests the responses to continue. No API key needed. No external cost.

## Behaviour

- The pipeline accepts a `--bridge` flag that activates bridge mode
- In bridge mode, stage 3 (extract) writes all prompts to a JSON file and exits with a known exit code indicating "waiting for LLM responses"
- The JSON file contains an array of tasks, each with: `id` (chunk id), `stage` (extract|summarize), `prompt` (the full prompt text)
- Claude Code reads the pending tasks file, processes each prompt, and writes responses to a responses JSON file
- The responses file contains an array of objects, each with: `id` (matching the task id), `response` (the LLM output text)
- The pipeline resumes with `--bridge --continue` and ingests the responses file to populate the DB, then proceeds to the next non-LLM stages
- Stage 6 (summarize) follows the same export-process-ingest cycle: pipeline exits with prompts, Claude Code processes, pipeline resumes
- Non-LLM stages (1-load, 2-chunk, 4-build_graph, 5-community, 7-embed) run unchanged
- The `/codelord:index` skill orchestrates the full cycle: run pipeline → detect bridge pause → process prompts → resume pipeline → repeat until done
- If `--bridge` is not passed, the pipeline behaves exactly as before (direct API calls, requires `ANTHROPIC_API_KEY`)
- Bridge files live in `$OUTPUT_DIR/bridge/` and are cleaned up on successful pipeline completion

## Mapping

(Populated as implementation proceeds)

- `generators/graphrag/pipeline.py` — implements `--bridge` flag, export/resume logic
- `generators/graphrag/extractor.py` — implements prompt export in bridge mode (skip API call, return prompt instead)
- `generators/graphrag/summarizer.py` — implements prompt export in bridge mode
- `skills/index/SKILL.md` — orchestrates bridge cycle (run → process → resume → repeat)
