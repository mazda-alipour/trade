# Stage 1 — Phase 0: Data layer report

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **کار انجام‌شده:**
  - `pyproject.toml` و ساختار پکیج `app/`.
  - `app/core/config.py`: تنظیمات env (data dir، token، سرویس استخراج، LLM، سقف ضرر ۵٪).
  - `app/data/schemas.py`: قراردادهای `Candle`, `DQReport`, `SignalCard`, `Claim`.
  - `app/data/store.py`: DuckDB + raw JSONL snapshotهای immutable.
  - `app/data/dq.py`: تشخیص duplicate، OHLC ناسازگار، volume منفی، gap و بازده پرت.
  - Adapterها: کریپتو (Binance klines + demo سازنده)، ایران (فرمول حباب سکه/طلای ۱۸ عیار/پرمیوم تتر)، macro (FRED/COT/EDGAR parsers)، اتصال به **سرویس استخراج API مالک** با retry و snapshot hash.
- **تست/QA:**
  - `python3 -m pytest -q` → **9 passed**.
  - پوشش: اعتبارسنجی Candle، داده deterministic، parserها، MockTransport برای adapterها، DQ، roundtrip ذخیره‌سازی، فرمول‌های ایران، retry/snapshot سرویس استخراج.
- **خروجی:** commit و push روی `main`.
- **باقی‌مانده:** Stage 2 (analytics/validation/claims/agents/risk/API) و Stage 3 (frontend/ops).
