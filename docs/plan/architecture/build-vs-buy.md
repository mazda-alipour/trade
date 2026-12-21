# Build vs Buy vs Adopt

> قیمت‌ها/لایسنس‌ها فقط جایی ذکر شده که از منبع تأییدشده آمده؛ بقیه «نیاز به بررسی» است. تاریخ: 2026-12-21.

| Component | تصمیم | گزینه/لایسنس | یادداشت |
|-----------|-------|---------------|---------|
| Ingestion کریپتو | Adopt | CCXT / Nautilus adapters (Binance/Bybit/OKX/Deribit) [S3] | API رسمی؛ کلید read-only/trade-only |
| Ingestion بورس تهران | Build روی داده عمومی | pytse-client (GPL-3.0) [S14] به‌عنوان مرجع/موقت | ریسک تغییر endpoint؛ adapter مستقل + کش + DQ؛ داده Codal/TSETMC باید بررسی حقوقی شود |
| Ingestion طلا/سکه/دلار/تتر | Build/Adopt | منابع غیررسمی (tgju/bonbast/صرافی) | نیاز به cross-source reconciliation و قوانین حباب سکه در T15 |
| Ingestion شبکه‌های اجتماعی/تحلیل‌ها | Adopt (دارایی موجود مالک) | سرویس استخراج API چندپلتفرمی مالک | قرارداد schema، retry، snapshot خام، ثبت منبع/زمان، بررسی ToS هر پلتفرم؛ از بازنویسی دوباره خودداری شود |
| Macro/COT/EDGAR | Adopt | FRED API [S17]، CFTC COT [S16]، SEC EDGAR API [S13] | رایگان/عمومی؛ ثبت vintage برای point-in-time |
| ذخیره‌سازی تحلیلی | Adopt | DuckDB + Parquet | بدون هزینه لایسنس؛ embedding در Python |
| Metadata/claims/log | Adopt | SQLite یا Postgres | سبک؛ backup منظم |
| Indicators | Adopt/Build | TA-Lib/pandas-ta یا پیاده‌سازی تست‌شده | باید صحت با مرجع تست شود؛ T04 |
| Backtest کریپتو/آپشن/فارکس | Adopt | NautilusTrader (LGPL-3.0) [S3] | نسخه pin شود؛ v2 RC؛ خروجی بک‌تست deterministic |
| Backtest تهران | Build | شبیه‌ساز اختصاصی صف/حدنوسان/کارمزد | مزیت رقابتی/ضرورت واقع‌بینی؛ T07/T15 |
| Fast research (اختیاری) | Adopt مشروط | vectorbt (لایسنس NOASSERTION) [S4] | فقط بعد از بررسی لایسنس |
| Bot execution کریپتو | Adopt | Nautilus adapters یا Freqtrade (GPL-3.0) [S6] | یکی انتخاب شود؛ Freqtrade ساده‌تر برای کریپتو، Nautilus هم‌پوشانی کمتر |
| Claim extraction | Build + LLM | LLM provider abstraction + schema + human QA | دقت/هزینه نیاز به eval (T09) |
| Sentiment | Adopt+Fine-tune | ParsBERT (Apache-2.0، 2023) [S15] + مدل‌های جدیدتر/LLM | مدل فارسی مالی تازه لازم است؛ T08 |
| Agent orchestration | Build سبک؛ Adopt در آینده | Python → LangGraph (MIT) [S11] | CrewAI (MIT) [S12] جایگزین در صورت نیاز به نقش‌محوری |
| Risk engine | Build | قوانین deterministic خودنوشته | نباید LLM بتواند override کند |
| Backend API | Adopt | FastAPI (Python) | مطابق تصمیم دور ۵؛ OpenAPI خودکار |
| Dashboard/UI | Adopt | Next.js/React + Tailwind + shadcn/ui + نمودار شمعی SVG محلی (بدون TradingView/lightweight-charts، کاملاً آفلاین) (RTL) + Telegram bot | مطابق تصمیم دور ۵؛ هر دو کانال از ابتدا؛ نمودار SVG محلی برای کار آفلاین |
| Deployment | Adopt | Docker Compose روی VPS هیبرید + Caddy | ساده/ارزان؛ مطابق تصمیم دور ۵ |
| Scheduler | Adopt | cron/APScheduler | مطابق تصمیم دور ۵؛ Dagster/LangGraph فقط در صورت نیاز واقعی |
| Auth/secrets | Adopt | env + secret manager سبک؛ کلیدها رمزنگاری‌شده | ابزار private؛ بدون auth پیچیده |
| Observability | Adopt | structured logs + metrics ساده (Prometheus/Grafana در صورت نیاز) | هشدار شکست ingestion حیاتی است |
| Reference/benchmark | Adopt (کد) | Qlib (MIT) [S7]، FinRL (MIT) [S8]، FinGPT (MIT) [S9]، FinRobot (Apache-2.0) [S10]، OpenBB (لایسنس نامشخص) [S18] | برای الگو/مقایسه، نه وابستگی محصول |

## هزینه ماهانه اولیه (برآورد اولیه — نیاز به بررسی قیمت رسمی)
- VPS خارج + فرانت سبک داخل: ~$10–25
- دامنه/TLS/Backup: ~$2–5
- LLM/GPU: ~$10–40 (بستگی به provider/مدل و حجم؛ قیمت‌ها تاریخ‌دار [S2])
- داده تجاری: $0 در MVP (فقط منابع آزاد/غیررسمی)؛ در v1 در صورت ضرورت بررسی شود
- **جمع تقریبی:** $25–70/ماه، زیر سقف $100 (با ریسک افزایش در صورت استفاده سنگین LLM/داده).

**License cautions:** GPL-3.0 (pytse-client، Freqtrade، backtrader) برای استفاده خصوصی/داخلی معمولاً مسئله‌ای نیست، اما توزیع/ترکیب کد باید بررسی حقوقی شود. LGPL-3.0 ناتیلوس نیازمند رعایت شرایط کتابخانه است [S3].
