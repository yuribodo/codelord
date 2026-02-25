#!/bin/bash
# codelord UserPromptSubmit hook
# Detects end-of-session language and instructs Claude to run /codelord:done

PROMPT="$CLAUDE_USER_PROMPT"

# Session-end signals — temporal/farewell phrases only, not task-completion words
if echo "$PROMPT" | grep -qiE \
  "(obrigad|valeu|até mais|tchau|bye|acabei por hoje|fim de sessão|vamos parar|para por aqui|session.*end|that'?s all|wrapping up|signing off|good night|boa noite|até logo|até amanhã|até semana que vem)"; then
  cat << 'EOF'
<IMPORTANT>
The user appears to be ending the session. You MUST invoke /codelord:done now to persist the session log before responding. Do not wait for explicit instruction.
</IMPORTANT>
EOF
fi
