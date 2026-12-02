#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Load .env if present (stores TUNNEL_AUTH_SECRET, ASTRO_GT_DB_PATH, etc.)
if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi

PORT="${NEX_ASTRO_PORT:-23712}"
EDGE_URL="${NEX_ASTRO_EDGE_URL:-wss://nex-astro-edge.mlepagelaw.workers.dev/tunnel-ws}"
LOCAL_URL="http://127.0.0.1:${PORT}"

if [[ "${1:-}" == "--deploy" ]]; then
  echo "[*] Typechecking & deploying edge_worker via Bun..."
  (cd edge_worker && bun install && bun run typecheck && bunx wrangler deploy)
fi

if [[ -z "${TUNNEL_AUTH_SECRET:-}" ]]; then
  echo "[!] WARNING: TUNNEL_AUTH_SECRET is not set in environment or .env."
  echo "    Export it or add TUNNEL_AUTH_SECRET=<your_secret> to .env before connecting."
fi

# Clear any stale listener on port 23712
if command -v lsof >/dev/null 2>&1; then
  STALE_PIDS="$(lsof -ti :"${PORT}" || true)"
  if [[ -n "$STALE_PIDS" ]]; then
    echo "[*] Clearing stale process(es) on port ${PORT}: ${STALE_PIDS}"
    kill -9 $STALE_PIDS 2>/dev/null || true
    sleep 0.5
  fi
fi

API_PID=""
TUNNEL_PID=""

cleanup() {
  echo ""
  echo "[*] Shutting down NEX Astro GT origin & tunnel..."
  [[ -n "$TUNNEL_PID" ]] && kill "$TUNNEL_PID" 2>/dev/null || true
  [[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null || true
  wait 2>/dev/null || true
  echo "[+] Shutdown complete."
}
trap cleanup EXIT INT TERM

echo "[*] Running 8/8 verification suite..."
python3 tests/test_nex_astro_gt.py

echo "[*] Starting FastAPI /v1/* origin on ${LOCAL_URL}..."
NEX_ASTRO_PORT="$PORT" python3 api_server.py &
API_PID=$!

# Wait for FastAPI health check
for _ in $(seq 1 30); do
  if curl -fsS "${LOCAL_URL}/v1/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

if ! curl -fsS "${LOCAL_URL}/v1/health" >/dev/null 2>&1; then
  echo "[FATAL] FastAPI origin failed to bind on ${LOCAL_URL}."
  exit 1
fi
echo "[+] Origin live: $(curl -fsS "${LOCAL_URL}/v1/health")"

echo "[*] Connecting Reverse WS Tunnel to ${EDGE_URL}..."
python3 tunnel_client.py \
  --edge-url "$EDGE_URL" \
  --local-url "$LOCAL_URL" \
  --secret "${TUNNEL_AUTH_SECRET:-}" &
TUNNEL_PID=$!

echo "[✓] NEX Astro GT LIVE — Press Ctrl+C to stop both origin & tunnel."
wait "$API_PID" "$TUNNEL_PID"