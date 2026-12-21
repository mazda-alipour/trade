# TradeForce

ابزار خصوصی تحلیل چندبازاری با اعتبارسنجی سخت، امتیازدهی شفاف تحلیلگران و اجرای کنترل‌شده.
پلن کامل معماری، ریسک‌ها و مراحل در [docs/plan/](docs/plan/README.md) و گزارش هر مرحله در [docs/plan/reports/](docs/plan/reports/) است.

## اجرای محلی (بدون Docker)

```bash
# بک‌اند
pip install -e .            # یا: pip install fastapi pydantic uvicorn duckdb apscheduler httpx
TRADEFORCE_DATA_DIR=./data uvicorn app.api.main:app --host 127.0.0.1 --port 8000

# فرانت (Node 22+)
cd web && npm ci && API_INTERNAL_URL=http://127.0.0.1:8000 npm run build && API_INTERNAL_URL=http://127.0.0.1:8000 npm start
```

داشبورد: `http://localhost:3000` — نمودار SVG محلی است و با داده محلی/دمو بدون اینترنت هم کار می‌کند.
فونت Vazirmatn در زمان build داخل خروجی قرار می‌گیرد (self-hosted).

## اجرا با Docker Compose

```bash
cp env.example .env   # مقادیر را پر کنید؛ .env هرگز commit نمی‌شود
docker compose up -d --build
```

سرویس‌ها: `api`، `worker` (APScheduler: همگام‌سازی پسیو کرالر، worker تحلیل تسک‌ها، DQ و agent cycle)، `web`، `caddy` (TLS/reverse proxy). در استقرار هیبرید، `api`/`web`/`caddy` داخل و workerها/LLM/Scheduler خارج اجرا می‌شوند.

## تست و QA

```bash
python3 -m pytest -q                    # 31 تست
cd web && npm run typecheck && npm run build
python3 /root/.config/opencode/skills/soft-glass-ui/scripts/check_contrast.py --preset  # 20/20
```

## ساختار

- `app/data` — adapterها (کریپتو، ایران، macro، سرویس استخراج مالک)، DQ، DuckDB/Parquet.
- `app/analytics` — اندیکاتورها، بک‌تست با هزینه واقعی، walk-forward/CPCV/DSR/PBO/TrialRegistry، رژیم.
- `app/claims` — scoring (Brier/Calibration/Elo)، anti-gaming، resolver، store.
- `app/agents` — Technical/Sentiment + Critic + Orchestrator → SignalCard.
- `app/risk` — سقف ضرر سخت ۵٪ ماهانه و kill-switch.
- `app/execution` — PaperBroker؛ `app/llm` — provider abstraction (پیش‌فرض manual).
- `app/crawler` — gateway داده (گروه/پگ، پسیو pull/webhook، اکتیو SSE/NDJSON، شبیه‌ساز) + مدیر تسک‌های تحلیل.
- `app/api` — FastAPI (شامل `/crawler/*`)؛ `app/jobs` — APScheduler؛ `app/bot.py` — ربات تلگرام.
- `web/` — داشبورد Next.js RTL با طراحی Soft Glass.
- `ops/` — Caddyfile؛ `scripts/` — backup/restore/healthcheck؛ `ctl` — نقطه ورود عملیات (`./ctl help`)؛ `docs/plan/` — پلن، قرارداد کرالر/تحلیل و گزارش‌ها؛ `docs/plans/` — برنامه مدرن‌سازی.

## امنیت

- توکن API را در `TRADEFORCE_API_TOKEN` تنظیم کنید؛ بدون آن API فقط برای محیط خصوصی محلی باز است.
- کلید صرافی فقط trade-only/read-only بدون دسترسی برداشت.
- kill-switch و سقف ضرر در risk engine پیاده شده‌اند، نه در پرامپت LLM.
- گزارش‌های پلن و کد هیچ secret ندارند؛ کلید SSH که در چت گذشته شد باید rotate شود.

## مدیریت داده کرالر و تسک‌های تحلیل

- بخش‌های `#crawler` و `#analysis` در داشبورد: گروه‌های داده (شبکه اجتماعی/تحلیلگر/احساسات/قیمت)، پگ‌ها با حالت پسیو یا اکتیو، همگام‌سازی پسیو، شروع/توقف استریم قیمت، و تسک‌های تحلیل با وضعیت/پیشرفت/توقف/ادامه/لغو.
- بدون `CRAWLER_API_URL` و با `CRAWLER_SIMULATE=1` شبیه‌ساز محلی فعال است؛ با تنظیم URL و کلید، قرارداد HTTP/SSE واقعی استفاده می‌شود. جزئیات در [docs/plan/architecture/crawler-analysis-gateway.md](docs/plan/architecture/crawler-analysis-gateway.md).
- تست زنده: `TRADEFORCE_API_TOKEN=... ./ctl sync` برای اجرای همگام‌سازی پسیو از طریق API.

## استقرار دامنه (tradeforce.ir)
- `docker-compose.prod.yml` سرویس‌های `api`، `worker` و `web` را با imageهای آینه‌ای و volume `tf_data` اجرا می‌کند؛ `.env` کنار آن (git ignore) شامل `DOMAIN=tradeforce.ir` و `TRADEFORCE_API_TOKEN` است.
- نقشه دامنه‌ها: `tradeforce.ir` و `app.tradeforce.ir` → `web`، `api.tradeforce.ir` → `api`، `www.tradeforce.ir` → ریدایرکت به ریشه؛ `worker` فقط داخلی.
- Edge reverse proxy: `ops/nginx-tradeforce.conf` روی کانتینر مشترک nginx (پورت‌های 80/443) mount می‌شود؛ TLS با Let's Encrypt و hook تمدید `ops/renew-cert.sh`.
- جزئیات QA: `docs/plan/reports/09-deploy-domain-qa.md`.
