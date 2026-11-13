#!/bin/bash
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
if [ -n "${PYTHON:-}" ]; then
  :
elif [ -x "$ROOT/.venv/bin/python" ]; then
  PYTHON="$ROOT/.venv/bin/python"
elif [ -x "$ROOT/../.venv/bin/python" ]; then
  PYTHON="$ROOT/../.venv/bin/python"
else
  PYTHON=python3
fi

if ! "$PYTHON" -c "import flask" >/dev/null 2>&1; then
  echo "Flask is not installed for $PYTHON."
  echo
  echo "Create the lightweight local environment first:"
  echo "  $PYTHON -m venv \"$ROOT/.venv\""
  echo "  \"$ROOT/.venv/bin/pip\" install -r \"$ROOT/requirements.txt\""
  echo
  echo "Then run:"
  echo "  \"$ROOT/.venv/bin/python\" \"$ROOT/6_ui/backend/app.py\""
  exit 1
fi

exec "$PYTHON" "$ROOT/6_ui/backend/app.py"
