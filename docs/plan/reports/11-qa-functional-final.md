# گزارش QA عملکردی نهایی — 2026-12-21

- `pytest -q`: 31 passed.
- `npm run typecheck`: موفق؛ build داکر web در استقرار موفق.
- `docker compose -f docker-compose.prod.yml config -q`: موفق؛ `bash -n ctl scripts/*.sh ops/renew-cert.sh`: موفق.
- `check_contrast.py --preset`: 20/20 PASS.
- لایو: `http://tradeforce.ir`، `http://app.tradeforce.ir`، `http://api.tradeforce.ir/health`، `https://tradeforce.ir`، `https://api.tradeforce.ir/health` همگی 200؛ proxy وب `/api/crawler/status` → 200.
- Auth: بدون توکن 401، با توکن 200؛ `log/verify` → `valid=true`، 126 entry.
- کانتینرها: `api` healthy، `web` up، `worker` up.
- کرالر: passive sync 5 رکورد جدید؛ stream `BTCUSDT` start/stop → `idle`؛ تسک 100k: start→running با progress 10% و processed 10000؛ حذف موفق.
- UI: تب‌های مستقل و منوی همبرگری موبایل در تست CDP قبلی تأیید شد.
