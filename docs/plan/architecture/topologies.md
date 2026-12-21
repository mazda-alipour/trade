# Topologies

> هسته منتخب: Option A (Modular Monolith + Batch). دیاگرام‌ها جنبه‌های منطقی، داده، ایجنت، استقرار و حلقه فیدبک را نشان می‌دهند.

## 1. Logical topology (منتخب)

```mermaid
flowchart TB
  subgraph Data Layer
    DA[Data Adapters: CCXT/Exchange, TSETMC/Codal, FRED/COT/EDGAR, Extraction API مالک (هر پلتفرم), News]
    RAW[Raw Store: immutable Parquet]
    CUR[(Curated DuckDB/Parquet + metadata)]
    DQ[Data Quality + point-in-time]
  end
  subgraph Research
    FEAT[Features / Indicators]
    MODELS[Baselines + Regime + Vol + ML]
    VAL[Backtest Engine + CPCV/DSR/PBO]
  end
  subgraph Intelligence
    CLAIM[Claim Extractor]
    SCORE[Scoring / Resolver / Calibration]
    AGENTS[Specialist Agents + Critic]
    RISK[Deterministic Risk Gate]
  end
  subgraph Product
    API[FastAPI]
    BOT[Telegram Bot]
    WEB[Minimal RTL Dashboard]
    PAPER[Paper Trading + Immutable Signal Log]
  end
  DA --> RAW --> DQ --> CUR
  CUR --> FEAT --> MODELS --> AGENTS
  CUR --> VAL
  DA --> CLAIM --> SCORE
  CUR --> SCORE
  MODELS --> RISK
  AGENTS --> RISK
  SCORE --> AGENTS
  VAL --> RISK
  RISK --> API --> BOT
  API --> WEB
  API --> PAPER
  PAPER --> SCORE
```

## 2. Data topology (منتخب)

```mermaid
flowchart LR
  SRC[Sources] -->|append-only + fetched_at| RAW[(Parquet raw: source/date)]
  RAW --> ADJ[Corporate actions / symbol master]
  ADJ --> NORM[Normalizer: timezone, Jalali, Persian digits, units]
  NORM --> QA{Data quality gates}
  QA -->|pass| CUR[(DuckDB curated tables)]
  QA -->|fail| QUAR[(Quarantine + alert)]
  CUR --> DS[Versioned datasets snapshot]
  DS --> BT[Backtest / Features]
```

- الزامات: `event_time` جدا از `ingested_at`؛ داده تجدیدنظر‌شده برای macro با vintage (ALFRED) یا ذخیره نسخه‌های قبلی؛ symbol master برای تغییر نماد/تعدیل؛ حذف نشدن داده خام.
- گزینه جایگزین: ClickHouse/TimescaleDB وقتی حجم tick یا چند کاربر هم‌زمان آمد (فعلاً YAGNI).

## 3. Agent topology (منتخب: pipeline + critic)

```mermaid
flowchart TB
  Q[Question / Asset / Timeframe] --> ORCH[Deterministic Orchestrator]
  ORCH --> REG[Regime Context]
  REG --> TA[Technical Agent]
  REG --> FA[Fundamental Agent]
  REG --> MAC[Macro/On-chain Agent]
  REG --> SEN[Sentiment/Narrative Agent]
  REG --> CLM[Analyst Claims Agent]
  TA --> SYN[Synthesizer]
  FA --> SYN
  MAC --> SYN
  SEN --> SYN
  CLM --> SYN
  SYN --> CRIT[Critic / Devil's Advocate]
  CRIT -->|challenge| SYN
  CRIT --> OUT[Signal Card: thesis, evidence, confidence, invalidation]
  OUT --> RG[Risk Gate]
  RG -->|paper / propose / block| EXEC[Paper or Human-approved Execution]
```

- **توپولوژی جایگزین:** Debate بین ایجنت‌ها + رأی‌گیری وزن‌دار (هزینه LLM بالاتر، latency بیشتر، برای موارد با ابهام بالا). پیشنهاد: فقط برای تصمیم‌های با اطمینان پایین یا اختلاف نظر شدید فعال شود.
- هر ایجنت باید خروجی ساختاریافته و ادعای قابل امتیازدهی تولید کند؛ همان موتور SCORE آن را ارزیابی می‌کند و وزن routing را در رژیم‌های مختلف تنظیم می‌کند.

## 4. Deployment topology (هیبرید — تأییدشده در دور ۵)

```mermaid
flowchart LR
  subgraph Abroad VPS — Docker Compose
    ING[worker: Ingestion + ETL]
    SCH[scheduler: cron/APScheduler]
    AGW[agent runner: Python state machine]
    LLM[llm-gateway: self-hosted small / legal API provider]
    DB[(Postgres claims/log + DuckDB/Parquet analytics)]
    BKP[backup volume]
  end
  subgraph Iran-accessible VPS — Docker Compose
    CADDY[Caddy/TLS]
    API[FastAPI]
    WEB[Next.js RTL Dashboard]
    BOT[Telegram Bot]
  end
  ING --> DB
  AGW --> DB
  LLM --> AGW
  DB <-->|TLS read/write API| API
  API --> WEB
  API --> BOT
  CADDY --> WEB
  CADDY --> API
  DB --> BKP
```

- دو میزبان Docker Compose (یا در MVP یک VPS خارج + فرانت داخل): worker/scheduler/analytics/LLM خارج؛ FastAPI/Next.js/Caddy داخل؛ Postgres اصلی خارج و از API داخل با TLS و کاربر محدود.
- چون OpenAI ایران را پشتیبانی نمی‌کند [S1]، لایه `llm-gateway` قابل تعویض است؛ bulk extraction/scoring در worker خارج با مدل open-weight یا provider مجاز.
- secrets فقط در env/secret store یا docker secrets؛ کلید صرافی trade-only/read-only بدون برداشت؛ سقف ضرر ۵٪ و kill-switch در config سخت worker/risk.

## 5. Feedback loop topology

```mermaid
flowchart LR
  CLAIMS[Structured Claims: analyst + agent] --> RES[Outcome Resolver from market data]
  RES --> METRICS[Brier / Calibration / Hit / R:R / Elo]
  METRICS --> PROFILE[Analyst & Agent Profiles by regime/asset/horizon]
  PROFILE --> WEIGHTS[Independence-aware weights / routing]
  WEIGHTS --> AGENTS[Agents & Alerts]
  AGENTS --> CLAIMS
  USER[User decisions / journal] --> PROFILE
  PROFILE --> LEARN[Post-mortems + drift alerts]
  LEARN --> WEIGHTS
```

- safeguard: جلوگیری از حلقه خودتقویت‌کننده (وزن‌ها با shrinkage و independence penalty؛ shadow evaluation پیش از اعمال؛ human review در تغییرات بزرگ).
