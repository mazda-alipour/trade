# Services & technology plan — سرویس‌ها، تکنولوژی و قراردادها

> تأییدشده در دور ۵ مصاحبه (2026-12-21): FastAPI + Next.js/React، Docker Compose روی VPS هیبرید، DuckDB+Parquet + Postgres/SQLite، Python state machine + cron/APScheduler (LangGraph بعداً)، Next.js+Tailwind+shadcn/ui+نمودار شمعی SVG محلی (آفلاین).

## 1. سرویس‌ها (Docker Compose)

| Service | Tech | Host | مسئولیت |
|---------|------|------|---------|
| `web` | Next.js + React + Tailwind + shadcn/ui + نمودار شمعی SVG محلی (آفلاین) | داخل | داشبورد RTL/جلالی، signal cards، claims، journal |
| `api` | FastAPI (Python) | داخل | REST/OpenAPI، auth ساده توکنی، orchestration درخواست‌ها |
| `caddy` | Caddy | داخل | TLS، reverse proxy، هدرهای امنیتی |
| `bot` | Python httpx polling (app/bot.py) | داخل | هشدار، گزارش روزانه، تأیید فعال‌سازی/تغییر سقف |
| `worker` | Python | خارج | ingestion، ETL/DQ، feature، backtest، paper-trading |
| `scheduler` | APScheduler (یا cron) | خارج | زمان‌بندی jobها، retry، قفل اجرا |
| `agents` | Python state machine | خارج | ایجنت‌های تخصصی + Critic + Synthesizer (ماژول، در MVP داخل worker) |
| `llm-gateway` | Python adapter | خارج | interface یکسان برای مدل محلی/open-weight یا provider مجاز؛ لاگ مصرف/هزینه |
| `extraction-adapter` | Python | خارج | اتصال به سرویس استخراج API مالک (هر پلتفرم) + snapshot خام |
| `db` | Postgres | خارج | claims، scoring، profiles، users/prefs، audit/log، jobs metadata |
| `analytics` | DuckDB + Parquet (volume) | خارج | OHLCV/feature/raw immutable، backtest datasets |
| `backup` | restic/rclone به storage ارزان | خارج | backup رمزنگاری‌شده روزانه Postgres + Parquet |

MVP می‌تواند دو VPS را به یک VPS خارج + فرانت داخل (یا همان یک VPS با دسترسی محدود) کاهش دهد؛ مرز اصلی «داده/محاسبات خارج، API/فرانت داخل» است.

## 2. ساختار ماژولار (یک مخزن Python)

```
app/
  api/            # FastAPI routers
  core/           # config, security, logging
  data/           # adapters (exchange, tsetmc, macro, extraction_api), dq, schemas
  analytics/      # indicators, features, regime, backtest, validation
  claims/         # schema, extractor, resolver, scoring, anti_gaming
  agents/         # technical, fundamental, macro, sentiment, critic, orchestrator
  risk/           # position sizing, hard limits, kill-switch
  execution/      # paper broker, crypto adapter, OMS سبک
  jobs/           # APScheduler jobs
  llm/            # provider interface, prompts, eval, cost meter
web/              # Next.js app
ops/              # docker-compose.yml, Caddyfile, .env.example, backup
```

## 3. API endpoints (حداقلی)

- `GET /health`, `GET /ready`
- `GET /assets`, `GET /candles?symbol=&tf=&from=&to=`
- `GET /signals`, `GET /signals/{id}` — signal card با evidence/invalidation/confidence
- `GET /claims`, `GET /analysts`, `GET /analysts/{id}/profile`
- `POST /backtests`, `GET /backtests/{id}`
- `GET /paper/positions`, `GET /paper/trades`, `GET /risk/state`
- `POST /risk/kill-switch` (فقط با توکن مالک)
- `POST /journal`, `GET /journal`
- OpenAPI خودکار از FastAPI؛ auth با توکن/سشن خصوصی.

## 4. قرارداد داده کلیدی

**Claim (ادعای تحلیلگر/ایجنت):** `id, analyst_id, source_platform, source_url, snapshot_hash, published_at, extracted_at, asset, market, direction, target_price, horizon, invalidation, stated_confidence, ambiguity_score, status, resolved_at, outcome`.

**Signal Card:** `id, asset, market, timeframe, action, thesis, evidence[] (claim/data refs), confidence, invalidation, regime, agent_versions, model_versions, risk_notes, created_at`.

**Immutable log:** JSONL/SQLite append-only با `seq, prev_hash, ts, kind, payload, hash`؛ snapshot روزانه در git امضاشده/OpenTimestamps.

**Risk config:** `max_monthly_loss_pct=5` سرمایه تخصیص‌یافته هر ربات/کل، سقف per-trade، سقف exposure، kill_switch=true توقف همه.

## 5. زمان‌بندی jobها (APScheduler)

| Job | فرکانس | توضیح |
|-----|--------|-------|
| crypto_ohlcv | ۵m/۱h/روزانه | CCXT/exchange API، append-only |
| iran_gold_fx | ۱۵m/روزانه | طلا/سکه/تتر/دلار + cross-check و DQ |
| macro_fetch | روزانه/هفتگی (COT جمعه) | FRED/ALFRED vintage [S17]، COT [S16] |
| tse_daily | روزانه بعد marché | TSETMC/Codal/pytse + symbol master |
| extraction_sync | هر ۱۵–۶۰ دقیقه | سرویس استخراج API مالک → raw snapshot |
| claim_extract | batch ساعتی | MVP دستی/نیمه‌دستی با LLM اختیاری |
| resolve_and_score | روزانه/ساعتی | resolver بازار + Brier/Calibration/Elo |
| paper_step | هر ۵m/۱h | paper trading + immutable log |
| agent_cycle | روزانه/درخواستی | ایجنت‌ها + Critic + signal cards |
| backup | روزانه | Postgres + Parquet، رمزنگاری‌شده |

## 6. امنیت و عملیات

- `.env` هرگز در git؛ `secret scan` قبل commit؛ کلید صرافی trade-only/read-only بدون برداشت.
- Docker Compose با healthcheck، restart policy، volume پایدار، لاگ JSON + هشدار به تلگرام روی شکست job.
- Kill-switch و سقف ضرر ۵٪ ماهانه در کد risk (نه پرامپت LLM) و تست‌شده با chaos ساده.
- CI حداقلی: lint + unit tests + schema validation + backtest regression قبل deploy.
- Backup روزانه + تست restore ماهانه.
