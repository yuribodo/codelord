#!/bin/bash
# codelord session start hook
# Tells Claude to invoke the using-codelord skill

CONFIG_FILE="$(dirname "$0")/../.codelord-config"

if [ -f "$CONFIG_FILE" ] && grep -q "^vault_path=" "$CONFIG_FILE"; then
    cat << 'EOF'
<EXTREMELY_IMPORTANT>
Invoke the /codelord:using-codelord skill RIGHT NOW before responding to the user.
Do not wait. Do not ask. Do not respond first. Invoke it immediately.
</EXTREMELY_IMPORTANT>
EOF
else
    echo "codelord: vault not configured. Run /codelord:setup to get started."
fi
