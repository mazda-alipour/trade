# Crawler Data Gateway و مدیر تسک‌های تحلیل

- **تاریخ:** 2026-12-21
- **وضعیت:** پیاده‌سازی‌شده در API/داشبورد با کلاینت شبیه‌ساز و قرارداد HTTP آماده اتصال به سرویس‌های آینده
- **دامنه:** مدیریت گروه‌های داده و پگ‌ها، تحویل پسیو (pull/webhook)، استریم اکتیو (SSE/NDJSON)، و چرخه عمر تسک‌های تحلیل سنگین

## ۱. مدل داده

| موجودیت | تعریف | نکته |
|---|---|---|
| `DataGroup` | گروه داده: شبکه اجتماعی، تحلیلگر، احساسات، قیمت، کلان یا سایر | `mode` پیش‌فرض گروه: `passive` یا `active`؛ `platform` مثل `telegram`/`x`/`instagram`/`market` |
| `DataPeg` | زیرجریان داده داخل گروه (مثلاً «کانال‌ها»، «کامنت‌های اینستاگرام»، `BTCUSDT`) | `mode` اختیاری؛ در صورت `null` از گروه ارث می‌برد؛ `effective_mode` محاسبه‌شده |
| `CrawlerRecord` | رکورد خام تحویل‌شده | payload در SQLite + snapshot خام JSONL در `data/raw/crawler/` با `snapshot_hash` |
| `AnalysisTask` | تسک تحلیل (احساس، استخراج ادعا/موجودیت، تجمیع، سفارشی) | وضعیت‌ها: `queued` → `running` ⇄ `paused` → `completed` / `failed` / `cancelled`؛ `retry` از `failed`/`cancelled` |
| `TaskEvent` | رویدادهای هر تسک | برای نمایش تاریخچه و audit؛ همراه با `ImmutableLog` |

### قاعده انتخاب حالت

- **پسیو (`passive`)**: هر داده‌ای که نیاز به تأخیر پایین ندارد (شبکه‌های اجتماعی، کامنت‌ها، کانال تحلیلگران، متن‌ها). تحویل از طریق:
  1. **Pull دوره‌ای** با cursor: `GET {CRAWLER_API_URL}/groups/{group_id}/pegs/{peg_id}/deliveries?cursor=&limit=` → `{"records": [...], "next_cursor": "...", "has_more": false}`؛ زمان‌بندی با `CRAWLER_SYNC_MINUTES` و اندازه صفحه `CRAWLER_BATCH_SIZE`.
  2. **Webhook فشاری**: `POST /crawler/deliveries` با `Authorization: Bearer <TRADEFORCE_API_TOKEN>`.
- **اکتیو (`active`)**: فقط برای استریم قیمت لحظه‌ای و داده‌های حساس به تأخیر. کلاینت به `GET {CRAWLER_API_URL}/stream?group_id=&peg_id=` وصل می‌شود و SSE (`data: {...}`) یا NDJSON را خط‌به‌خط می‌خواند؛ مصرف‌کننده هر ۱۰ تیک یا ۲۵۰ms بافر را flush می‌کند.
- پگ اکتیو با sync پسیو رد می‌شود (`400`) و پگ پسیو با start استریم رد می‌شود.

## ۲. قرارداد سرویس کرالر (آینده)

متغیرها: `CRAWLER_API_URL`، `CRAWLER_API_KEY`، `CRAWLER_SIMULATE` (اگر URL خالی و simulate روشن باشد شبیه‌ساز محلی فعال است؛ در غیر این صورت حالت `offline` و endpointها `503` می‌دهند).

| متد | مسیر | پاسخ |
|---|---|---|
| GET | `/health` | `200` هر بدنه‌ای؛ مبنای `reachable` |
| GET | `/groups/{group_id}/pegs/{peg_id}/deliveries?cursor=&limit=` | JSON با `records` (لیست دیکشنری؛ `ts`/`published_at`/`timestamp` اختیاری)، `next_cursor`، `has_more` |
| GET | `/stream?group_id=&peg_id=` | SSE یا NDJSON؛ هر آیتم دیکشنری با `ts` و فیلدهای داده؛ اتصال طولانی با reconnect سمت TradeForce (۳ خطا → توقف و وضعیت `error`) |

هدرها: `Authorization: Bearer <CRAWLER_API_KEY>` در صورت تنظیم. خطای شبکه/HTTP به `DataSourceError` تبدیل و در `ImmutableLog` ثبت می‌شود.

**Webhook به TradeForce:**

```http
POST /crawler/deliveries
Authorization: Bearer <TRADEFORCE_API_TOKEN>
Content-Type: application/json

{
  "group_id": "social-x",
  "peg_id": "x-posts",
  "mode": "passive",
  "cursor": "c-123",
  "records": [{"ts": "2026-12-21T00:00:00Z", "text": "..."}],
  "meta": {"source": "webhook"}
}
```

پاسخ: `{"group_id","peg_id","mode","received","stored","cursor","snapshot_hash"}`. سقف هر تحویل ۱۰٬۰۰۰ رکورد است.

## ۳. API داخلی TradeForce (همه با `auth`)

| گروه | مسیرها |
|---|---|
| وضعیت | `GET /crawler/status`، `GET /crawler/health` |
| گروه‌ها | `GET/POST /crawler/groups`، `PATCH/DELETE /crawler/groups/{group_id}` |
| پگ‌ها | `GET/POST /crawler/pegs` (فیلتر `group_id`)، `PATCH/DELETE /crawler/pegs/{peg_id}` |
| پسیو | `POST /crawler/pegs/{peg_id}/sync`، `POST /crawler/sync`، `POST /crawler/deliveries`، `GET /crawler/records?group_id=&peg_id=&limit=` |
| اکتیو | `POST /crawler/pegs/{peg_id}/stream/start`، `POST /crawler/pegs/{peg_id}/stream/stop`، `GET /crawler/pegs/{peg_id}/ticks?limit=` |
| تسک‌ها | `GET/POST /crawler/tasks` (فیلتر `status`/`group_id`)، `GET /crawler/tasks/{task_id}` (شامل `events`)، `POST /crawler/tasks/{task_id}/action` (`start|pause|resume|cancel|retry`)، `DELETE /crawler/tasks/{task_id}` |

## ۴. مدیر تسک تحلیل

- **اجرا:** worker رشته‌ای درون API (وقتی `TRADEFORCE_ANALYSIS_IN_API=1`) یا در سرویس `worker` (APScheduler هر ثانیه `tick`). در Compose، API با `TRADEFORCE_ANALYSIS_IN_API=0` اجرا می‌شود تا دو worker هم‌زمان نباشد.
- **پیشرفت:** هر tick به اندازه `max(batch_size, ceil(total/20))` جلو می‌رود؛ برای ۱۰۰ میلیون آیتم با batch=1000، ۲۰ گام تقریبی (هر tick ۵٪) و رویداد ثبت می‌شود. تسک نمونه «تحلیل احساس بر ۱۰۰ میلیون متن کامنت» در اولین راه‌اندازی seed می‌شود.
- **نتیجه:** برای `sentiment` روی نمونه رکوردهای گروه (حداکثر ۲۰۰ رکورد دارای متن) با lexicon فارسی `SentimentAgent` محاسبه می‌شود: `positive/negative/neutral/bias/sample_size/analyzer` و پرچم `simulated: true` تا زمانی که مدل واقعی/سرویس تحلیل متصل شود. برای سایر نوع‌ها نتیجه placeholder است.
- **مقیاس واقعی (فاز بعد):** سرویس تحلیل مستقل با صف (مثلاً Redis/Postgres queue یا DuckDB partition)، پردازش دسته‌ای idempotent بر اساس `task_id + shard`، checkpoint روی `processed_items`، و به‌روزرسانی پیشرفت به‌صورت batch (نه هر آیتم). قرارداد پیشنهادی: `POST {ANALYSIS_API_URL}/tasks`، `GET /tasks/{id}`، `POST /tasks/{id}/cancel`؛ تا زمان مشخص‌شدن، `AnalysisTaskManager` نقش adapter را دارد.

## ۵. ذخیره‌سازی و audit

- `data/crawler.sqlite`: جداول `groups`, `pegs`, `records`, `tasks`, `task_events`, `meta`.
- `data/raw/crawler/{group_id}_{peg_id}-*.json`: snapshot خام هر تحویل + hash.
- `ImmutableLog`: رویدادهای `crawler_catalog_seeded`, `crawler_group_*`, `crawler_peg_*`, `crawler_delivery`, `crawler_sync*`, `crawler_stream_*`, `analysis_task_*`.

## ۶. محدودیت‌های شناخته‌شده (آگاهانه)

- **Dedupe:** فعلاً رکورد تکراری بر اساس `record_id`/cursor حذف نمی‌شود؛ تا اتصال سرویس واقعی، webhook باید idempotent بفرستد یا بعداً کلید یکتا (`peg_id + external_id`) اضافه شود.
- **پایداری استریم:** threadهای استریم در حافظه‌اند و با restart از بین می‌روند؛ auto-resume بعد از restart اضافه نشده است.
- **مقیاس دیتابیس:** SQLite برای حجم نمونه/توسعه مناسب است؛ برای ۱۰۰ میلیون رکورد خام باید به Parquet/DuckDB یا صف منتقل شود (تحلیل فقط خواندنی است).
- **احراز هویت webhook:** همان توکن مالک استفاده می‌شود؛ در صورت نیاز به چند سرویس، توکن مجزا برای کرالر اضافه شود.
- **ToS/حقوقی:** استخراج تلگرام/X/اینستاگرام باید با قوانین پلتفرم و حریم خصوصی سازگار باشد؛ داده خصوصی افراد ذخیره نشود و متن خام با retention محدود نگه داشته شود.
