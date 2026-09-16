#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PYTHON="${PYTHON:-python3}"
"$PYTHON" -m pip install -e '.[build]'
"$PYTHON" scripts/build_executable.py
echo
echo "Build concluído em dist/Pinca_Pecas/Pinca_Pecas"
