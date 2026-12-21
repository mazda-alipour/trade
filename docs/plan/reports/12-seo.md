# گزارش SEO — 2026-12-21

- `web/app/robots.ts`: خروجی `/robots.txt` با `Allow: /`، `Disallow: /api/`، `Host` و `Sitemap` روی `https://tradeforce.ir`.
- `web/app/sitemap.ts`: خروجی `/sitemap.xml` برای صفحه اصلی (`changefreq=daily`, `priority=1`).
- `web/app/layout.tsx`: `metadataBase`، canonical، description فارسی، keywords، OpenGraph (`fa_IR`) و Twitter card.
- `web/app/icon.svg`: آیکون SVG با گرادیان mallard×date.
- تست زنده: `/robots.txt` و `/sitemap.xml` و `/icon.svg` همگی 200؛ متاتگ‌های title/description/canonical/og در HTML ریشه حاضرند.
