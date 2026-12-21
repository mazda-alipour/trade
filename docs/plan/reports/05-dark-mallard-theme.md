# Stage 5 — بازطراحی تم تاریک به سبز کله‌اردکی (Mallard Green)

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **درخواست:** تم تاریک بنفش نباشد؛ سبز کله‌اردکی باشد.
- **کار انجام‌شده:**
  - پالت تاریک `web/design-tokens.css` از blue/violet به mallard green تغییر کرد:
    - brand: `#0e7d63 → #0b6b5c`؛ accent: `#35d6b0`
    - canvas: `#071410 → #0a1b16`؛ سطح‌ها/شیشه‌ها با tint سبز
    - متن‌ها: `#f0f7f4 / #c2d8d0 / #93ada5`؛ وضعیت‌ها: success `#5be3a6`، warning `#f5c24f`، danger `#ff8095`، info `#7fd8c9`
    - سایه‌ها/glow/focus ring سبز
  - بلوک `prefers-color-scheme: dark` نیز هم‌راستا شد.
  - overrideهای تم تاریک در `web/app/globals.css` (hero، nav فعال، سیگنال، جدول، ورودی، دکمه، badge، اسکرول‌بار) به سبز تغییر کرد.
  - تم روشن دست‌نخورده ماند.
- **تست/QA:**
  - کنتراست دستی: سفید روی brand1 = 5.08:1، سفید روی brand2 = 6.42:1، muted روی canvas = 7.85:1، متن ثانویه = 12.56:1 (همه ≥ 4.5).
  - `check_contrast.py --preset` → 20/20 PASS.
  - `npm run build` → موفق؛ اسکرین‌شات زنده تم تاریک (بالا و نمودار) بررسی شد؛ بدون خطای console.
- **خروجی:** commit و push روی `main`.
