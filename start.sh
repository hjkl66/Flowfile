#!/usr/bin/env bash
#
# Local development launcher for Flowfile.
#
#   ./start.sh            core + worker + web dev server (hot reload)
#   ./start.sh backend    core + worker only
#   ./start.sh stop       stop what this script started (and anything on the dev ports)
#   ./start.sh status     show what is listening
#   ./start.sh docker     rebuild the frontend image, then recreate the stack
#   ./start.sh sync       build the web bundle locally and copy it into the running
#                         frontend container (no registry access needed)
#   ./start.sh fixperm    give flowfile_data/ back to your host user so the editor
#                         can save flows and outputs (Ctrl+S)
#   ./start.sh docker-stop  docker compose down
#
# Logs land in .dev-logs/. Press Ctrl+C to stop everything started by this run.
#
# Docker mode (./start.sh docker) maps the host's FLOWFILE_WEB_PORT -> the ui.
# docker-compose.yml publishes the frontend on 8081 in this repo; export
# FLOWFILE_WEB_PORT=8081 before `status`/`sync` so they probe the right port.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$ROOT/.dev-logs"
CORE_PORT="${FLOWFILE_CORE_PORT:-63578}"
WORKER_PORT="${FLOWFILE_WORKER_PORT:-63579}"
WEB_PORT="${FLOWFILE_WEB_PORT:-8080}"

CORE_URL="http://127.0.0.1:${CORE_PORT}/docs"
WORKER_URL="http://127.0.0.1:${WORKER_PORT}/docs"
WEB_URL="http://127.0.0.1:${WEB_PORT}/"

mkdir -p "$LOG_DIR"
STARTED=()

blue() { printf '\033[1;34m%s\033[0m\n' "$*"; }
green() { printf '\033[1;32m%s\033[0m\n' "$*"; }
yellow() { printf '\033[1;33m%s\033[0m\n' "$*"; }
red() { printf '\033[1;31m%s\033[0m\n' "$*"; }

have() { command -v "$1" >/dev/null 2>&1; }

is_up() { curl -fsS -o /dev/null --max-time 2 "$1" >/dev/null 2>&1; }

port_busy() {
  if have ss; then
    ss -ltn 2>/dev/null | awk '{print $4}' | grep -qE "[:.]$1$"
  elif have lsof; then
    lsof -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
  else
    return 1
  fi
}

wait_for() { # name url port seconds
  local name="$1" url="$2" port="$3" limit="${4:-60}" i=0
  while ((i < limit)); do
    if is_up "$url"; then green "  $name ready (port $port)"; return 0; fi
    sleep 1
    i=$((i + 1))
  done
  red "  $name did not come up within ${limit}s — see $LOG_DIR"
  return 1
}

stop_pidfile() { # name
  local pidfile="$LOG_DIR/$1.pid" pid
  [[ -f "$pidfile" ]] || return 0
  pid="$(cat "$pidfile" 2>/dev/null || true)"
  if [[ -n "${pid:-}" ]] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 25); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$pidfile"
}

stop_ports() {
  local port pid
  for port in "$CORE_PORT" "$WORKER_PORT" "$WEB_PORT"; do
    if have lsof; then
      pid="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null | head -1 || true)"
    else
      pid="$(ss -ltnp 2>/dev/null | grep -oP "[:.]$port\\s.*pid=\\K[0-9]+" | head -1 || true)"
    fi
    [[ -n "${pid:-}" ]] && kill "$pid" 2>/dev/null || true
  done
}

cleanup() {
  echo
  yellow "Stopping Flowfile dev services..."
  for svc in web worker core; do stop_pidfile "$svc"; done
  green "Stopped."
}

cmd_stop() {
  yellow "Stopping Flowfile dev services..."
  for svc in web worker core; do stop_pidfile "$svc"; done
  stop_ports
  green "Stopped (ports $CORE_PORT, $WORKER_PORT, $WEB_PORT)."
}

cmd_docker() { # arg: frontend (default) | all
  local target="${1:-frontend}"
  have docker || { red "docker not found"; exit 1; }
  if [[ "$target" == "all" ]]; then
    blue "Rebuilding every image from this working tree..."
    ( cd "$ROOT" && docker compose build ) || { red "image build failed"; exit 1; }
  else
    blue "Rebuilding the frontend image (the one the i18n changes live in)..."
    ( cd "$ROOT" && docker compose build flowfile-frontend ) || { red "image build failed"; exit 1; }
  fi
  if ! ( cd "$ROOT" && docker compose up -d --force-recreate ); then
    red "Could not (re)create the stack — existing containers were left as they were."
    exit 1
  fi
  wait_for core "$CORE_URL" "$CORE_PORT" 180 || true
  wait_for web "$WEB_URL" "$WEB_PORT" 120 || true
  echo
  green "Docker stack is up:"
  echo "  UI      http://localhost:$WEB_PORT"
  echo "  API     http://localhost:$CORE_PORT/docs"
  echo
  yellow "The admin password comes from .env and only applies on the FIRST boot;"
  yellow "an existing database keeps the password it already has."
  yellow "This repo's docker-compose.yml publishes the UI on 8081 — run"
  yellow "  FLOWFILE_WEB_PORT=8081 ./start.sh status   to probe it."

  # core writes everything as root (the container runs as root), so every flow,
  # output and catalog file it creates is root-owned and the host editor can no
  # longer save over it. Hand the tree back; root inside the container keeps
  # full access, so this only adds permission for the host user.
  cmd_fixperm || true
}

# Chown the mounted user-data tree to the invoking host user.
# The container runs as root, so it can chown its own bind mount — no sudo needed.
cmd_fixperm() {
  have docker || { red "docker not found"; exit 1; }
  local cid uid gid
  cid="$( cd "$ROOT" && docker compose ps -q flowfile-core )"
  [[ -n "$cid" ]] || { red "flowfile-core is not running — start it first"; exit 1; }
  uid="$(id -u)"
  gid="$(id -g)"
  blue "Handing /app/user_data back to ${USER:-uid$uid} ($uid:$gid)..."
  docker exec -u 0 "$cid" chown -R "$uid:$gid" /app/user_data
  green "Done — flowfile_data/ is writable again (Ctrl+S works in the editor)."
}

# Build the web bundle on the host and copy it into the running nginx container.
# Useful when Docker Hub is unreachable (the image build needs node:20-slim).
cmd_sync() {
  have docker || { red "docker not found"; exit 1; }
  local cid
  cid="$( cd "$ROOT" && docker compose ps -q flowfile-frontend )"
  [[ -n "$cid" ]] || { red "flowfile-frontend is not running — start it first (./start.sh docker)"; exit 1; }

  blue "Building the web bundle (lint + type check + vite build)..."
  ( cd "$ROOT/flowfile_frontend" && npm run build:web ) || { red "build failed"; exit 1; }

  local out="$ROOT/flowfile_frontend/build/renderer"
  [[ -d "$out" ]] || { red "expected $out — check vite's build.outDir"; exit 1; }

  blue "Copying the bundle into container ${cid:0:12}..."
  docker exec "$cid" rm -rf /usr/share/nginx/html
  docker cp "$out" "$cid:/usr/share/nginx/html"
  docker exec "$cid" nginx -s reload || true
  green "Done — reload http://localhost:$WEB_PORT (hard refresh: Ctrl+Shift+R)."
  yellow "docker-compose.yml publishes the UI on 8081; if that is where yours runs,"
  yellow "export FLOWFILE_WEB_PORT=8081 or ignore this URL."
}

cmd_docker_stop() {
  have docker || { red "docker not found"; exit 1; }
  ( cd "$ROOT" && docker compose down )
}

cmd_status() {
  blue "Service status"
  is_up "$CORE_URL" && green "  core   : http://127.0.0.1:$CORE_PORT  (up)" || red "  core   : http://127.0.0.1:$CORE_PORT  (down)"
  is_up "$WORKER_URL" && green "  worker : http://127.0.0.1:$WORKER_PORT  (up)" || red "  worker : http://127.0.0.1:$WORKER_PORT  (down, or not published outside Docker)"
  is_up "$WEB_URL" && green "  web    : http://127.0.0.1:$WEB_PORT  (up)" || red "  web    : http://127.0.0.1:$WEB_PORT  (down)"
}

start_core() {
  if is_up "$CORE_URL"; then
    yellow "  core already running on $CORE_PORT — reusing it"
    return 0
  fi
  if port_busy "$CORE_PORT"; then
    red "  port $CORE_PORT is taken by another process; free it or set FLOWFILE_CORE_PORT"
    return 1
  fi
  blue "  starting core (:$CORE_PORT) -> $LOG_DIR/core.log"
  ( cd "$ROOT" && nohup "${CORE_CMD[@]}" >"$LOG_DIR/core.log" 2>&1 & echo $! >"$LOG_DIR/core.pid" )
  STARTED+=(core)
  wait_for core "$CORE_URL" "$CORE_PORT" 90 || return 1
}

start_worker() {
  if is_up "$WORKER_URL"; then
    yellow "  worker already running on $WORKER_PORT — reusing it"
    return 0
  fi
  if port_busy "$WORKER_PORT"; then
    red "  port $WORKER_PORT is taken by another process; free it or set FLOWFILE_WORKER_PORT"
    return 1
  fi
  blue "  starting worker (:$WORKER_PORT) -> $LOG_DIR/worker.log"
  ( cd "$ROOT" && nohup "${WORKER_CMD[@]}" >"$LOG_DIR/worker.log" 2>&1 & echo $! >"$LOG_DIR/worker.pid" )
  STARTED+=(worker)
  wait_for worker "$WORKER_URL" "$WORKER_PORT" 60 || return 1
}

start_web() {
  if is_up "$WEB_URL"; then
    yellow "  web dev server already running on $WEB_PORT — reusing it"
    return 0
  fi
  if port_busy "$WEB_PORT"; then
    red "  port $WEB_PORT is taken by another process; free it or set FLOWFILE_WEB_PORT"
    return 1
  fi
  if [[ ! -d "$ROOT/flowfile_frontend/node_modules" ]]; then
    red "  flowfile_frontend/node_modules is missing — run: cd flowfile_frontend && npm install"
    return 1
  fi
  blue "  starting web dev server (:$WEB_PORT) -> $LOG_DIR/web.log"
  ( cd "$ROOT/flowfile_frontend" && FLOWFILE_CORE_PORT="$CORE_PORT" nohup npm run dev:web >"$LOG_DIR/web.log" 2>&1 & echo $! >"$LOG_DIR/web.pid" )
  STARTED+=(web)
  wait_for web "$WEB_URL" "$WEB_PORT" 60 || return 1
}

# How to launch the Python services: an explicit interpreter, a local venv, or a
# project manager (poetry / uv). Pick the first one that is present.
detect_python_runner() {
  if [[ -n "${FLOWFILE_PYTHON:-}" ]]; then
    if [[ ! -x "$FLOWFILE_PYTHON" ]]; then
      red "FLOWFILE_PYTHON=$FLOWFILE_PYTHON is not executable"
      exit 1
    fi
    CORE_CMD=("$FLOWFILE_PYTHON" -c "from flowfile_core.main import run; run()")
    WORKER_CMD=("$FLOWFILE_PYTHON" -c "from flowfile_worker.cli import run; run()")
  elif [[ -x "$ROOT/.venv/bin/flowfile_core" ]]; then
    CORE_CMD=("$ROOT/.venv/bin/flowfile_core")
    WORKER_CMD=("$ROOT/.venv/bin/flowfile_worker")
  elif have poetry; then
    CORE_CMD=(poetry run flowfile_core)
    WORKER_CMD=(poetry run flowfile_worker)
  elif have uv; then
    CORE_CMD=(uv run flowfile_core)
    WORKER_CMD=(uv run flowfile_worker)
  else
    red "No Python environment found."
    echo "Install one of the following, then re-run this script:"
    echo "  - poetry:   https://python-poetry.org/docs/#installation  &&  poetry install"
    echo "  - venv:     python3 -m venv .venv && .venv/bin/pip install -e ."
    echo "  - explicit: FLOWFILE_PYTHON=/path/to/python ./start.sh  (flowfile must be installed)"
    exit 1
  fi
}

preflight() {
  detect_python_runner
  # Escape hatch: run your own command (extra flags, a different entry point, ...).
  [[ -n "${FLOWFILE_CORE_CMD:-}" ]] && CORE_CMD=(bash -c "$FLOWFILE_CORE_CMD")
  [[ -n "${FLOWFILE_WORKER_CMD:-}" ]] && WORKER_CMD=(bash -c "$FLOWFILE_WORKER_CMD")
  if ! have npm; then
    red "npm not found — install Node.js 20+ first"
    exit 1
  fi
}

cmd_start() { # mode: all | backend
  local mode="${1:-all}"
  preflight "$mode"
  blue "Flowfile dev startup  ($ROOT)"
  if ! start_core; then
    red "Core failed to start — last lines of $LOG_DIR/core.log:"
    tail -n 20 "$LOG_DIR/core.log" 2>/dev/null || true
    exit 1
  fi
  if ! start_worker; then
    red "Worker failed to start — last lines of $LOG_DIR/worker.log:"
    tail -n 20 "$LOG_DIR/worker.log" 2>/dev/null || true
    cleanup
    exit 1
  fi
  if [[ "$mode" == "all" ]] && ! start_web; then
    red "Web dev server failed to start — last lines of $LOG_DIR/web.log:"
    tail -n 20 "$LOG_DIR/web.log" 2>/dev/null || true
    cleanup
    exit 1
  fi
  echo
  green "Ready:"
  echo "  UI      http://localhost:$WEB_PORT"
  echo "  API     http://localhost:$CORE_PORT/docs"
  echo "  Worker  http://localhost:$WORKER_PORT/docs"
  echo "  Logs    $LOG_DIR"
  echo
  yellow "Press Ctrl+C to stop."
  trap cleanup INT TERM
  # Stay in the foreground so Ctrl+C tears the stack down; if nothing was started
  # by us (everything reused), there is nothing to babysit.
  if ((${#STARTED[@]})); then
    while true; do sleep 3600; done
  fi
}

case "${1:-start}" in
  start|"") cmd_start all ;;
  backend) cmd_start backend ;;
  stop) cmd_stop ;;
  status) cmd_status ;;
  docker) cmd_docker "${2:-frontend}" ;;
  sync) cmd_sync ;;
  fixperm) cmd_fixperm ;;
  docker-stop) cmd_docker_stop ;;
  *)
    echo "usage: $0 [start|backend|stop|status|docker [frontend|all]|sync|fixperm|docker-stop]"
    exit 1
    ;;
esac
