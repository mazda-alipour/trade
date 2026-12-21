# Stage 7 — مدیریت داده کرالر + مدیر تسک‌های تحلیل

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **هدف:** افزودن مدیریت گروه‌های داده و پگ‌ها (پسیو/اکتیو)، دریافت داده پسیو با pull/webhook و استریم اکتیو، و مدیر تسک تحلیل با وضعیت/پیشرفت/کنترل؛ آماده اتصال به سرویس‌های مستقل آینده.

## کار انجام‌شده

### بک‌اند
- **`app/crawler/schemas.py`**: مدل‌های Pydantic برای `DataGroup`، `DataPeg` (با `effective_mode` و ارث‌بری حالت از گروه)، `CrawlerRecord`، `AnalysisTask`، `TaskEvent`، درخواست/پاسخ‌های CRUD، `DeliveryRequest/Result`، `CrawlerStatus`. شمارش/مقادیر با اعتبارسنجی `Field` (سقف ۱۰٬۰۰۰ رکورد در هر تحویل، batch تا ۵ میلیون).
- **`app/crawler/store.py`**: `CrawlerStore` روی SQLite (`data/crawler.sqlite`) با WAL؛ جداول `groups`, `pegs`, `records`, `tasks`, `task_events`, `meta`؛ ایندکس روی `peg_id/group_id`؛ `stats()`.
- **`app/crawler/client.py`**:
  - `HttpCrawlerClient`: قرارداد سرویس آینده: `GET /health`، `GET /groups/{g}/pegs/{p}/deliveries?cursor=&limit=`، `GET /stream?group_id=&peg_id=` (SSE/NDJSON خط‌به‌خط)؛ هدر `Authorization: Bearer CRAWLER_API_KEY`؛ تزریق `httpx.Client` برای تست.
  - `SimulatedCrawlerClient`: تولید داده فارسی/قیمت برای شبکه‌های اجتماعی، تحلیلگران، احساسات و استریم قیمت (BTCUSDT/XAUUSD/IR_COIN).
  - `build_crawler_client`: اگر `CRAWLER_API_URL` ست باشد HTTP، وگرنه اگر `CRAWLER_SIMULATE=1` شبیه‌ساز، وگرنه `None` (offline).
- **`app/crawler/service.py`**: `CrawlerService` با:
  - seed کاتالوگ پیش‌فرض (۵ گروه، ۱۰ پگ): شبکه اجتماعی تلگرام، شبکه اجتماعی X، تحلیلگران تلگرام، احساسات کامنت‌ها، قیمت لحظه‌ای بازار.
  - CRUD گروه/پگ + اعتبارسنجی یکتایی و وجود گروه؛ حذف آبشاری پگ‌ها/رکوردها.
  - `ingest`: snapshot خام JSONL با hash در `data/raw/crawler/` + ذخیره رکورد در SQLite + به‌روزرسانی cursor/شمارنده/آخرین تحویل + رویداد `ImmutableLog`.
  - `sync_peg`/`sync_all_passive`: فقط پگ‌های پسیو، صفحه‌بندی با `has_more`، ثبت وضعیت `syncing/ok/error`، `last_sync_at`.
  - `start_stream`/`stop_stream`: thread دیمون برای پگ اکتیو، flush دسته‌ای هر ۱۰ تیک یا ۲۵۰ms، retry تا ۳ خطا، وضعیت `connecting/streaming/error/idle`.
  - خطاهای دامنه: `CrawlerOfflineError` (503)، `DataSourceError` (502)، ورودی نامعتبر (400).
- **`app/crawler/analysis.py`**: `AnalysisTaskManager` با ماشین وضعیت `queued → running ⇄ paused → completed | failed | cancelled` و `retry` از `failed/cancelled`؛ worker رشته‌ای (در API یا scheduler)؛ پیشرفت batch (حداقل `batch_size` یا `ceil(total/20)`)؛ رویدادهای تسک و `ImmutableLog`؛ seed تسک نمونه «تحلیل احساس بر ۱۰۰ میلیون متن کامنت»؛ تحلیل sentiment نمونه با lexicon فارسی و پرچم `simulated: true`.
- **API (`app/api/main.py`)**: همه مسیرهای `/crawler/*` (وضعیت، health، گروه‌ها، پگ‌ها، sync، deliveries، records، stream start/stop، ticks، tasks CRUD/action) زیر `auth`؛ ثبت `crawler/analysis/crawler_store` روی `app.state`؛ shutdown پاک threadها.
- **Scheduler (`app/jobs/scheduler.py`)**: جاب‌های `crawler_passive_sync` (هر `CRAWLER_SYNC_MINUTES`) و `analysis_worker` (هر ۱ ثانیه) + توابع `run_crawler_sync`/`run_analysis_tick`.
- **Config (`app/core/config.py`)**: `CRAWLER_API_URL`، `CRAWLER_API_KEY`، `CRAWLER_SIMULATE`، `CRAWLER_SYNC_MINUTES`، `CRAWLER_BATCH_SIZE`، `TRADEFORCE_ANALYSIS_IN_API` (سازگار با `Settings(data_dir=...)` موجود).
- **مستندات:** `docs/plan/architecture/crawler-analysis-gateway.md` (مدل داده، قرارداد سرویس آینده، جدول endpointها، محدودیت‌ها و مسیر مقیاس ۱۰۰M).

### فرانت‌اند (Soft Glass)
- `web/lib/api.ts`: تایپ‌های `DataGroup`, `DataPeg`, `CrawlerStatus`, `CrawlerRecord`, `AnalysisTask`, `TaskEvent`, payloadها؛ متدهای API برای همه endpointها؛ داده‌های دمو (`DEMO_GROUPS`, `DEMO_PEGS`, `DEMO_TASKS`, `DEMO_TICKS`, `DEMO_CRAWLER_STATUS`) برای fallback آفلاین.
- `web/app/page.tsx`:
  - ناوبری جدید: «داده کرالر» و «تسک‌های تحلیل».
  - بخش `#crawler`: کارت وضعیت (حالت کرالر، تعداد گروه/پگ/رکورد/استریم، آخرین همگام‌سازی، همگام‌سازی همه پگ‌های پسیو)، جدول گروه‌ها + فرم افزودن گروه (نام، پلتفرم، دسته، حالت)، جدول پگ‌ها + دکمه همگام‌سازی پسیو یا شروع/توقف استریم اکتیو + نمایش آخرین قیمت + فرم افزودن پگ (گروه، نام، نوع، هدف، حالت اختصاصی/ارث‌بری).
  - بخش `#analysis`: فرم ایجاد تسک (نام، نوع، گروه، تعداد کل، واحد؛ پیش‌فرض ۱۰۰٬۰۰۰٬۰۰۰ متن کامنت)، کارت هر تسک با نوار پیشرفت، درصد، processed/total، batch، زمان شروع/پایان، نتیجه sentiment (مثبت/منفی/خنثی/سوگیری/نمونه)، خطا و دکمه‌های شروع/توقف موقت/ادامه/لغو/اجرای مجدد.
  - Polling هر ۴ ثانیه در حالت متصل؛ در حالت دمو تغییرات محلی شبیه‌سازی می‌شوند.
- `web/app/globals.css`: استایل‌های `sg-btn--sm`, `sg-stat-grid`, `sg-form-row`, `sg-progress`, `sg-task*` با پشتیبانی تم روشن/تاریک (سبز کله‌اردکی × خرمایی) و ریسپانسیو.

## تست و QA
- `python3 -m pytest -q` → **31 passed** (۲۴ تست قبلی + ۷ تست جدید در `tests/test_crawler.py`):
  - CRUD و مدل گروه/پگ و ارث‌بری حالت، یکتایی و حذف آبشاری.
  - sync پسیو، webhook delivery، snapshot خام، رد sync روی پگ اکتیو و peg نامعتبر، اعتبار `ImmutableLog`.
  - استریم اکتیو شبیه‌سازی‌شده: دریافت tick با price/ts، رد استریم روی پگ پسیو، توقف تمیز.
  - حالت offline: خطای `CrawlerOfflineError` برای sync/start stream.
  - قرارداد `HttpCrawlerClient` با `httpx.MockTransport` (health، pull با limit/cursor، SSE stream).
  - چرخه عمر تسک: seed تسک ۱۰۰M، create/start/tick/pause/resume/complete، cancel/retry/delete و خطای گروه ناموجود.
  - API end-to-end با `TestClient`: احراز هویت ۴۰۱، وضعیت، گروه/پگ، sync، delivery، stream start/ticks/stop، tasks create/action/detail/delete، تأیید `ImmutableLog`.
- `npm run typecheck` → موفق؛ `npm run build` → موفق (صفحه اصلی 14.8 kB / 118 kB first load).
- `check_contrast.py --preset` → **20/20 PASS**.
- **اجرای زنده:** API روی `127.0.0.1:8010` و وب روی `127.0.0.1:3010`:
  - `POST /crawler/pegs/telegram-channels/sync` → ۵ رکورد ذخیره شد.
  - `POST /crawler/pegs/BTCUSDT/stream/start` → tick واقعی با قیمت `61239.48` و سپس `stream/stop` → `idle`.
  - تسک ۱۰۰M: start → پس از ~۲ ثانیه `running` با `progress=35`, `processed_items=35,000,000` و نتیجه sentiment؛ pause → `paused`؛ resume → `running`.
  - پروکسی وب `/api/crawler/status` → `200`.

## محدودیت‌ها / بدهی فنی آگاهانه
- Dedupe رکورد و idempotency webhook هنوز پیاده نشده (نیازمند کلید یکتا از سرویس کرالر).
- استریم‌ها بعد از restart خودکار resume نمی‌شوند.
- تحلیل واقعی ۱۰۰M در API انجام نمی‌شود؛ worker فعلی پیشرفت batch و نتیجه نمونه/شبیه‌سازی را نمایش می‌دهد. سرویس تحلیل مستقل + صف در فاز بعد.
- SQLite برای حجم بالا مناسب نیست؛ مسیر مهاجرت در سند gateway آمده است.

## خروجی
commit و push روی `main`.
