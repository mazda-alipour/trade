# گزارش SEO — 2026-12-21

- `web/app/robots.ts`: خروجی `/robots.txt` با `Allow: /`، `Disallow: /api/`، `Host` و `Sitemap` روی `https://tradeforce.ir`.
- `web/app/sitemap.ts`: خروجی `/sitemap.xml` برای صفحه اصلی (`changefreq=daily`, `priority=1`).
- `web/app/layout.tsx`: `metadataBase`، canonical، description فارسی، keywords، OpenGraph (`fa_IR`) و Twitter card.
- `web/app/icon.svg`: آیکون SVG با گرادیان mallard×date.
- تست زنده: `/robots.txt` و `/sitemap.xml` و `/icon.svg` همگی 200؛ متاتگ‌های title/description/canonical/og در HTML ریشه حاضرند.

## مسیرهای مستقل برای هر تب
- داشبورد به `web/components/Dashboard.tsx` منتقل شد و هر تب صفحه مستقل با URL واقعی دارد: `/`، `/signals`، `/analysts`، `/risk`، `/journal`، `/crawler`، `/analysis`.
- `web/lib/tabs.ts` منبع واحد تب‌ها/مسیرها/توضیحات SEO؛ `web/lib/seo.ts` متادیتای هر مسیر (title، description، canonical، OpenGraph، Twitter) را می‌سازد.
- ناوبری با `next/link` و `aria-current="page"` است؛ در موبایل منو با همبرگر باز و پس از انتخاب بسته می‌شود.
- `sitemap.xml` هر ۷ مسیر را دارد؛ هر مسیر فقط پنل خودش را SSR می‌کند و title/canonical اختصاصی دارد.
- تست: typecheck/build/داکر موفق؛ همه مسیرها 200 با پنل و متای درست؛ تست CDP موبایل: باز شدن منو و ناوبری به `/crawler` با بسته شدن منو و عنوان درست.
