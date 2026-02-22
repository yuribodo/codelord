#!/bin/bash
# codelord session start hook
# Reminds Claude to load vault context for the current project

VAULT_PATH_FILE="$(dirname "$0")/../CLAUDE.md"

# Check if vault has been configured (look for vault path line in CLAUDE.md)
if grep -q "Vault path:.*[^(set during setup)]" "$VAULT_PATH_FILE" 2>/dev/null; then
    echo "codelord: run /codelord:vault to load project context"
else
    echo "codelord: vault not configured. Run /codelord:setup to get started."
fi
