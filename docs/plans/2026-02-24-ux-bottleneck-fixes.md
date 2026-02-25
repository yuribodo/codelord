# Codelord UX Bottleneck Fixes — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Eliminar os 7 bottlenecks identificados na simulação de usuário, tornando o codelord mais fluido e resistente a falhas de disciplina.

**Architecture:** Todas as mudanças são em arquivos markdown (SKILL.md e hooks shell). Sem código compilado. Cada fix é isolado — um arquivo por task.

**Tech Stack:** Bash hooks + Markdown skill files

---

## Task 1: Hook de fim de sessão — UserPromptSubmit

**Problema (#3):** `/codelord:done` nunca é chamado porque não existe gatilho de fim de sessão.

**Solução:** Criar hook `UserPromptSubmit` que detecta linguagem de despedida e lembra o usuário de rodar done antes de sair.

**Files:**
- Create: `hooks/user-prompt-submit.sh`
- Modify: `hooks/hooks.json`

**Step 1: Criar o script do hook**

Criar `hooks/user-prompt-submit.sh`:

```bash
#!/bin/bash
# codelord UserPromptSubmit hook
# Detects end-of-session language and reminds user to run /codelord:done

PROMPT="$CLAUDE_USER_PROMPT"

# Patterns indicativos de fim de sessão (case-insensitive)
if echo "$PROMPT" | grep -qiE \
  "(obrigad|valeu|até mais|tchau|bye|acabei|por hoje|fim de sessão|encerr|que bom|ficou ótimo|ficou bom|ficou certo|pronto|feito|tá ótimo|ta otimo|tudo certo|é isso|vamos parar|para por aqui|session.*end|that'?s all|all done|wrapping up|signing off|good night|boa noite|boa tarde então|até logo)"; then
  echo "codelord: Sessão encerrando? Rode /codelord:done para persistir o que foi feito."
fi
```

**Step 2: Registrar o hook em hooks.json**

Modificar `hooks/hooks.json` para adicionar o UserPromptSubmit:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PLUGIN_ROOT}/hooks/session-start.sh"
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "${CLAUDE_PLUGIN_ROOT}/hooks/user-prompt-submit.sh"
          }
        ]
      }
    ]
  }
}
```

**Step 3: Tornar o script executável**

```bash
chmod +x hooks/user-prompt-submit.sh
```

**Step 4: Verificar**

Ler `hooks/hooks.json` e `hooks/user-prompt-submit.sh` e confirmar que o conteúdo está correto.

**Step 5: Commit**

```bash
git add hooks/user-prompt-submit.sh hooks/hooks.json
git commit -m "feat: add UserPromptSubmit hook to remind /codelord:done on session end"
```

---

## Task 2: Setup → Scan connection

**Problema (#1):** Após o setup, o usuário fica sem saber o que fazer. Scan não é oferecido.

**Solução:** Adicionar passo final no `skills/setup/SKILL.md` oferecendo scan do projeto atual.

**Files:**
- Modify: `skills/setup/SKILL.md`

**Step 1: Ler o arquivo atual**

Ler `skills/setup/SKILL.md` completo para encontrar o último step.

**Step 2: Adicionar passo final**

No final do setup skill, após o passo de instalação do superpowers (Step 7), adicionar:

```markdown
---

## Step 8: Scan Current Project

After vault is configured, offer to map the current project immediately:

```
Would you like me to scan this project now?
This creates a project map in your vault so /codelord:vault has context to load next session.

(yes / no / later)
```

If yes: invoke `/codelord:scan` immediately.
If no or later: report and stop.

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
```

**Step 3: Verificar**

Ler `skills/setup/SKILL.md` e confirmar a adição.

**Step 4: Commit**

```bash
git add skills/setup/SKILL.md
git commit -m "feat: offer /codelord:scan immediately after setup completes"
```

---

## Task 3: Spec quick mode

**Problema (#2):** `/codelord:spec` faz 4 perguntas sequenciais. Para features pequenas é pesado demais.

**Solução:** Adicionar quick mode — se o usuário fornece a descrição da feature como argumento, Claude infere spec em um shot e pede confirmação.

**Files:**
- Modify: `skills/spec/SKILL.md`

**Step 1: Ler o arquivo atual**

Ler `skills/spec/SKILL.md` para entender Step 2 (Determine Mode) e Step 3a (Create Mode).

**Step 2: Modificar Step 2 para detectar quick mode**

Atualizar a seção de determinação de modo para incluir:

```markdown
## Step 2: Determine Mode

Check `$ARGUMENTS` first:

- **If $ARGUMENTS is non-empty** → **Quick mode** — user described the feature inline
- **If $ARGUMENTS is empty** → ask "What are you working on?" and use routing table below

| Situation | Mode |
|-----------|------|
| Feature or task with no existing spec | **Create** — write a new spec |
| Feature with an existing spec | **Review** — read and surface any drift |
| Spec exists but implementation may have drifted | **Drift check** — compare spec claims to code |
```

**Step 3: Adicionar Step 2b — Quick Mode**

Adicionar após Step 2, antes de Step 3a:

```markdown
## Step 2b: Quick Mode — Infer Spec from Description

When user provides description inline: `/codelord:spec add user authentication with JWT`

Infer from the description:
- **Feature name**: extract the noun phrase (e.g., "user-authentication-jwt")
- **Problem**: what gap this fills (infer from description)
- **Behaviours**: generate 3-5 concrete behaviour claims from the description
- **Mapping**: leave empty

Present for confirmation in ONE message:

```
--=={ codelord:spec — quick }==--

  Feature: user-authentication-jwt

  Inferred spec:

  Purpose: Enable users to authenticate via JWT tokens.

  Behaviour:
  - The system issues a signed JWT on successful login
  - The system validates JWT on every protected route
  - The system rejects expired or tampered tokens with 401
  - The system stores no session state server-side

  Write this spec? (yes / edit / no)
```

If yes: write spec file and proceed.
If edit: ask what to change, then re-present.
If no: stop.
```

**Step 4: Verificar**

Ler `skills/spec/SKILL.md` e confirmar as adições.

**Step 5: Commit**

```bash
git add skills/spec/SKILL.md
git commit -m "feat: add quick mode to spec skill — infer spec from inline description"
```

---

## Task 4: Done → Remember inline

**Problema (#5):** `done` identifica padrões mas não os promove. O usuário tem que rodar remember manualmente.

**Solução:** No Step 6 do done, perguntar e promover cada padrão inline — sem exigir comando separado.

**Files:**
- Modify: `skills/done/SKILL.md`

**Step 1: Ler o arquivo atual**

Ler `skills/done/SKILL.md` para entender Step 6 atual.

**Step 2: Reescrever Step 6**

Substituir o Step 6 atual por:

```markdown
## Step 6: Promote Patterns (Inline)

If patterns were discovered in Step 3:

Present each pattern one at a time:

```
  Pattern found: "<pattern claim>"
  Category: <inferred category>
  Promote to vault? (yes / no / modify)
```

For each confirmed pattern:
- Run the /codelord:remember flow inline (do not ask user to run it separately)
- Create the atomic note immediately
- Report: "  ✓ Captured: vault/notes/<filename>.md"

After all patterns processed:

```
  Patterns promoted: N/M
```

If user says no to all, or no patterns were found: skip silently.
```

**Step 3: Verificar**

Ler `skills/done/SKILL.md` e confirmar que Step 6 foi atualizado.

**Step 4: Commit**

```bash
git add skills/done/SKILL.md
git commit -m "feat: done promotes patterns inline instead of suggesting manual /codelord:remember"
```

---

## Task 5: Ralph --all e transparência de fila

**Problema (#4):** Usuário não sabe quantas tasks há. Tem que descobrir o N certo. Sem modo "processa tudo".

**Solução:** Adicionar flag `--all` ao ralph + mostrar estado da fila no início de toda invocação.

**Files:**
- Modify: `skills/ralph/SKILL.md`

**Step 1: Ler o arquivo atual**

Ler `skills/ralph/SKILL.md` para entender o parsing de argumentos (início da skill).

**Step 2: Adicionar --all ao parsing de argumentos**

Na seção de parsing de argumentos, adicionar:

```markdown
- `--all` — process ALL pending tasks (ignores N)
```

**Step 3: Adicionar exibição de estado da fila**

Após Step 1 (Read Queue State), mas antes do Step 2 (Filter Tasks), adicionar:

```markdown
## Step 1b: Show Queue State

Always display before processing:

```
Queue: X total (Y pending, Z done)
Phase distribution: extract: N | create: N | connect: N | update: N | review: N
```

If `--all`, set N = count of all pending tasks.
```

**Step 4: Verificar**

Ler `skills/ralph/SKILL.md` e confirmar as adições.

**Step 5: Commit**

```bash
git add skills/ralph/SKILL.md
git commit -m "feat: ralph adds --all flag and always shows queue state before processing"
```

---

## Task 6: Health skill unificado

**Problema (#6):** Sem `/codelord:health` — usuário tem que rodar graph + drift + weave separadamente.

**Solução:** Criar novo skill `health` que roda os três e produz relatório consolidado.

**Files:**
- Create: `skills/health/SKILL.md`

**Step 1: Criar o skill**

Criar `skills/health/SKILL.md`:

```markdown
---
name: health
description: Vault and project health check. Runs graph analysis, drift detection, and missing link scan. Produces a single consolidated report. Triggers on "/codelord:health", "vault health", "check health", "how is my vault".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:health

One command to see the full health of your knowledge system. Combines graph analysis, drift detection, and link integrity into a single report.

## EXECUTE NOW

Run immediately on invocation.

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If not configured: `Run /codelord:setup first.` Stop.

---

## Step 2: Run Graph Health

Invoke `/codelord:graph health` inline. Capture:
- Total notes
- Orphan count
- Dangling link count
- Notes with no outgoing links

---

## Step 3: Run Drift Detection

Invoke `/codelord:drift` (all modes) inline. Capture:
- Spec/vault divergences
- Vault/code divergences
- Stale notes count

---

## Step 4: Run Link Weave Check

Invoke `/codelord:weave` inline. Capture:
- Count of plain-text references that should be wiki links
- Top 3 candidates

---

## Step 5: Consolidated Report

```
--=={ codelord:health }==--

  Vault: VAULT_PATH
  Notes: N total

  Graph:
    Orphans:        N  [CLEAN / WARN: N orphaned notes]
    Dangling links: N  [CLEAN / WARN: N broken links]
    No outgoing:    N  [CLEAN / WARN: N unlinked notes]

  Drift:
    Spec/Vault:     [CLEAN / N divergences]
    Vault/Code:     [CLEAN / N divergences]
    Stale notes:    [CLEAN / N to review]

  Links:
    Missing wiki:   N candidates

  Overall: HEALTHY | NEEDS ATTENTION | CRITICAL

  ─────────────────────────────────────────────
  Priority actions:
  1. [most impactful action]
  2. [second action]
  3. [third action]

  Run with --fix to get guided remediation steps.
```

**Overall score logic:**
- HEALTHY: all categories clean or 1-2 minor warnings
- NEEDS ATTENTION: 3+ warnings or 1 significant drift
- CRITICAL: orphans > 10%, dangling links > 5, or significant spec/code divergences
```

**Step 2: Verificar**

Ler `skills/health/SKILL.md` e confirmar o conteúdo.

**Step 3: Commit**

```bash
git add skills/health/SKILL.md
git commit -m "feat: add /codelord:health skill — unified vault and project health report"
```

---

## Task 7: Spec Mapping auto-inference

**Problema (#7):** A seção Mapping da spec depende 100% do usuário manter à mão. Sem isso, o drift check é cego.

**Solução:** No modo drift check do spec skill, buscar automaticamente no código evidências de implementação de cada claim e sugerir mapeamentos.

**Files:**
- Modify: `skills/spec/SKILL.md`

**Step 1: Ler o arquivo atual**

Ler `skills/spec/SKILL.md` completo, focando em Step 3c (Drift Check Mode).

**Step 2: Adicionar auto-inference ao drift check**

No Step 3c, após comparar spec claims com Mapping section, adicionar:

```markdown
### Auto-Inference (when Mapping is empty or incomplete)

For each claim with no mapping entry, search the codebase for likely implementations:

```bash
# For each claim, extract key nouns/verbs and search
# Example: claim "the system issues a JWT on login" → search for "jwt", "token", "login", "auth"
grep -r "KEYWORDS" "$REPO_ROOT/src" --include="*.ts" --include="*.js" --include="*.py" -l 2>/dev/null | head -5
```

For each claim without a mapping:
1. Extract 2-3 key terms from the claim text
2. Search codebase for those terms
3. If matches found, present candidates:

```
  Claim: "the system issues a JWT on login"
  → Possible implementation found:
    - src/auth/jwt.service.ts (matched: jwt, token)
    - src/routes/login.ts (matched: login)

  Add to Mapping? (yes / no / choose)
```

4. If user confirms: write the mapping entry to the spec file
5. If no match found: flag as "unimplemented or not searchable"

### Updated Drift Output (with auto-inference)

```
--=={ codelord:spec — drift }==--

  Spec: SPEC_DIR/<feature-name>.md
  Claims checked: N

  Clean (mapped + verified): M
  Drift detected: K

    Claim: "<claim text>"
    Status: no mapping → [auto-inferred: src/auth/jwt.service.ts | not found in codebase]
    Action: [confirm mapping | implement claim | investigate]

  Auto-inferred mappings: N candidates found
  Run /codelord:spec to review and confirm mappings.
```
```

**Step 3: Verificar**

Ler `skills/spec/SKILL.md` e confirmar que o drift check foi atualizado.

**Step 4: Commit**

```bash
git add skills/spec/SKILL.md
git commit -m "feat: spec drift check auto-infers mapping candidates from codebase search"
```

---

## Ordem de execução

Tasks são independentes — podem rodar em qualquer ordem. Sequência recomendada por impacto:

1. Task 1 (hook de fim de sessão) — alto impacto, sem dependências
2. Task 7 (spec mapping auto-inference) — alto impacto, mais complexo
3. Task 4 (done → remember inline) — médio impacto, rápido
4. Task 3 (spec quick mode) — médio impacto, rápido
5. Task 2 (setup → scan) — médio impacto, rápido
6. Task 5 (ralph --all) — médio impacto, rápido
7. Task 6 (health skill) — médio impacto, novo arquivo

## Verificação final

Após todas as tasks:

```bash
# Verificar que todos os arquivos foram modificados/criados
ls skills/health/SKILL.md
ls hooks/user-prompt-submit.sh
grep "quick mode" skills/spec/SKILL.md
grep "Step 8" skills/setup/SKILL.md
grep "Promote Patterns (Inline)" skills/done/SKILL.md
grep "\-\-all" skills/ralph/SKILL.md
grep "auto-inference" skills/spec/SKILL.md
```
