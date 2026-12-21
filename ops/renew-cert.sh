#!/usr/bin/env bash
# Certbot deploy hook for tradeforce.ir: copy renewed cert into edge nginx container and reload.
set -euo pipefail
SRC=/root/tradeforce/letsencrypt/live/tradeforce.ir
DST=/root/tradeforce/certs
EDGE=${EDGE_NGINX_CONTAINER:-nimkaat-suite-nginx-1}
install -m 644 "$SRC/fullchain.pem" "$DST/origin.crt"
install -m 600 "$SRC/privkey.pem" "$DST/origin.key"
docker cp "$DST/origin.crt" "$EDGE:/etc/nginx/ssl-tradeforce/origin.crt"
docker cp "$DST/origin.key" "$EDGE:/etc/nginx/ssl-tradeforce/origin.key"
docker exec "$EDGE" nginx -t
docker exec "$EDGE" nginx -s reload
