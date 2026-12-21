# Decision matrix

> وزن‌ها برای هر تصمیم جمعاً ۱۰۰ هستند؛ امتیاز ۱–۵. زمینه: مالک تک‌نفره، بودجه <$100/ماه، ابزار خصوصی، دامنه بازار گسترده با فازبندی عمق. تاریخ: 2026-12-21.

## D-01 معماری کلان
**Criteria & weights:** fit تیم/بودجه 30 · سرعت تحویل 20 · سادگی عملیات 20 · مقیاس‌پذیری 15 · هزینه 15

| Option | Fit | Speed | Ops simplicity | Scalability | Cost | Weighted |
|--------|-----|-------|----------------|-------------|------|----------|
| A: Modular monolith + batch | 5 | 5 | 5 | 2 | 5 | **4.45** |
| B: Event-driven microservices | 2 | 2 | 2 | 5 | 2 | 2.45 |
| C: Lakehouse + agent mesh | 2 | 2 | 2 | 5 | 1 | 2.30 |

**Decision:** A. **Revisit when:** چند کاربر هم‌زمان/SLA real-time یا بیش از یک توسعه‌دهنده تمام‌وقت.

## D-02 Analytical/data store
**Criteria:** تناسب تک‌نفره/هزینه 25 · کارایی query تحلیلی 20 · قابلیت point-in-time/raw 20 · بالغ‌بودن/اکوسیستم 20 · سادگی ops 15

| Option | Solo/Cost | Query | PIT/Raw | Ecosystem | Ops | Weighted |
|--------|-----------|-------|---------|-----------|-----|----------|
| DuckDB + Parquet (SQLite/Postgres metadata) | 5 | 4 | 5 | 4 | 5 | **4.60** |
| Postgres + TimescaleDB | 4 | 3 | 4 | 5 | 3 | 3.85 |
| ClickHouse | 2 | 5 | 4 | 4 | 2 | 3.40 |
| QuestDB | 2 | 5 | 3 | 3 | 2 | 3.05 |

**Decision:** DuckDB + Parquet برای analytical، SQLite/Postgres برای metadata/claims/log. **Revisit when:** حجم tick یا هم‌زمانی نوشتن/خواندن سنگین.

## D-03 Backtest/validation engine
**Criteria:** چندبازاره/live parity 25 · انعطاف برای تهران (صف/حدنوسان) 25 · بالغ‌بودن 15 · لایسنس 15 · یادگیری/هزینه 20

| Option | Multi-asset/live | TSE fit | Maturity | License | Effort | Weighted |
|--------|------------------|---------|----------|---------|--------|----------|
| NautilusTrader + TSE venue/شبیه‌ساز اختصاصی | 5 | 3 | 5 | 4 (LGPL-3.0) | 3 | **4.10** |
| vectorbt (research) + شبیه‌ساز تهران + اجرای جدا | 3 | 3 | 4 | ? (NOASSERTION) | 4 | 3.35 |
| Freqtrade (کریپتو) | 2 | 1 | 4 | 3 (GPL-3.0) | 4 | 2.50 |
| backtrader | 2 | 2 | 2 | 3 (GPL-3.0) | 3 | 2.30 |

**Decision:** NautilusTrader برای crypto/perps/options/forex + venue یا شبیه‌ساز سفارشی TSE؛ vectorbt فقط در صورت تأیید لایسنس برای research سریع. **Revisit when:** لایسنس vectorbt روشن شد یا adapter تهران زودتر از انتظار بالغ شد.

## D-04 Orchestration/agent framework
**Criteria:** سادگی/کنترل 30 · قابلیت eval/observability 20 · هزینه 15 · بلوغ 20 · fit human-in-the-loop 15

| Option | Simplicity | Eval/Obs | Cost | Maturity | HITL | Weighted |
|--------|------------|----------|------|----------|------|----------|
| Python state machine + قالب‌های ساده | 5 | 3 | 5 | 5 | 4 | **4.40** |
| LangGraph | 3 | 5 | 4 | 5 | 5 | 4.10 |
| CrewAI | 3 | 3 | 4 | 4 | 3 | 3.35 |

**Decision:** state machine ساده در MVP با interface قابل تعویض؛ LangGraph وقتی branching/retry/checkpointing پیچیده شد [S11].

## D-05 LLM sourcing
**Criteria:** انطباق ToS/حقوقی 30 · هزینه 20 · کیفیت 20 · حریم خصوصی 15 · عملیات/تأخیر 15

| Option | Legal/ToS | Cost | Quality | Privacy | Ops | Weighted |
|--------|-----------|------|---------|---------|-----|----------|
| Provider abstraction + مدل open-weight خودمیزبان برای bulk | 5 | 4 | 3 | 4 | 3 | **4.10** |
| فقط مدل کوچک محلی | 5 | 5 | 2 | 5 | 2 | 3.95 |
| فقط API frontier خارجی | 2 | 2 | 5 | 2 | 4 | 2.80 |

**Decision:** abstraction + تست provider مجاز و مدل‌های کوچک برای extraction/scoring؛ مدل بزرگ فقط برای موارد کم‌حجم و از مسیر قانونی. **Revisit when:** provider مجاز با قیمت/کیفیت بهتر پیدا شد. OpenAI رسماً ایران را پوشش نمی‌دهد [S1]؛ قیمت‌ها تاریخ‌دار و متغیرند [S2].

## D-06 Jobs/scheduling
**Criteria:** سادگی 30 · observability 20 · recovery/retry 20 · هزینه 15 · مقیاس 15

| Option | Simplicity | Obs | Recovery | Cost | Scale | Weighted |
|--------|------------|-----|----------|------|-------|----------|
| cron/APScheduler + job runner خودنوشته سبک | 5 | 2 | 3 | 5 | 2 | 3.70 |
| Dagster | 3 | 5 | 5 | 4 | 4 | 4.05 |
| Airflow | 2 | 5 | 4 | 3 | 4 | 3.50 |

**Decision:** cron + job runner ساده در MVP؛ مهاجرت به Dagster وقتی تعداد DAGها/وابستگی‌ها و نیاز به backfill/lineage جدی شد.

## D-07 Immutable signal log
**Criteria:** verifiability 40 · سادگی 30 · هزینه 15 · مقاومت دستکاری 15

| Option | Verifiable | Simple | Cost | Tamper-evident | Weighted |
|--------|------------|--------|------|----------------|----------|
| JSONL/SQLite append-only + hash chain + commit امضاشده/OpenTimestamps دوره‌ای | 4 | 5 | 5 | 4 | **4.45** |
| immudb/ledger خارجی | 5 | 2 | 3 | 5 | 3.70 |

**Decision:** hash chain ساده + snapshot روزانه در git/تایم‌استمپ خارجی. **Revisit when:** نیاز audit بیرونی/چندکاربره.

## D-08 Product delivery
**Criteria:** سرعت MVP 30 · تناسب RTL/فارسی 20 · هزینه 15 · قابلیت توسعه 20 · موبایل/دسترسی 15

| Option | Speed | RTL | Cost | Extensibility | Mobile | Weighted |
|--------|-------|-----|------|---------------|--------|----------|
| Telegram bot + FastAPI + داشبورد سبک RTL | 5 | 4 | 5 | 4 | 5 | **4.65** |
| Streamlit/Gradio فقط | 5 | 3 | 5 | 2 | 3 | 3.80 |
| React/Next SPA کامل از روز اول | 2 | 4 | 4 | 5 | 4 | 3.55 |

**Decision:** Telegram-first + API + داشبورد سبک؛ SPA کامل بعد از تثبیت workflow.
