#!/usr/bin/env bash
# Start the backend and the frontend in the background, both from ux_venv. Stop them with ./stop.sh
#   ./start.sh       built frontend: small download, best over a forwarded port
#   ./start.sh dev   development server with live reload (a much larger download)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/ux_venv"
RUN_DIR="$ROOT/.run"
FRONTEND_PORT=5173
MODE="${1:-built}"

fail() { echo "ERROR: $1" >&2; exit 1; }

[ -x "$VENV/bin/python" ] && [ -x "$VENV/bin/node" ] || fail "ux_venv is missing or incomplete. Run ./setup.sh"
[ -d "$ROOT/frontend/node_modules" ] && [ -d "$ROOT/backend/mcp_runtime/node_modules" ] || fail "Node packages are missing. Run ./setup.sh"
[ -f "$ROOT/backend/config/.env" ] || fail "backend/config/.env is missing. Run ./setup.sh"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
mkdir -p "$RUN_DIR"

for name in backend frontend; do
  pid="$(cat "$RUN_DIR/$name.pid" 2>/dev/null || true)"
  if [ -n "$pid" ] && [ "$(readlink "/proc/$pid/cwd" 2>/dev/null || true)" = "$ROOT/$name" ]; then
    fail "The $name is already running (PID $pid). Run ./stop.sh first."
  fi
done

BACKEND_PORT="$(cd "$ROOT/backend" && python -c 'from config.settings import get_settings; print(get_settings().port)')"
port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null || (exec 3<>"/dev/tcp/::1/$1") 2>/dev/null; }
for port in "$BACKEND_PORT" "$FRONTEND_PORT"; do
  if port_busy "$port"; then fail "Port $port is already in use by another program."; fi
done

# launch NAME COMMAND... : runs in its own session so it survives closing the terminal
launch() {
  local name="$1"; shift
  ( cd "$ROOT/$name" && exec setsid "$@" >"$RUN_DIR/$name.console.log" 2>&1 </dev/null ) &
  echo $! >"$RUN_DIR/$name.pid"
}

wait_for() {
  local name="$1" url="$2" pid
  pid="$(cat "$RUN_DIR/$name.pid")"
  for _ in $(seq 1 60); do
    kill -0 "$pid" 2>/dev/null || break
    if curl --silent --fail --output /dev/null --max-time 2 "$url"; then return 0; fi
    sleep 1
  done
  echo "ERROR: the $name did not start. Last lines of .run/$name.console.log:" >&2
  tail -n 25 "$RUN_DIR/$name.console.log" >&2
  "$ROOT/stop.sh" >/dev/null || true
  exit 1
}

case "$MODE" in
  built)
    echo "Building frontend..."
    (cd "$ROOT/frontend" && "$VENV/bin/node" node_modules/vite/bin/vite.js build >"$RUN_DIR/frontend.build.log" 2>&1) \
      || { tail -n 30 "$RUN_DIR/frontend.build.log" >&2; fail "The frontend build failed (see .run/frontend.build.log)."; }
    FRONTEND_ARGS=(preview --port "$FRONTEND_PORT" --strictPort) ;;
  dev) FRONTEND_ARGS=() ;;
  *) fail "Unknown option '$MODE'. Use ./start.sh or ./start.sh dev" ;;
esac

echo "Starting backend..."
launch backend "$VENV/bin/python" -m app
wait_for backend "http://localhost:$BACKEND_PORT/api/health"

echo "Starting frontend..."
launch frontend "$VENV/bin/node" node_modules/vite/bin/vite.js ${FRONTEND_ARGS[@]+"${FRONTEND_ARGS[@]}"}
wait_for frontend "http://localhost:$FRONTEND_PORT/"

if curl --silent --max-time 5 "http://localhost:$BACKEND_PORT/api/health" | grep -q '"setup_required":true'; then
  echo
  echo "No account exists yet. Create one now with:  ./create-admin.sh"
fi

cat <<MSG

Running.
  Frontend  http://localhost:$FRONTEND_PORT
  Backend   http://localhost:$BACKEND_PORT   (API docs: /docs)
  Logs      backend/logs/app.log, backend/logs/error.log, .run/*.console.log
Remote machine: forward ports $FRONTEND_PORT and $BACKEND_PORT in the VS Code Ports panel.
Stop with ./stop.sh
MSG
