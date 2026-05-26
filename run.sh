#!/bin/sh
DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/.venv"

if [ ! -d "$VENV" ]; then
    echo "setting up venv..."
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install -q psutil
fi

exec "$VENV/bin/python3" "$DIR/bench.py" "$@"
