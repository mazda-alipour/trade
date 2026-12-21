#!/usr/bin/env bash
# Single entry point for operating the TradeForce stack.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

case "${1:-help}" in
  up) docker compose up -d --build "${@:2}" ;;
  down) docker compose down ;;
  restart) docker compose restart "${@:2}" ;;
  status|ps) docker compose ps ;;
  logs) docker compose logs -f "${@:2}" ;;
  health) scripts/healthcheck.sh ;;
  backup) scripts/backup.sh ;;
  restore) shift; scripts/restore.sh "$@" ;;
  sync)
    curl -fsS -X POST "${API_URL:-http://127.0.0.1:8010}/crawler/sync" \
      -H "Authorization: Bearer ${TRADEFORCE_API_TOKEN:-}" ;;
  help|*)
    cat <<'HELP'
Usage: ./ctl <command>
  up [service...]      build and start compose services
  down                 stop stack (volumes kept)
  restart [service...] restart services
  status               compose service state
  logs [service...]    follow logs
  health               check API and web reachability
  backup               archive TRADEFORCE_DATA_DIR into backups/
  restore <file>       restore backup into TRADEFORCE_DATA_DIR
  sync                 trigger passive crawler sync via API
HELP
    ;;
esac
