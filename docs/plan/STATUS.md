# Plan status

Last updated: 2026-12-21 · Branch: `main` · Phase: Implementation started (Stage 0 bootstrap انجام شد)

## Implementation stages
| Stage | عنوان | وضعیت | تاریخ | گزارش |
|-------|-------|-------|-------|-------|
| 0 | Bootstrap + انتقال پلن | done | 2026-12-21 | [reports/00-bootstrap.md](reports/00-bootstrap.md) |
| 1 | Phase 0: لایه داده + DQ | done | 2026-12-21 | [reports/01-data-layer.md](reports/01-data-layer.md) |
| 2 | Phase 1: اعتبارسنجی + claim scoring + agents + API | done | 2026-12-21 | [reports/02-backend-core.md](reports/02-backend-core.md) |
| 3 | Frontend soft-glass + ops/Docker | done | 2026-12-21 | [reports/03-frontend-ops.md](reports/03-frontend-ops.md) |
| 4 | Integration QA نهایی | done | 2026-12-21 | [reports/04-integration-qa.md](reports/04-integration-qa.md) |
| 5 | تم تاریک سبز کله‌اردکی (Mallard) | done | 2026-12-21 | [reports/05-dark-mallard-theme.md](reports/05-dark-mallard-theme.md) |
| 6 | ترکیب سبز کله‌اردکی × خرمایی | done | 2026-12-21 | [reports/06-dark-mallard-date.md](reports/06-dark-mallard-date.md) |
| 7 | مدیریت داده کرالر + مدیر تسک‌های تحلیل | done | 2026-12-21 | [reports/07-crawler-analysis.md](reports/07-crawler-analysis.md) |
| 8 | بسته‌بندی Ops + برنامه مدرن‌سازی | done | 2026-12-21 | [reports/08-ops-packaging-plan.md](reports/08-ops-packaging-plan.md) |

| ID | Topic | State | Date | Queries | Sources | Outcome |
|----|-------|-------|------|---------|---------|---------|
| Stage 0 | Bootstrap | partial | 2026-12-21 | — | — | ریپو `trade` خالی است؛ به‌دلیل Plan mode فایل‌ها در `/root/.opencode/plan` نوشته شدند؛ commit/push نشده |
| Stage 1 | Scope | done | 2026-12-21 | 5 سؤال مصاحبه | — | پروفایل تفکرات و ASSUMPTIONS ثبت شد؛ تنش «همه بازارها vs بودجه» باز است |
| T01 | Market coverage | partial | 2026-12-21 | websearch 403؛ webfetch چند منبع | S1,S3,S14,S13,S16,S17 | فقط فهرست اولیه؛ ماتریس فرضی است |
| T02 | Data infra | todo | — | — | — | پیشنهاد اولیه DuckDB+Parquet |
| T03 | Alt/on-chain/macro | partial | 2026-12-21 | — | S16,S17 | FRED API و CFTC COT تأیید شدند؛ بقیه backlog |
| T04 | Technical engine | todo | — | — | — | — |
| T05 | Fundamental engine | partial | 2026-12-21 | — | S13 | SEC EDGAR API رایگان و بدون کلید تأیید شد |
| T06 | Quant/ML/regime | todo | — | — | — | — |
| T07 | Validation | partial | 2026-12-21 | — | S3,S4,S5,S6 | Nautilus فعال/LGPL؛ backtrader کهنه/GPL؛ vectorbt نیاز بررسی لایسنس |
| T08 | News/social sentiment | partial | 2026-12-21 | — | S15 | ParsBERT موجود ولی آخرین فعالیت ۲۰۲۳؛ نیاز مدل/داده جدیدتر |
| T09 | Claim extraction/scoring | todo | — | — | — | طراحی اولیه در معماری؛ تحقیق prior art انجام نشده |
| T10 | Feedback/learning | todo | — | — | — | — |
| T11 | Agentic architecture | partial | 2026-12-21 | — | S8..S13 | LangGraph/CrewAI فعال؛ MVP با state machine ساده |
| T12 | Bot builder/execution | partial | 2026-12-21 | — | S3,S5,S6 | Freqtrade فعال/GPL؛ Nautilus گزینه اصلی |
| T13 | Risk/portfolio | todo | — | — | — | — |
| T14 | Options/binary | todo | — | — | — | سیاست پیشنهادی: عدم execution باینری |
| T15 | Iran specifics | partial | 2026-12-21 | — | S14,S15 | pytse-client (GPL-3.0) و ParsBERT یافت شد؛ دسترسی/حقوقی باز |
| T16 | Platform engineering | partial | 2026-12-21 | — | S1,S2 | محدودیت OpenAI برای ایران و قیمت‌گذاری تأیید شد |
| T17 | Legal/compliance | todo | — | — | — | نیاز به منابع رسمی SEO/ESMA/FCA؛ فقط پرچم‌گذاری شد |
| T18 | Competitive landscape | partial | 2026-12-21 | — | S7,S8,S9,S10,S18 | OpenBB/FinGPT/FinRobot/Qlib فعال؛ White space: scoring فارسی |
| T19 | Product/UX | todo | — | — | — | UX اولیه در معماری |
| T20 | Evaluation/KPIs/cost | partial | 2026-12-21 | — | S2 | مدل هزینه اولیه؛ نیاز به قیمت‌های تاریخ‌دار بیشتر |

## Stages
- [x] 0 Bootstrap (فقط draft در Plan path؛ commit/push نشده)
- [x] 1 Scope (پاسخ‌های مالک + ASSUMPTIONS)
- [ ] 2 Topics (0/20 کامل؛ 10 مورد partial)
- [~] 3 Synthesis (نسخه اولیه نوشته شد)
- [x] 4 Critic (نسخه اولیه)
- [~] 5 Finalize (roadmap/risks/conclusion اولیه)

## Open threads
- تنش A2/A4: همه بازارها در MVP؟ نیاز به تصمیم مالک یا پذیرش فازبندی.
- LLM provider: Iran در فهرست مجاز OpenAI نیست [S1]؛ provider قانونی/self-host باید انتخاب و تست شود.
- T07: لایسنس دقیق vectorbt (NOASSERTION در GitHub API) و جایگزین‌های CPCV/DSR باید بررسی شود.
- T15/T17: وضعیت رسمی API کارگزاری‌ها، دستورالعمل معاملات الگوریتمی و مجوز سیگنال‌دهی باید از منابع رسمی تأیید شود.
- T08: مدل sentiment فارسی جدیدتر از ParsBERT (2023) لازم است؛ ToS تلگرام/X باید بررسی شود.
- T09: prior art و روش‌های ضد‌بازی (deletion/copy detection، calibration) تحقیق کامل نشده.
- امنیت: کلید خصوصی در چت ارسال شده؛ باید rotate شود و هرگز داخل ریپو/پلن قرار نگیرد.

## Deployment
- [x] 9 استقرار دامنه: `tradeforce.ir` / `app` → web، `api` → API، `www` ریدایرکت؛ TLS با Let's Encrypt و edge nginx مشترک؛ `worker` فقط داخلی. گزارش: `docs/plan/reports/09-deploy-domain-qa.md`.

## UI
- [x] 10 تب‌های مستقل هدر و منوی همبرگری موبایل؛ گزارش: `docs/plan/reports/10-ui-tabs-mobile-nav.md`.

## QA
- [x] 11 QA عملکردی نهایی (pytest/typecheck/contrast/live/API/crawler)؛ گزارش: `docs/plan/reports/11-qa-functional-final.md`.

## SEO
- [x] 12 robots.txt، sitemap.xml، متادیتای OpenGraph/canonical و آیکون؛ گزارش: `docs/plan/reports/12-seo.md`.

## Home & Blog
- [x] 13 صفحه خانه عمومی، وبلاگ با ۴ مقاله و مسیرهای SEO هر مقاله؛ گزارش: `docs/plan/reports/13-home-blog.md`.

## Login (phone OTP + Google)
- [x] 14 ورود با شماره موبایل (FarazSMS) و گوگل OAuth، صفحه `/login`، callback، نشست کاربر و خروج؛ گزارش: `docs/plan/reports/14-login-otp-google.md`.

## Roles & analyst workspace
- [x] 15 سه نقش مصرف‌کننده/تحلیلگر/ادمین، کنترل دسترسی هر بخش، پلن‌ها، توییت و وبلاگ داینامیک، منابع تحلیل، داده ورودی و مدیریت کاربران؛ گزارش: `docs/plan/reports/15-roles-modes.md`.

## Payments & social connections
- [x] 16 پرداخت آنلاین پلن‌ها با زرین‌پال v4 (سندباکس فعال تا ثبت merchant)، قفل/آزادسازی محتوا، سفارش‌ها و callback idempotent؛ اتصال واقعی تلگرام (ربات)، OAuth 2.0 PKCE ایکس و تأیید توکن اینستاگرام/یوتیوب/لینکدین + انتشار خودکار توییت/مقاله به کانال‌های متصل؛ گزارش: `docs/plan/reports/16-payments-social.md`.

## Blog, comments, avatar & scroll fix
- [x] 17 رفع اسکرول سایدبار، نمایش آواتار گوگل در هدر عمومی/داشبورد، وبلاگ حرفه‌ای (مقاله ویژه، فیلتر/جستجو، ستون کناری، TOC، نوار پیشرفت مطالعه، اشتراک‌گذاری) و کامنت با احراز هویت و حذف توسط مالک/ادمین؛ گزارش: `docs/plan/reports/17-blog-comments-avatar-scroll.md`.

## Blog covers
- [x] 18 تصاویر کاور محلی SVG برای مقاله‌های وبلاگ، فیلد `cover_url` برای مقاله‌های داینامیک با اعتبارسنجی، نمایش کاور در لیست/مقاله ویژه/صفحه مقاله/مقاله‌های مرتبط/خانه و کپی `public` در Docker؛ گزارش: `docs/plan/reports/18-blog-covers.md`.

## Admin settings panel
- [x] 19 پنل تنظیمات برنامه در `/settings` با ذخیره در SQLite و اعمال بدون ری‌استارت (پیامک، زرین‌پال، گوگل، ایکس، LLM)، فقط ادمین قابل ویرایش، عدم افشای مقادیر محرمانه؛ گزارش: `docs/plan/reports/19-settings-panel.md`.

## Unpushed commits
- تا استیج ۹ روی `main` commit و push شده‌اند (آخرین وضعیت با `git status` و `git log origin/main..HEAD` بررسی شود).

## Notes for next session / agent اجرایی
- قرارداد سرویس‌های آینده کرالر/تحلیل در `docs/plan/architecture/crawler-analysis-gateway.md` است؛ با دریافت API واقعی فقط `CRAWLER_API_URL`/`CRAWLER_API_KEY` و در صورت نیاز adapter تنظیم شود.
- گلوگاه‌های بعدی: dedupe/idempotency رکورد، auto-resume استریم، سرویس تحلیل مستقل با صف/shard برای ۱۰۰M، LLM data mapper طبق `docs/plans/modernization-plan-2026-12-21.md`.
- کلید SSH ارسال‌شده در چت باید rotate شود و هرگز داخل ریپو نیاید.
