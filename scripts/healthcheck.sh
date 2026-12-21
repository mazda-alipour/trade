#!/usr/bin/env bash
# Check API and web reachability for the running stack.
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8010}"
WEB_URL="${WEB_URL:-http://127.0.0.1:3010}"
fail=0
curl -fsS "$API_URL/health" >/dev/null && echo "api ok: $API_URL" || { echo "api down: $API_URL" >&2; fail=1; }
curl -fsS -o /dev/null "$WEB_URL/" && echo "web ok: $WEB_URL" || { echo "web down: $WEB_URL" >&2; fail=1; }
exit "$fail"
