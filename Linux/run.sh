#!/usr/bin/env bash
set -uo pipefail

# Set terminal title
printf '\033]0;Embedded Notebook - Console Logger\007'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/requirements.txt" ]]; then
    PROJECT_ROOT="$SCRIPT_DIR"
else
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
fi

cd "$PROJECT_ROOT" || exit 1

VENV_PYTHON="$PROJECT_ROOT/.venv/bin/python"
if [[ -x "$VENV_PYTHON" ]]; then
    PYTHON_BIN="$VENV_PYTHON"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
else
    printf 'ERROR: Python 3 not found. Run Linux/install.sh first.\n' >&2
    read -rp "Press Enter to close..."
    exit 1
fi

if [[ -f "$PROJECT_ROOT/embedded_notebook2.py" ]]; then
    TARGET_SCRIPT="$PROJECT_ROOT/embedded_notebook2.py"
else
    TARGET_SCRIPT="$PROJECT_ROOT/scripts/main.py"
fi

"$PYTHON_BIN" "$TARGET_SCRIPT" "$@"
EXIT_CODE=$?

if [[ $EXIT_CODE -ne 0 ]]; then
    printf '\n============================================================\n'
    printf 'Process exited with code %d.\n' "$EXIT_CODE"
    printf '============================================================\n'
    read -rp "Press Enter to close..."
fi

exit $EXIT_CODE
