#!/bin/sh
# Start from Finder, even when the folder path contains spaces.
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
  exec .venv/bin/python scripts/launch.py "$@"
fi
if command -v uv >/dev/null 2>&1; then
  exec uv run --no-project --python 3.12 scripts/launch.py "$@"
fi
if command -v python3 >/dev/null 2>&1; then
  exec python3 scripts/launch.py "$@"
fi
echo "Install Python 3.12 or uv, then open Start.command again."
exit 1
