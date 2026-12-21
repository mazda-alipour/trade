# TradeForce — پلن پلتفرم تحلیل بازار (پیش‌نویس Plan Mode)

> تاریخ: 2026-12-21 · وضعیت: Plan-mode draft در `/root/.opencode/plan` · زبان: فارسی
> این فایل‌ها هنوز در ریپو `trade` کامیت/پوش نشده‌اند؛ Plan mode اجازه تغییر ریپو را نمی‌دهد.

## خلاصه اجرایی

- **محصول:** ابزار خصوصی تحلیل و پژوهش بازار برای مالک؛ بدون عرضه عمومی، بدون multi-tenancy و billing.
- **دامنه بازار:** معماری market-agnostic با adapter برای همه بازارها؛ اما **عمق MVP** روی کریپتو + طلا/سکه/تتر/دلار ایران، سپس بورس تهران، سپس سهام جهانی/فارکس/آپشن. آپشن باینری در execution و توصیه وارد نمی‌شود.
- **هسته تمایز:** موتور **استخراج ادعای ساختاریافته و امتیازدهی تحلیلگران/کانال‌ها** (claim schema، Brier/Calibration، Elo، سوگیری‌گیری، تشخیص کپی/تأخیر/پامپ) + همان موتور برای امتیازدهی ایجنت‌های داخلی.
- **اعتبارسنجی:** هیچ سیگنالی بدون عبور از gate (کارمزد/لغزش/اسپرد/محدودیت بازار، Walk-forward/CPCV، Deflated Sharpe/PBO، paper-trading با لاگ تغییرناپذیر) منتشر نمی‌شود.
- **پشته پیشنهادی (تأییدشده در دور ۵ مصاحبه، بودجه <$100/ماه، تک‌نفره):** Python modular monolith (FastAPI) + Next.js/React dashboard (Tailwind + shadcn/ui + نمودار شمعی SVG محلی RTL، فونت self-hosted)؛ DuckDB + Parquet (داده خام immutable + نرمال‌شده) + Postgres/SQLite برای claims/log؛ Docker Compose روی VPS هیبرید؛ adapterهای داده شامل **سرویس استخراج API موجود مالک**؛ NautilusTrader برای کریپتو/آپشن/فارکس + شبیه‌ساز اختصاصی بورس تهران (صف/حدنوسان)؛ ایجنت‌ها به‌صورت ماژول‌های Python + state machine ساده + ایجنت منتقد (LangGraph بعداً)؛ cron/APScheduler در MVP؛ Telegram bot + داشبورد؛ اجرا ابتدا paper، سپس واقعی خودکار با سقف ضرر ماهانه ۵٪ و kill-switch.
- **میزبانی هیبرید:** داده/پردازش LLM خارج، API/فرانت داخل؛ با رعایت ToS. طبق فهرست رسمی OpenAI، ایران در کشورهای مجاز نیست [S1]؛ راه‌حل پیشنهادی provider abstraction + مدل‌های open-weight خودمیزبان برای کارهای انبوه است، نه دور زدن محدودیت.
- **وضعیت تحقیق:** این نسخه Stage 0/1 + synthesis اولیه است؛ ۲۰ موضوع تحقیقی هنوز کامل نشده‌اند و در `topics/00-research-backlog.md` فهرست شده‌اند.

## تصمیم‌های کلیدی

| # | تصمیم | خلاصه دلیل |
|---|-------|------------|
| D-01 | Modular monolith + batch scheduler | تک‌نفره، کم‌بودجه؛ Kafka/K8s YAGNI است |
| D-02 | DuckDB + Parquet + SQLite/Postgres سبک | حجم اولیه روزانه/ساعتی؛ بدون cluster؛ point-in-time metadata |
| D-03 | NautilusTrader + شبیه‌ساز تهران | LGPL-3.0، فعال، event-driven؛ تهران adapter اختصاصی می‌خواهد [S3] |
| D-04 | CPCV + Deflated Sharpe + PBO + Immutable log | جلوگیری از overfitting و دستکاری نتایج |
| D-05 | Claim schema + scoring engine اولویت اول | بزرگ‌ترین تمایز نسبت به ترمینال‌ها؛ وابسته به داده و resolver |
| D-06 | LangGraph/فریمورک سنگین نه در MVP | شروع با state machine ساده؛ افزودن LangGraph هنگام نیاز واقعی [S12] |
| D-07 | LLM: provider abstraction + مدل کوچک self-host برای bulk | ایران در فهرست مجاز OpenAI نیست [S1]؛ قیمت API باید تاریخ‌دار کنترل شود [S2] |

## فهرست فایل‌ها

- [ASSUMPTIONS.md](ASSUMPTIONS.md) — فرض‌ها، ماتریس بازار × قابلیت، تنش دامنه
- [STATUS.md](STATUS.md) — وضعیت مراحل و کارهای باز
- [SOURCES.md](SOURCES.md) — منابع بررسی‌شده (تاریخ‌دار)
- [research-notes.md](research-notes.md) — یافته‌های تأییدشده و شکاف‌های تحقیقی
- [topics/00-research-backlog.md](topics/00-research-backlog.md) — T01–T20
- [architecture/options.md](architecture/options.md) — سه معماری کامل
- [architecture/topologies.md](architecture/topologies.md) — توپولوژی‌های منتخب + Mermaid
- [architecture/services.md](architecture/services.md) — سرویس‌ها، استک، API و قرارداد داده
- [architecture/decision-matrix.md](architecture/decision-matrix.md) — ماتریس تصمیم وزن‌دار
- [architecture/build-vs-buy.md](architecture/build-vs-buy.md) — Build/Buy/Adopt
- [review/critic-pass.md](review/critic-pass.md) — نقد خصمانه و اصلاحات
- [roadmap.md](roadmap.md) — فازبندی MVP → v1 → v2
- [risks.md](risks.md) — ثبت ریسک‌ها
- [conclusion.md](conclusion.md) — جمع‌بندی تصمیم‌گیرانه
- [vision/vision-profile.md](vision/vision-profile.md) — پروفایل تفکرات مالک از مصاحبه

## گام بعدی

1. سوییچ به agent اجرایی برای انتقال این پلن به `docs/plan/` ریپو `trade` و commit/push پله‌ای طبق `market-platform-planner`.
2. تکمیل Round B/C/D تحقیق برای موضوعات core (ابتدا T01, T07, T09, T10, T15, T16) پیش از قطعی‌کردن جزئیات vendor/قیمت.
3. تأیید مالک درباره تنش «همه بازارها در MVP» در برابر «تک‌نفره + <$100/ماه».
