# Architecture options

> فرض‌ها: تیم تک‌نفره، بودجه <$100/ماه، محصول خصوصی، همه بازارها در محدوده ولی فازبندی عمق. تاریخ: 2026-12-21.

## Option A — Modular Monolith + Batch (پیشنهاد و تأییدشده در دور ۵)

یک مخزن Python (FastAPI) با ماژول‌های مرزی روشن؛ scheduler ساده (cron/APScheduler؛ Dagster در صورت نیاز واقعی)؛ DuckDB + Parquet برای analytical store؛ Postgres/SQLite برای metadata، claims و لاگ‌ها؛ FastAPI برای API؛ Next.js/React + Tailwind + shadcn/ui + نمودار شمعی SVG محلی (بدون TradingView/lightweight-charts، کاملاً آفلاین) برای داشبورد RTL؛ Telegram bot؛ Docker Compose روی VPS هیبرید (worker/داده/LLM خارج، API/فرانت داخل)؛ ایجنت‌ها با Python state machine ساده؛ LLMها پشت یک interface. جزئیات سرویس‌ها در [services.md](services.md).

```mermaid
flowchart LR
  subgraph Sources
    A[Exchange APIs / CCXT] --> I[Ingestion Adapters]
    B[TSETMC/Codal/tgju adapters] --> I
    C[FRED / COT / EDGAR] --> I
    D[Extraction API مالک / Telegram / RSS / News] --> I
  end
  I --> R[Raw immutable Parquet]
  R --> N[Normalizer + DQ]
  N --> S[(DuckDB / Parquet curated)]
  S --> F[Features & Indicators]
  F --> M[Models: TA, FA, Regime, Vol]
  S --> V[Backtest / CPCV / Paper]
  M --> AG[Agent modules + Critic]
  D --> CE[Claim Extraction]
  CE --> CJ[(Claims DB)]
  S --> SC[Scoring & Resolver]
  CJ --> SC
  SC --> FB[Feedback profiles/weights]
  FB --> AG
  AG --> RP[Risk Gate + Explainability]
  V --> RP
  RP --> UI[Telegram + Web Dashboard]
  UI --> J[(Paper / Journal log)]
  J --> FB
```

- **مزایا:** ساده‌ترین deploy، debug، هزینه کم (~$5–20 VPS)، تناسب کامل با تک‌نفره، تست/بک‌تست آسان.
- **معایب:** مقیاس‌پذیری افقی محدود؛ هم‌زمانی ingestion/backtest سنگین روی یک ماشین می‌تواند کند باشد.
- **چه زمانی:** MVP تا چند صد هزار نماد-روز و چند کاربر/تحلیلگر؛ همیشه تا وقتی نیاز واقعی به توزیع نباشد.

## Option B — Event-driven Microservices

Kafka/Redpanda/NATS + سرویس‌های جدا برای ingestion، feature، model، claim، scoring، execution + Postgres/ClickHouse.

- **مزایا:** مقیاس و جداسازی تیم/دیپلوی؛ real-time قوی.
- **معایب:** پیچیدگی عملیاتی و هزینه چندبرابر؛ برای تک‌نفره over-engineering؛ debugging سخت؛ ریسک شکست بالا.
- **چه زمانی:** چند تیم، چند مشتری هم‌زمان، SLA واقعی، tick real-time در مقیاس.

## Option C — Lakehouse + Agent Mesh

Delta/Iceberg روی object storage + orchestrator سنگین (Airflow/Dagster) + چند ایجنت مستقل با صف/پروتکل (MCP/A2A) و vector/graph memory.

- **مزایا:** حاکمیت داده قوی، بازتولیدپذیری، توسعه تیمی؛ مناسب محصول داده‌محور بزرگ.
- **معایب:** هزینه/پیچیدگی بالا، vendor lock-in بالقوه، velocity پایین؛ برای MVP خصوصی توجیه ندارد.
- **چه زمانی:** وقتی محصول عمومی/SaaS شد، نیاز به lineage/audit و چند منبع داده بزرگ پیدا شد.

## مقایسه سریع

| معیار | A: Monolith+Batch | B: Microservices | C: Lakehouse+Mesh |
|-------|-------------------|------------------|--------------------|
| تناسب تیم تک‌نفره | High | Low | Low |
| هزینه ماهانه اولیه | Low (~$5–30 زیرساخت) | Med-High | High |
| سرعت تحویل MVP | High | Low | Low |
| پیچیدگی عملیاتی | Low | High | High |
| مقیاس real-time | Low-Med | High | High |
| suitable for private tool | High | Low | Med |

**تصمیم:** Option A؛ مسیر ارتقا: استخراج سرویس ingestion/execution فقط وقتی بار یا نیاز real-time/جداسازی امنیتی واقعی شد (بدون بازنویسی مدل‌ها).
