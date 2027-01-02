#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SCRIPT_PATH="$SCRIPT_DIR/Generate-Layout-Anatomy.py"

if [ ! -f "$SCRIPT_PATH" ]; then
  echo "Error: Cannot find Generate-Layout-Anatomy.py at: $SCRIPT_PATH" >&2
  exit 1
fi

for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    cpath="$(command -v "$candidate")"
    if "$cpath" -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" >/dev/null 2>&1; then
      "$cpath" "$SCRIPT_PATH" --project-root "$PROJECT_ROOT" "$@"
      exit $?
    fi
  fi
done

echo "Error: Python 3 is required to run Generate-Layout-Anatomy.py" >&2
exit 1
