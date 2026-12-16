#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SCRIPT_PATH="$SCRIPT_DIR/Export-Docs-Pdfs.py"

if [ ! -f "$SCRIPT_PATH" ]; then
  echo "Error: Cannot find Export-Docs-Pdfs.py at: $SCRIPT_PATH" >&2
  exit 1
fi

EXTRA_ARGS=()
if [[ $# -ge 1 && "${1:-}" != --* ]]; then
  PROJECT_ROOT="$1"
  shift
fi
while [[ $# -gt 0 ]]; do
  EXTRA_ARGS+=("$1")
  shift
done

for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    cpath="$(command -v "$candidate")"
    if "$cpath" -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >/dev/null 2>&1; then
      "$cpath" "$SCRIPT_PATH" --project-root "$PROJECT_ROOT" "${EXTRA_ARGS[@]}"
      exit $?
    fi
  fi
done

echo "Error: Python 3 is required to run Export-Docs-Pdfs.py" >&2
exit 1
