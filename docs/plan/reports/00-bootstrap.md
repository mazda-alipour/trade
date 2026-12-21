# Stage 0 — Bootstrap report

- **تاریخ:** 2026-12-21
- **وضعیت:** PASS
- **کار انجام‌شده:**
  - انتقال پلن از `/root/.opencode/plan` به `docs/plan/` ریپوی `trade`.
  - افزودن `.gitignore` (جلوگیری از commit شدن `.env`، کلیدها، داده، `node_modules`، `.next`).
  - تنظیم git identity و SSH deploy key برای push.
  - ساختار گزارش‌های مرحله‌ای در `docs/plan/reports/`.
- **تست/QA:**
  - `git status` بررسی شد؛ هیچ secret یا فایل ناخواسته‌ای stage نشد.
  - اتصال remote با `git ls-remote` تأیید شد.
- **خروجی:** commit اولیه روی شاخه `main` و push به `origin/main`.
- **باقی‌مانده:** پیاده‌سازی مراحل ۱ تا ۴ طبق `roadmap.md`.
