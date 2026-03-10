#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/venv"
MIN_PYTHON_VERSION="3.9"

echo "=== GraphRAG Setup ==="

# --- Find Python ---
PYTHON=""
for candidate in python3 python; do
  if command -v "$candidate" &>/dev/null; then
    version=$("$candidate" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "0.0")
    major=$(echo "$version" | cut -d. -f1)
    minor=$(echo "$version" | cut -d. -f2)
    if [ "$major" -ge 3 ] && [ "$minor" -ge 9 ]; then
      PYTHON="$candidate"
      echo "Found $candidate ($version)"
      break
    fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "ERROR: Python >= $MIN_PYTHON_VERSION not found."
  echo "Install Python 3.9+ and ensure it's on your PATH."
  exit 1
fi

# --- Create venv ---
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment at $VENV_DIR..."
  "$PYTHON" -m venv "$VENV_DIR"
else
  echo "Virtual environment already exists at $VENV_DIR"
fi

# --- Platform-aware activation ---
if [ -f "$VENV_DIR/Scripts/activate" ]; then
  # Windows (Git Bash / MSYS)
  source "$VENV_DIR/Scripts/activate"
  PIP="$VENV_DIR/Scripts/pip"
else
  source "$VENV_DIR/bin/activate"
  PIP="$VENV_DIR/bin/pip"
fi

# --- Install dependencies ---
echo "Installing dependencies..."
python -m pip install --upgrade pip -q 2>/dev/null || true
python -m pip install -r "$SCRIPT_DIR/requirements.txt" -q

# --- Install test dependencies ---
echo "Installing test dependencies..."
python -m pip install pytest -q

# --- Pre-download sentence-transformers model ---
echo "Pre-downloading embedding model (all-MiniLM-L6-v2)..."
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

echo ""
echo "=== Setup complete ==="
echo "Activate with: source $VENV_DIR/Scripts/activate (Windows) or source $VENV_DIR/bin/activate (Unix)"
