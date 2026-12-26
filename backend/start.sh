#!/bin/sh
set -eu

export DENO_V8_FLAGS="${DENO_V8_FLAGS:---max-old-space-size=128}"
BGUTIL_PORT="${BGUTIL_PORT:-4416}"
if [ "${ENABLE_BGUTIL:-0}" = "1" ] && [ -f /opt/bgutil/src/main.ts ] && command -v deno >/dev/null 2>&1; then
  (
    cd /opt/bgutil
    DENO_DIR=/opt/bgutil/.cache/deno DENO_NO_PROMPT=1 DENO_NO_UPDATE_CHECK=1 \
      deno run --allow-env --allow-net \
        --allow-ffi=/opt/bgutil/node_modules \
        --allow-read=/opt/bgutil/node_modules \
        /opt/bgutil/src/main.ts --host 127.0.0.1 --port "${BGUTIL_PORT}"
  ) &
  BGUTIL_PID=$!
  READY=0
  for _ in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${BGUTIL_PORT}/ping" >/dev/null 2>&1; then
      READY=1
      break
    fi
    if ! kill -0 "$BGUTIL_PID" 2>/dev/null; then
      break
    fi
    sleep 0.5
  done
  if [ "$READY" -eq 1 ]; then
    echo "bgutil PO-token provider ready on 127.0.0.1:${BGUTIL_PORT}"
    if [ -z "${YTDLP_POT_PROVIDER_URL:-}" ]; then
      export YTDLP_POT_PROVIDER_URL="http://127.0.0.1:${BGUTIL_PORT}"
    fi
  else
    echo "WARNING: bgutil PO-token provider did not become ready; continuing without it" >&2
  fi
fi

exec uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1 --no-access-log