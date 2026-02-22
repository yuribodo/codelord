#!/bin/bash
# codelord session start hook
# Reminds Claude to load vault context for the current project

CONFIG_FILE="$(dirname "$0")/../.codelord-config"

# Check if vault has been configured
if [ -f "$CONFIG_FILE" ] && grep -q "^vault_path=" "$CONFIG_FILE"; then
    VAULT_PATH=$(grep "^vault_path=" "$CONFIG_FILE" | cut -d'=' -f2)
    if [ -n "$VAULT_PATH" ]; then
        echo "codelord: run /codelord:vault to load project context"
    else
        echo "codelord: vault not configured. Run /codelord:setup to get started."
    fi
else
    echo "codelord: vault not configured. Run /codelord:setup to get started."
fi
