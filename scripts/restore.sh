#!/usr/bin/env bash
# Restore a TradeForce backup tarball into TRADEFORCE_DATA_DIR.
set -euo pipefail

ARCHIVE="${1:-}"
DATA_DIR="${TRADEFORCE_DATA_DIR:-./data}"
if [[ -z "$ARCHIVE" || ! -f "$ARCHIVE" ]]; then
  echo "usage: scripts/restore.sh <backup.tar.gz[.enc]>" >&2
  exit 1
fi
if [[ -n "${BACKUP_ENCRYPTION_KEY:-}" && "$ARCHIVE" == *.enc ]]; then
  tmp="$(mktemp)"
  trap 'rm -f "$tmp"' EXIT
  openssl enc -d -aes-256-cbc -pbkdf2 -in "$ARCHIVE" -out "$tmp" -pass env:BACKUP_ENCRYPTION_KEY
  ARCHIVE="$tmp"
fi
mkdir -p "$DATA_DIR"
if [[ -n "$(ls -A "$DATA_DIR" 2>/dev/null)" && "${FORCE:-0}" != "1" ]]; then
  echo "refusing to restore into non-empty $DATA_DIR (set FORCE=1 to overwrite)" >&2
  exit 1
fi
tar -xzf "$ARCHIVE" -C "$(dirname "$DATA_DIR")"
echo "restored into $DATA_DIR"
