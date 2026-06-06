#!/bin/bash
# Meeting Minutes SaaS - Development Server Launcher
# Runs Next.js and FastAPI concurrently

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_DIR="$PROJECT_ROOT/api"
WEB_DIR="$PROJECT_ROOT/web"

API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3001}"

cleanup() {
  echo ""
  echo "Shutting down servers..."
  [[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null
  [[ -n "$WEB_PID" ]] && kill "$WEB_PID" 2>/dev/null
  wait "$API_PID" "$WEB_PID" 2>/dev/null
  echo "Done."
}
trap cleanup EXIT INT TERM

echo "=== Meeting Minutes SaaS - Dev Servers ==="
echo ""

# ── FastAPI ───────────────────────────────────────
# Kill existing process on API_PORT if any
EXISTING_PID=$(lsof -ti :"$API_PORT" 2>/dev/null)
if [[ -n "$EXISTING_PID" ]]; then
  echo "[API] Port $API_PORT is in use (PID $EXISTING_PID). Stopping it..."
  kill "$EXISTING_PID" 2>/dev/null
  sleep 1
fi

echo "[API] Starting FastAPI on http://localhost:$API_PORT ..."
"$API_DIR/venv/bin/uvicorn" main:app \
  --host 0.0.0.0 \
  --port "$API_PORT" \
  --reload \
  --app-dir "$API_DIR" &
API_PID=$!

# ── Next.js ───────────────────────────────────────
EXISTING_PID=$(lsof -ti :"$WEB_PORT" 2>/dev/null)
if [[ -n "$EXISTING_PID" ]]; then
  echo "[WEB] Port $WEB_PORT is in use (PID $EXISTING_PID). Stopping it..."
  kill "$EXISTING_PID" 2>/dev/null
  sleep 1
fi

echo "[WEB] Starting Next.js on http://localhost:$WEB_PORT ..."
cd "$WEB_DIR"
npx next dev --port "$WEB_PORT" &
WEB_PID=$!

echo ""
echo "  Frontend:  http://localhost:$WEB_PORT"
echo "  API:       http://localhost:$API_PORT"
echo "  Health:    http://localhost:$API_PORT/health"
echo ""
echo "Press Ctrl+C to stop both servers."
echo ""

wait
