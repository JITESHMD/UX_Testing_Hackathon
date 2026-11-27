#!/usr/bin/env bash
# One-time (re-runnable) setup of ux_venv: ONE environment with Python AND Node.js for backend and frontend.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/ux_venv"
NODE_VERSION="22.23.4"

step() { printf '\n==> %s\n' "$1"; }

command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }

step "Creating ux_venv"
[ -x "$VENV/bin/python" ] || python3 -m venv --prompt ux_venv "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"

step "Installing Python packages"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r "$ROOT/backend/requirements.txt"

step "Installing Node.js $NODE_VERSION inside ux_venv"
if [ "$("$VENV/bin/node" --version 2>/dev/null || true)" != "v$NODE_VERSION" ]; then
  nodeenv --python-virtualenv --prebuilt --node="$NODE_VERSION" --force
fi
hash -r
echo "node $(node --version), npm $(npm --version)"

step "Installing Playwright MCP and its browser"
(cd "$ROOT/backend/mcp_runtime" && npm install --no-fund && node node_modules/@playwright/mcp/cli.js install-browser chrome-for-testing)

step "Installing frontend packages"
(cd "$ROOT/frontend" && npm install --no-fund)

if [ ! -f "$ROOT/backend/config/.env" ]; then
  cp "$ROOT/backend/config/.env.example" "$ROOT/backend/config/.env"
  chmod 600 "$ROOT/backend/config/.env"
  echo "Created backend/config/.env from the example."
fi
printf '\nSetup complete. Run ./start.sh\n'
