# اسکرول سایدبار + آواتار گوگل + وبلاگ حرفه‌ای با کامنت — 2026-12-21

## ۱) رفع مشکل اسکرول سایدبار داشبورد
- علت: `.sg-sidebar` در دسکتاپ ارتفاع ثابت `calc(100vh - 48px)` و `position: sticky` داشت ولی `overflow-y` نداشت؛ با ۱۳ آیتم ناوبری، آیتم‌های پایین (مثل مدیریت دسترسی) بیرون کادر می‌ماندند و اسکرول هم کار نمی‌کرد.
- اصلاح در `web/app/globals.css`: `overflow-y: auto`، `overscroll-behavior: contain`، `scrollbar-width: thin` برای سایدبار دسکتاپ و `overflow: visible` در حالت موبایل (≤۹۰۰px). `.sg-nav` هم `flex: 0 0 auto` گرفت تا فشرده نشود.
- تست زنده (viewport ۱۴۴۰×۷۰۰): `scrollHeight=764 > clientHeight=650`، اسکرول تا انتها کار می‌کند و آیتم «مدیریت دسترسی» قابل مشاهده است.

## ۲) نمایش عکس پروفایل گوگل
- بک‌اند از قبل `picture` گوگل را در `users.avatar` ذخیره می‌کرد و `/auth/config` آن را در `user.avatar` برمی‌گرداند؛ تست جدید `test_google_user_avatar_persisted` پر شدن avatar برای کاربر قبلی بدون عکس را هم پوشش می‌دهد.
- کامپوننت جدید `web/components/UserAvatar.tsx`: اگر `avatar` باشد تصویر دایره‌ای با `referrerPolicy="no-referrer"` (برای عبور از محدودیت hotlink گوگل) نمایش می‌دهد، وگرنه حرف اول نام را در دایره fallback.
- در هدر عمومی (`PublicShell`) و هدر داشبورد (`Dashboard`) کنار نام کاربر قرار گرفت (`.sg-user-chip` / `.sg-avatar`).

## ۳) وبلاگ حرفه‌ای + کامنت
### بک‌اند کامنت‌ها
- جدول `blog_comments` در `content.sqlite` (مهاجرت خودکار): `id, slug, user_id, author_name, author_avatar, author_role, body, created_at`.
- مسیرها در `app/api/main.py`:
  - `GET /content/blog/{slug}/comments` (عمومی، به ترتیب زمان)
  - `POST /content/blog/{slug}/comments` (نیازمند ورود؛ ۲ تا ۲۰۰۰ کاراکتر؛ نام/آواتار/نقش کاربر snapshot می‌شود)
  - `DELETE /content/blog/comments/{comment_id}` (فقط نویسنده یا ادمین؛ بقیه ۴۰۳)
  - `GET /content/blog-comments/counts` (تعداد کامنت هر مقاله)
  - `comments` به پاسخ‌های `GET /content/blog` و `GET /content/blog/{slug}` هم اضافه شد.
- کامنت‌ها روی مقاله‌های استاتیک و مقاله‌های داینامیک تحلیلگرها (اسلاگ) هر دو کار می‌کنند.

### فرانت‌اند وبلاگ
- `web/app/blog/page.tsx`: هدر hero با آمار (تعداد مقاله/دسته/دیدگاه)، فیلتر دسته‌بندی، جستجوی `?q=`, مقاله ویژه بزرگ با کاور گرادیانی، گرید بقیه مقاله‌ها با کاور/متادیتا (تاریخ، زمان مطالعه، تعداد دیدگاه)، ستون کناری چسبان (دسته‌بندی‌ها با شمارش، تازه‌ترین مقاله‌ها، CTA داشبورد). JSON-LD حفظ شد.
- `web/app/blog/[slug]/page.tsx`: مسیر صفحه (breadcrumb)، هدر مقاله با دسته/زمان مطالعه/lead/نویسنده/تاریخ/تعداد دیدگاه، بدنه article، ستون کناری با فهرست مطالب لینک‌دار، اشتراک‌گذاری/کپی لینک، درباره نویسنده، بخش کامنت‌ها و مقاله‌های مرتبط (هم‌دسته در اولویت). JSON-LD با `commentCount`.
- `web/components/ArticleTools.tsx`: نوار پیشرفت مطالعه بالای صفحه + دکمه اشتراک‌گذاری (Web Share) و کپی لینک.
- `web/components/BlogComments.tsx`: لیست دیدگاه‌ها با آواتار/نقش/تاریخ شمسی، فرم ثبت برای کاربر واردشده (با شمارنده کاراکتر)، لینک ورود برای مهمان، دکمه حذف برای نویسنده/ادمین.
- صفحه خانه (`web/app/page.tsx`) «تازه‌های وبلاگ» را از `getAllPosts()` می‌خواند تا مقاله‌های داینامیک هم بیایند.
- `web/lib/content.ts`: `getCommentCounts()` و ادغام تعداد کامنت برای مقاله‌های استاتیک/داینامیک؛ `Post.comments` اضافه شد.

### تست و QA
- تست جدید `tests/test_blog_comments.py`: منع مهمان (۴۰۱)، اعتبارسنجی طول/اسلاگ، ثبت نظر کاربر و ادمین، لیست عمومی، شمارش، حذف توسط مالک/ادمین و ۴۰۳ برای دیگران، مقاله داینامیک + شمارش، و ذخیره avatar گوگل.
- کل pytest: **۴۰ تست موفق**. `npm run typecheck` موفق؛ build و دیپلوی `api`/`web` موفق.
- تست زنده با مرورگر headless روی `tradeforce.ir`: صفحه `/blog` (hero، فیلتر، مقاله ویژه، ستون کناری)، صفحه مقاله (TOC، اشتراک‌گذاری، هدر با آواتار)، ثبت دیدگاه از UI به‌عنوان کاربر دارای آواتار و نمایش فوری آن با نقش/تاریخ/دکمه حذف، و اسکرول سایدبار داشبورد. داده‌های QA (کاربر، نشست، کامنت) پاک شد.

## فایل‌های تغییر یافته
- `app/content.py`, `app/api/main.py`
- `web/app/globals.css`, `web/components/UserAvatar.tsx`, `web/components/ArticleTools.tsx`, `web/components/BlogComments.tsx`, `web/components/PublicShell.tsx`, `web/components/Dashboard.tsx`, `web/app/blog/page.tsx`, `web/app/blog/[slug]/page.tsx`, `web/app/page.tsx`, `web/lib/content.ts`, `web/lib/posts.ts`
- `tests/test_blog_comments.py`
