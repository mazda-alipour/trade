#!/usr/bin/env bash
set -euo pipefail

DATA_DIR="${TRADEFORCE_DATA_DIR:-./data}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_DIR"
tar -czf "$BACKUP_DIR/tradeforce-$STAMP.tar.gz" -C "$(dirname "$DATA_DIR")" "$(basename "$DATA_DIR")"
if [[ -n "${BACKUP_ENCRYPTION_KEY:-}" ]]; then
  openssl enc -aes-256-cbc -pbkdf2 -salt -in "$BACKUP_DIR/tradeforce-$STAMP.tar.gz" -out "$BACKUP_DIR/tradeforce-$STAMP.tar.gz.enc" -pass env:BACKUP_ENCRYPTION_KEY
  rm -f "$BACKUP_DIR/tradeforce-$STAMP.tar.gz"
fi
find "$BACKUP_DIR" -type f -name 'tradeforce-*' -mtime +14 -delete
echo "backup written: $BACKUP_DIR"
