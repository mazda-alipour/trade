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

سرویس‌ها: `api`، `web`، `caddy` (TLS/reverse proxy). در استقرار هیبرید، `api`/`web`/`caddy` داخل و workerها/LLM/Scheduler خارج اجرا می‌شوند.

## تست و QA

```bash
python3 -m pytest -q                    # 24 تست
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
- `app/api` — FastAPI؛ `app/jobs` — APScheduler؛ `app/bot.py` — ربات تلگرام.
- `web/` — داشبورد Next.js RTL با طراحی Soft Glass.
- `ops/` — Caddyfile و backup.sh؛ `docs/plan/` — پلن و گزارش‌ها.

## امنیت

- توکن API را در `TRADEFORCE_API_TOKEN` تنظیم کنید؛ بدون آن API فقط برای محیط خصوصی محلی باز است.
- کلید صرافی فقط trade-only/read-only بدون دسترسی برداشت.
- kill-switch و سقف ضرر در risk engine پیاده شده‌اند، نه در پرامپت LLM.
- گزارش‌های پلن و کد هیچ secret ندارند؛ کلید SSH که در چت گذشته شد باید rotate شود.
