# Conclusion — جمع‌بندی تصمیم‌گیرانه

> تاریخ: 2026-12-21.

## چه چیزی را اول بسازیم
1. **لایه داده تمیز و immutable** برای کریپتو + طلا/سکه/تتر/دلار ایران (adapter + DQ + point-in-time).
2. **Validation gate**: بک‌تست با هزینه واقعی + walk-forward/CPCV + Deflated Sharpe/PBO + trial registry + paper-trading با لاگ hash-chained.
3. **Claim schema + scoring engine**: استخراج ساختاریافته از تحلیل‌ها + Brier/Calibration/Hit/Elo + anti-gaming؛ این قلب تمایز است و باید موازی با MVP شروع شود (حتی نسخه نیمه‌دستی).
4. **ایجنت‌های تحلیلی با Explainability + Critic** و یک risk gate غیرقابل‌دورزدن؛ بدون اجرای واقعی خودکار در ابتدا.
5. **تحویل تلگرام + داشبورد سبک RTL**؛ سپس ربات‌ساز قالب‌محور و اجرای تأییدشده.

## چه چیزی را عقب بیندازیم
- عمق هم‌زمان در همه بازارها (فارکس/سهام جهانی/آپشن‌های گران) → v1/v2.
- مدل‌های deep/foundation پیش از شکست دادن baselineهای ساده.
- اجرای واقعی خودکار، marketplace، شبکه اجتماعی/copy-trading، زیرساخت microservices/lakehouse سنگین.
- داده تجاری گران در MVP.

## چه چیزی را اصلاً انجام ندهیم
- **آپشن باینری** در execution/توصیه.
- دور زدن محدودیت‌های ToS/تحریم (مثلاً استفاده از OpenAI از ایران با وجود عدم پشتیبانی [S1]).
- دادن اجازه ثبت سفارش واقعی به LLM بدون gate انسانی/ریسک.
- وب‌اسکرپینگ بدون بررسی حقوقی یا نگهداری بدون مجوز داده اجتماعی.

## چرا این پلن با ایده مالک سازگار است
- مالک ابزار خصوصی، هیبرید، تک‌نفرده با بودجه کم و اجرای تدریجی را انتخاب کرد → معماری سبک Option A و طراحی امنیتی/قانونی محافظه‌کارانه.
- مالک «همه بازارها» را خواست → معماری market-agnostic و fازبندی عمق، نه حذف بازارها.
- ایده‌های ۱ (اعتبارسنجی)، ۴ (سیستم فیدبک/تحلیلگران) و ۵ (sentiment) در مرکز MVP قرار گرفتند.

## منابع کلیدی برای شروع مطالعه
- [S1] محدودیت کشورهای OpenAI — https://platform.openai.com/docs/supported-countries
- [S2] قیمت‌گذاری OpenAI — https://platform.openai.com/docs/pricing
- [S3] NautilusTrader — https://github.com/nautechsystems/nautilus_trader
- [S13] SEC EDGAR API — https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- [S16] CFTC COT — https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- [S17] FRED API — https://fred.stlouisfed.org/docs/api/fred/
- [S14] pytse-client — https://github.com/Glyphack/pytse-client
- [S15] ParsBERT — https://github.com/hooshvare/parsbert

## نامعلوم‌های مهم (نیازمند تحقیق قبل از تصمیم نهایی)
- قیمت/دسترسی/پایداری داده بازار ایران و API کارگزاری‌ها.
- provider قانونی و مقرون‌به‌صرفه LLM برای کاربر ایران.
- وضعیت حقوقی سیگنال/ربات و باینری آپشن در ایران/حوزه‌های بین‌المللی.
- کارایی واقعی روش‌های regime/ML/LLM در بازارهای هدف بعد از هزینه.
- مرزهای ToS برای آرشیو تلگرام/X/یوتیوب.

## گام بعدی اجرایی
- سوییچ به agent اجرایی (Build) برای انتقال به ریپو `trade`، ساخت branch و commit/push پله‌ای.
- چرخه دوم مصاحبه کوتاه: تصمیم نهایی درباره تنش «همه بازارها در MVP» و اولویت UI/داده.
- rotate کلید SSH که در چت ارسال شد.
