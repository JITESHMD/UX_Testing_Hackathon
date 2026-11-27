#!/usr/bin/env bash
# Stop only the processes that ./start.sh started (never "whatever is on the port").
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/.run"

# A process and everything it started (the backend starts MCP servers and browsers).
tree_of() {
  local child
  echo "$1"
  for child in $(pgrep -P "$1" || true); do tree_of "$child"; done
}
alive() {
  local pid
  for pid in "$@"; do
    # a zombie has already exited
    if [ -r "/proc/$pid/status" ] && ! grep -q '^State:[[:space:]]*Z' "/proc/$pid/status" 2>/dev/null; then return 0; fi
  done
  return 1
}

for name in frontend backend; do
  file="$RUN_DIR/$name.pid"
  if [ ! -f "$file" ]; then echo "$name: not running"; continue; fi
  pid="$(cat "$file")"
  # Guard against a stale PID file: the number may now belong to an unrelated program.
  if [ "$(readlink "/proc/$pid/cwd" 2>/dev/null || true)" != "$ROOT/$name" ]; then
    echo "$name: not running (removed old PID file)"; rm -f "$file"; continue
  fi
  mapfile -t pids < <(tree_of "$pid")
  kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 1 20); do alive "${pids[@]}" || break; sleep 1; done
  if alive "${pids[@]}"; then
    echo "$name: did not stop in time, forcing"
    kill -KILL "${pids[@]}" 2>/dev/null || true
  fi
  rm -f "$file"
  echo "$name: stopped"
done
