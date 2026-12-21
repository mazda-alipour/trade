# Stage 8 — بسته‌بندی Ops و به‌روزرسانی برنامه مدرن‌سازی

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **هدف:** اجرای یافته‌های audit بسته‌بندی (microservice-ops-packaging) تا حد لازم و بدون over-engineering، به‌روزرسانی مستندات برنامه/چشم‌انداز.

## کار انجام‌شده
- **`env.example`**: افزودن `CRAWLER_API_URL`، `CRAWLER_API_KEY`، `CRAWLER_SIMULATE`، `CRAWLER_SYNC_MINUTES`، `CRAWLER_BATCH_SIZE`، `TRADEFORCE_ANALYSIS_IN_API` با توضیح.
- **`docker-compose.yml`**:
  - سرویس جدید `worker` با `python -m app.jobs.scheduler` روی همان volume داده (`tf_data`) و وابسته به healthy بودن API؛ مسئول `crawler_passive_sync` و `analysis_worker` و جاب‌های قبلی.
  - API در Compose با `TRADEFORCE_ANALYSIS_IN_API=0` تا worker تحلیلی تکراری ایجاد نشود.
  - `logging` با چرخش `json-file` (max-size 10m، max-file 3) برای هر چهار سرویس.
  - `docker compose config -q` → موفق.
- **`scripts/` و `ctl`**:
  - انتقال `ops/backup.sh` → `scripts/backup.sh` (با `git mv`).
  - `scripts/restore.sh` (پشتیبانی از فایل `.enc` با `BACKUP_ENCRYPTION_KEY`، امتناع از بازنویسی داده موجود مگر `FORCE=1`).
  - `scripts/healthcheck.sh` (بررسی `/health` API و `/` وب).
  - `ctl` با دستورات `up/down/restart/status/logs/health/backup/restore/sync/help`.
  - `bash -n` روی همه اسکریپت‌ها → موفق.
- **`README.md`**: به‌روزرسانی ساختار (scripts/ctl)، تعداد تست‌ها، سرویس worker و اشاره به مستند کرالر/تسک.
- **مستندات:**
  - `docs/plan/architecture/crawler-analysis-gateway.md` — قرارداد و معماری.
  - `docs/plans/modernization-plan-2026-12-21.md` — برنامه مدرن‌سازی طبق قالب ai-app-modernizer (تشخیص، gap، data mapping track، ایده‌ها، فازها، ریسک‌ها، تصمیم‌های باز).
  - `docs/plan/vision/vision-profile.md` — Round 6 با فرض‌های کرالر/تسک و سؤالات باز.
- **`docs/plan/STATUS.md`**: ثبت Stage 7 و 8.

## تصمیم‌های آگاهانه (YAGNI)
- Cron host جداگانه ساخته نشد؛ APScheduler داخل سرویس `worker` نقش scheduler مرکزی را دارد (پیش‌فرض فعلی). اگر نیاز به جاب‌های خارج از Docker یا اجرای host شد، `config/jobs.conf` + runner اضافه شود.
- پوشه `logs/` مشترک و bootstrap یک‌خطی کامل اضافه نشد؛ logها با docker logging چرخش می‌کنند و `ctl up` نقش bootstrap را دارد. در استقرار واقعی روی VPS، در صورت نیاز لاگ‌ها به `logs/` mount شوند.
- scheduler همچنان in-process است؛ انتقال به سرویس جدا فقط در صورت چند replica یا نیاز به jitter/قفل توزیع‌شده لازم است.

## تست/QA
- `docker compose config -q` → موفق.
- `bash -n ctl scripts/*.sh` → موفق.
- `python3 -m pytest -q` → **31 passed** (پس از تغییرات).
- `npm run typecheck && npm run build` → موفق.
- `check_contrast.py --preset` → 20/20 PASS.
- اجرای زنده API/وب و بررسی endpointهای کرالر/تسک (جزئیات در گزارش 07).

## خروجی
commit و push روی `main`.
