#!/usr/bin/env bash
# Create the application's administrator account, or reset its password.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -x "$ROOT/ux_venv/bin/python" ] || { echo "Run ./setup.sh first"; exit 1; }
cd "$ROOT/backend" && exec "$ROOT/ux_venv/bin/python" scripts/create_admin.py
