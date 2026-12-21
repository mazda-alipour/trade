# Stage 3 — Frontend Soft Glass + Ops/Docker

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **کار انجام‌شده:**
  - **فرانت `web/`:** Next.js 15 + React 19 + TypeScript + Tailwind v4، RTL کامل، فونت Vazirmatn با `next/font` (self-hosted، بدون درخواست خارجی در زمان اجرا).
  - **طراحی Soft Glass:** توکن‌های `design-tokens.css` (روشن/تاریک)، کارت‌های شیشه‌ای، بلاب‌های پس‌زمینه، هیرو گرادیانی، کارت‌های آماری با icon tile، badgeها، جدول، اسکلتون و انیمیشن ورود؛ پالایش تم تاریک (کانواس navy کم‌اشباع‌تر، شیشه‌های لایه‌ای، نوار فعال سایدبار، hero عمیق‌تر، اسکرول‌بار).
  - **نمودار:** کامپوننت `CandleChart` به‌صورت SVG محلی و بدون وابستگی خارجی (حذف `lightweight-charts`/برند TradingView)؛ کندل، گرید، محور تاریخ شمسی، کراس‌هِیر و tooltip شیشه‌ای؛ کاملاً آفلاین و سازگار با داده محلی/دمو.
  - **داشبورد:** سایدبار، هیرو، ۴ کارت KPI، نمودار + انتخاب نماد، کارت‌های سیگنال با evidence/invalidation، جدول تحلیلگران (hit rate/Brier/Elo)، پنل ریسک با kill-switch، ژورنال، تم روشن/تاریک با ذخیره در localStorage و بدون فلش.
  - **API proxy:** مسیر `web/app/api/[...path]/route.ts` برای forward در زمان اجرا به `API_INTERNAL_URL`.
  - **Ops:** `Dockerfile` (API)، `web/Dockerfile` (multi-stage standalone)، `docker-compose.yml` (api/web/caddy)، `ops/Caddyfile`، `ops/backup.sh`، `.env.example`، ماژول `app/bot.py` (تلگرام) و entrypoint scheduler.
- **تست/QA:**
  - `npm run build` → موفق، بدون خطای type.
  - `check_contrast.py --preset` → **20/20 PASS**.
  - بیلد و اجرای زنده API + فرانت و بررسی مرورگر: بدون خطای console؛ حالت روشن و تاریک اسکرین‌شات گرفته شد؛ نمودار SVG با داده زنده API و fallback دمو کار کرد.
  - رفع سرریز افقی نمودار در RTL با `min-width: 0` و اندازه‌گیری ResizeObserver.
  - `python3 -m pytest -q` → **24 passed**.
- **خروجی:** commit و push روی `main`.
- **باقی‌مانده:** Stage 4 (Integration QA نهایی + گزارش نهایی).
