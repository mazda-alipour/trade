# Modernization Plan: TradeForce

Date: 2026-12-21
Inputs: `app/`, `web/`, `docs/plan/vision/vision-profile.md`, `docs/plan/architecture/crawler-analysis-gateway.md`, audit قبلی microservice-ops-packaging، گزارش‌های Stage 0 تا 6

## 1. Diagnosis (یک پاراگراف)
TradeForce یک ابزار خصوصی تحلیل بازار است: داده‌های کریپتو/ایران/کلان را جمع می‌کند، سیگنال را فقط با شواهد و شرط ابطال می‌سازد، ریسک ۵٪ ماهانه و kill-switch را سخت‌گیرانه اعمال می‌کند و داشبورد RTL شیشه‌ای دارد. نقطه قوت، هسته اعتبارسنجی/ریسک و قرارداد روشن `SignalCard` است؛ گلوگاه رشد، نبود لایه مدیریت داده (کرالر) و اجرای تسک‌های سنگین (مثل احساس روی ۱۰۰ میلیون کامنت) و پراکندگی ops است. این مرحله لایه داده/تسک را با قرارداد قابل اتصال به سرویس‌های آینده اضافه کرد و ops را کمی متمرکز کرد.

## 2. App snapshot
- Architecture: FastAPI modular monolith (`app/{data,analytics,claims,agents,risk,execution,llm,api,jobs,bot}`) + Next.js 15 RTL در `web/` + SQLite/DuckDB/Parquet + APScheduler.
- AI touchpoints: `app/llm/gateway.py` (provider abstraction، پیش‌فرض manual)، `app/agents/specialists.py` (`SentimentAgent` lexicon فارسی)، `app/crawler/analysis.py` (تحلیل نمونه تسک‌ها). کیفیت قرارداد: خوب برای state machine؛ مدل واقعی/LLM هنوز متصل نیست.
- Data flows: adapterها → `AnalyticsStore` + snapshot خام؛ کرالر → `CrawlerStore` + JSONL + `ImmutableLog` → تسک تحلیل → نتیجه در `AnalysisTask.result`.
- Quality signals: 31 تست pytest، `npm run typecheck/build`، 20/20 contrast؛ 3+1 سرویس Compose؛ `ctl` و `scripts/{backup,restore,healthcheck}.sh`.
- Unknowns: API واقعی سرویس کرالر، سرویس تحلیل/صف، ToS پلتفرم‌ها، مدل احساس فارسی جدید، منبع LLM قانونی.

## 3. Gap analysis
| Lens | Where it stands | Biggest gap | Cheapest win |
|---|---|---|---|
| Data management | گروه/پگ، پسیو pull+webhook، اکتیو SSE/NDJSON، شبیه‌ساز | Dedupe/idempotency و auto-resume استریم | کلید یکتا `peg_id+external_id` و ثبت cursor |
| Analysis tasks | چرخه عمر کامل + پیشرفت + رویداد + worker | اجرای واقعی ۱۰۰M با صف/shard/checkpoint | adapter سرویس تحلیل با همان قرارداد |
| Trust/validation | CPCV/DSR/PBO، شواهد/ابطال، ریسک سخت | اتصال داده واقعی به gate | pipeline واقعی داده → سیگنال → gate |
| AI mapping | نگاشت داده فقط deterministic در adapterها | نگاشت LLM برای منابع ناشناخته | schema canonical + sniff/profile + LLM mapper |
| Ops | 4 سرویس، env متمرکز، backup/restore، log cap | logs یکجا، cron مرکزی بیرون از پروسه | `logs/` مشترک + scheduler runner اختیاری |
| UX | بخش‌های `#crawler` و `#analysis` با polling و دمو | صفحه‌بندی/فیلتر/جزئیات رویداد | نمایش `events` تسک و جستجو |
| Security | Bearer token، env-only secrets | توکن مجزا برای webhook/کرالر و rotate کلید چت | `CRAWLER_WEBHOOK_TOKEN` جدا |

## 4. Data mapping track
- Maturity: **L1** (adapterهای دستی با schema ثابت). هدف: L2 پس از قرارداد کرالر، L3 پس از canonical schema + اعتبارسنجی، L4 با LLM mapper برای منابع جدید.
- مراحل: sniff (نوع منبع/پلتفرم) → profile (فیلدها، نرخ缺失، نمونه) → fingerprint (الگوی payload) → candidates (نگاشت به schema) → model (فقط وقتی قاعده کافی نیست) → validate (نوع/بازه/واحد) → route (گروه/پگ مقصد) → review (تأیید مالک برای نگاشت جدید) → apply → learn (ثبت الگوهای تأییدشده).
- Deterministic vs model: تشخیص پلتفرم/نوع، اعتبارسنجی عدد/زمان، dedupe و مسیردهی قطعی؛ LLM فقط پیشنهاد نگاشت فیلدهای ناشناخته و استخراج ساختار از متن آزاد.
- Evaluation: golden set از payloadهای واقعی هر پلتفرم، معیار precision/recall فیلد و نرخ reject؛ gate در CI قبل از افزودن adapter جدید.
- Privacy/cost: داده خام حساس ماسک شود؛ LLM فقط روی نمونه/فیلدهای لازم و با provider قانونی؛ پیش‌فرض بدون LLM.

## 5. Ideas considered
| # | Idea | Theme | Impact | Confidence | Effort | Fit | Risk | Priority |
|---|---|---|---|---|---|---|---|---|
| 1 | گروه/پگ + پسیو/اکتیو | Data | High | High | M | High | Low | P0 (انجام شد) |
| 2 | مدیر تسک با چرخه عمر/پیشرفت | Analysis | High | High | M | High | Low | P0 (انجام شد) |
| 3 | سرویس تحلیل مستقل با صف | Scale | High | Medium | L | High | Medium | P1 |
| 4 | LLM data mapper برای منابع جدید | AI | Medium | Medium | M | High | Medium | P1 |
| 5 | Dedupe/idempotency رکورد | Data | Medium | High | S | High | Low | P1 |
| 6 | Auto-resume استریم بعد از restart | Reliability | Medium | High | S | Medium | Low | P2 |
| 7 | Cron مرکزی host + logs مشترک | Ops | Medium | High | M | Medium | Low | P2 |
| 8 | صفحه جزئیات تسک با events | UX | Low | High | S | High | Low | P2 |

## 6. The plan
### Phase 0: Foundations (انجام شد)
Goal: قرارداد داده و تسک بدون وابستگی به سرویس‌های آینده.
Exit criteria: CRUD گروه/پگ، sync/webhook/stream، چرخه عمر تسک، تست‌ها و UI — محقق شد.

### Phase 1: اتصال کرالر واقعی (هفته ۱–۲)
- **What**: جایگزینی شبیه‌ساز با `CRAWLER_API_URL` واقعی و webhook.
- **Why**: داده واقعی پیش‌نیاز هر تحلیل و gate است.
- **Where**: `app/crawler/client.py`، `app/crawler/service.py`، `env.example`.
- **First slice**: تست قرارداد با MockTransport (انجام شد) + endpoint واقعی.
- **Acceptance**: sync پسیو بدون خطا، استریم قیمت با reconnect، رکوردها در `data/raw/crawler/` و SQLite.
- **Metric**: نرخ موفقیت sync، تأخیر p95 استریم.
- **Depends on**: API مالک. Effort: M.

### Phase 2: مقیاس تحلیل ۱۰۰M (هفته ۲–۵)
- **What**: سرویس تحلیل مستقل با صف و shard؛ `AnalysisTaskManager` به adapter تبدیل شود.
- **Why**: یک پروسه API برای ۱۰۰ میلیون آیتم و restart-safe checkpoint کافی نیست.
- **Where**: سرویس جدید `analysis-service` (پیشنهاد: Python + صف + Parquet/DuckDB)، `app/crawler/analysis.py`.
- **Design sketch**: `POST /tasks {kind, source_uri, total_items, batch_size}` → shardها در صف → workerها `processed_items` را اتمیک به‌روز می‌کنند → `GET /tasks/{id}`؛ idempotency با `task_id+shard+offset`.
- **Acceptance**: pause/resume/cancel واقعی، پیشرفت بدون گم‌شدن، throughput قابل اندازه‌گیری.
- **Metric**: آیتم/ثانیه، خطای پردازش، حافظه.
- **Risks**: هزینه/زمان؛ با نمونه‌گیری و پردازش دسته‌ای کاهش. Effort: L.

### Phase 3: AI data mapping + اعتماد (هفته ۵–۱۰)
- **What**: LLM mapper برای payloadهای جدید + golden set + نمایش شواهد در UI.
- **Where**: `app/data/adapters/`، `app/llm/`، تست‌های mapping.
- **Acceptance**: precision ≥ 95٪ روی golden set، fallback قطعی، بدون ارسال داده حساس.
- **Metric**: نرخ نگاشت خودکار تأییدشده. Effort: M.

### Phase 4: Ops پخته (موازی، هفته ۳–۶)
- **What**: logs مشترک، scheduler بیرونی اختیاری، healthcheck کامل، runbook.
- **Acceptance**: `./ctl health`، backup/restore آزمایش‌شده، مستندسازی. Effort: S–M.

## 7. Moonshots
- **Crawler marketplace/internal**: یک قرارداد واحد برای هر پلتفرم جدید با LLM mapping و تست خودکار — آزمایش: افزودن یک پلتفرم جدید فقط با تعریف گروه/پگ.
- **Sentiment در مقیاس**: تحلیل ۱۰۰M کامنت با مدل فارسی سبک و streaming aggregation — آزمایش: benchmark روی ۱M نمونه و مقایسه با lexicon.

## 8. Kill list
- TradingView/lightweight-charts (وابستگی خارجی/آفلاین‌نبودن) — رد شد.
- اجرای واقعی باینری آپشن — خارج از دامنه.
- microservice کامل برای MVP — over-engineering؛ modular monolith کافی است.
- ذخیره ۱۰۰M رکورد خام در SQLite — رد؛ Parquet/DuckDB.

## 9. Open decisions (for the owner)
| Decision | Options | Recommendation | Impact if delayed |
|---|---|---|---|
| قرارداد کرالر واقعی | REST pull+SSE / webhook / هر دو | pull+webhook برای پسیو، SSE برای اکتیو | شبیه‌ساز می‌ماند |
| محل اجرای worker تحلیل | داخل API / سرویس worker / host | سرویس worker در Compose | دو worker یا توقف تحلیل |
| مدل احساس فارسی | ParsBERT قدیمی / مدل جدید / API | مدل جدید self-host + lexicon fallback | نتیجه واقعی نیست |
| Retention داده خام | ۷/۳۰/۹۰ روز | ۳۰ روز با snapshot | حجم دیسک |

## 10. Risks and assumptions
- فرض: سرویس کرالر مالک با قرارداد مستندشده سازگار است یا adapter کوچک لازم دارد.
- فرض: داده پلتفرم‌ها با ToS سازگار جمع‌آوری می‌شود.
- ریسک: SQLite + WAL روی volume مشترک بین api و worker؛ در بار بالا به Postgres یا تفکیک نویسنده مهاجرت شود.
- ریسک: نبود dedupe باعث تکرار رکورد در webhookهای retry می‌شود؛ زودتر اضافه شود.

## 11. How we will know it is working
| Metric | Baseline | Target |
|---|---|---|
| پوشش تست بک‌اند | 31 تست | ≥ 40 با تست‌های قرارداد/صف |
| تسک تحلیل همزمان | 1 worker در API | چند worker موازی |
| نرخ موفقیت sync پسیو | شبیه‌ساز 100٪ | ≥ 99٪ با سرویس واقعی |
| تأخیر استریم قیمت p95 | شبیه‌ساز 400ms | < 1s |
| زمان restore/boot | مستند نشده | < 10 دقیقه با `./ctl` |
