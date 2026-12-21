# پرداخت آنلاین پلن‌ها + اتصال واقعی شبکه‌های اجتماعی — 2026-12-21

## پرداخت آنلاین (زرین‌پال v4)
- ماژول جدید `app/payments.py`: `ZarinpalGateway` (درخواست پرداخت `POST /pg/v4/payment/request.json` و تأیید `POST /pg/v4/payment/verify.json`) و `PaymentStore` روی SQLite (`data/payments.sqlite`, جدول `orders`).
- پیکربندی: `TRADEFORCE_ZARINPAL_MERCHANT_ID` و `TRADEFORCE_ZARINPAL_SANDBOX`. اگر merchant خالی باشد، درگاه روی سندباکس رسمی زرین‌پال (`sandbox.zarinpal.com` با merchant آزمایشی) کار می‌کند؛ برای دریافت واقعی فقط شناسه پذیرنده و `TRADEFORCE_ZARINPAL_SANDBOX=0` لازم است. هر دو متغیر به `env.example` اضافه شدند (در `.env` فعلی سندباکس فعال است).
- مبلغ پلن به تومان ثبت می‌شود و درخواست زرین‌پال به ریال (`× ۱۰`) ارسال می‌شود؛ callback: `https://tradeforce.ir/api/payments/callback`.
- مسیرها:
  - `POST /plans/{id}/checkout`: فقط پلن منتشرشده؛ پلن خود تحلیلگر قابل خرید نیست (۴۰۰)؛ خرید تکراری `already_purchased` برمی‌گرداند؛ پلن رایگان بدون درگاه فوراً فعال می‌شود؛ در خطای درگاه سفارش failed و پاسخ ۵۰۲ با پیام خطای زرین‌پال.
  - `GET /payments/callback`: لغو کاربر (`Status=NOK`) → سفارش canceled و ریدایرکت `payment=failed`؛ `Status=OK` → verify سمت سرور، ثبت `ref_id`/`card_pan`/`paid_at`، ریدایرکت `payment=success`؛ callback تکراری idempotent است و verify دوباره صدا زده نمی‌شود؛ verify ناموفق → سفارش failed و پلن قفل می‌ماند.
  - `GET /payments/orders`: مصرف‌کننده/تحلیلگر فقط سفارش‌های خودشان، ادمین همه.
- قفل محتوا: در `GET /plans` برای مصرف‌کننده، پلن پرداختیِ خریداری‌نشده `locked=true` است و `description`/`contact_url` آن تا زمان خرید حذف می‌شود؛ بعد از پرداخت متن کامل و لینک «شروع/پشتیبانی» آزاد می‌شود. فیلدهای `purchased`/`locked`/`owned` برگردانده می‌شوند.
- رخدادهای `plan_checkout_started`، `plan_checkout_failed`، `payment_canceled`، `payment_verify_failed`، `payment_verify_error`، `plan_purchased` و `payment_verified` در `ImmutableLog` ثبت می‌شوند.
- پروکسی Next (`web/app/api/[...path]/route.ts`) اصلاح شد تا ریدایرکت‌های ۳۰۲ پاسخ API را دست‌نخورده (با هدر `location`) عبور دهد؛ قبلاً `fetch` ریدایرکت را دنبال می‌کرد و صفحه HTML برمی‌گرداند.

### فرانت‌اند پرداخت
- `PlansPanel` (`web/components/WorkspacePanels.tsx`): دکمه «خرید آنلاین» برای پلن قفل‌شده، «دریافت رایگان» برای پلن رایگان، انتقال به درگاه، نمایش پیام موفقیت/لغو پس از بازگشت (`?payment=success|failed`)، نشان «خریداری‌شده» و دکمه «شروع / پشتیبانی»، کارت «خریدهای من» با وضعیت سفارش و کد پیگیری، و یادآوری حالت سندباکس. تایپ‌ها و متدهای `checkoutPlan`/`orders` در `web/lib/api.ts`.

### تست پرداخت
- تست‌های واحد/API در `tests/test_payments_social.py` با `httpx.MockTransport` (بدون تماس واقعی): درخواست/تأیید زرین‌پال، تبدیل تومان→ریال، callback لغو/موفق/تکراری/verify ناموفق، خطای درگاه، پلن رایگان، قفل و آزادسازی محتوا، محدوده سفارش‌ها، و پارس پاسخ درگاه.
- **تست زنده واقعی روی `tradeforce.ir` با سندباکس زرین‌پال و مرورگر headless**: ساخت پلن ۱۵۰٬۰۰۰ تومانی توسط تحلیلگر، ورود مصرف‌کننده، کلیک «خرید آنلاین»، انتقال به `sandbox.zarinpal.com/pg/StartPay/...` با مبلغ `1,500,000 ریال`، کلیک «پرداخت»، بازگشت به `/plans` با پیام موفقیت، نمایش متن کامل پلن + نشان «خریداری‌شده» + دکمه «شروع / پشتیبانی»، و ثبت سفارش `paid` با `ref_id=14931901` و `card_pan` ماسک‌شده. سپس داده‌های QA (کاربر/پلن/منبع/سفارش) پاک شد.

## اتصال واقعی شبکه‌های اجتماعی
- ماژول جدید `app/social.py` (`SocialService`) و گسترش جدول `sources` در `app/content.py` (مهاجرت ستون‌های `status`, `external_id`, `connected_at`, `credentials_json`, `auto_publish`) + جدول‌های `source_oauth_states` و `post_deliveries`. اعتبارنامه‌ها فقط سمت سرور ذخیره می‌شوند و هرگز در پاسخ API برنمی‌گردند.
- **تلگرام**: اتصال با توکن ربات + شناسه کانال؛ تأیید واقعی با `getMe` و `getChat` (ربات باید عضو/ادمین کانال باشد)؛ عنوان و هندل از خود کانال پر می‌شود؛ انتشار واقعی با `sendMessage` (متن تا ۴۰۹۶ کاراکتر).
- **ایکس (X)**: OAuth 2.0 با PKCE (`S256`) و scopes `tweet.read tweet.write users.read offline.access`؛ `POST /sources/{id}/connect/x/start` لینک مجوز می‌سازد، `GET /sources/oauth/x/callback` کد را با verifier تبدیل و پروفایل را از `/2/users/me` می‌خواند؛ state یک‌بارمصرف است؛ انتشار واقعی با `POST /2/tweets` (متن تا ۲۸۰ کاراکتر کوتاه می‌شود). تنظیم با `TRADEFORCE_X_CLIENT_ID` / `TRADEFORCE_X_CLIENT_SECRET` و ثبت callback `https://tradeforce.ir/api/sources/oauth/x/callback` در اپ X. بدون تنظیم کلید، endpoint با ۵۰۳ و پیام راهنما پاسخ می‌دهد و UI ورود دستی access token را پیشنهاد می‌کند.
- **اینستاگرام، یوتیوب، لینکدین**: اتصال با access token رسمی و تأیید واقعی حساب از API خودشان (`graph.facebook.com/v19.0/me`، `youtube/v3/channels`، `api.linkedin.com/v2/userinfo`)؛ به‌عنوان حساب «متصل» نمایش داده می‌شوند (انتشار خودکار متنی برای این شبکه‌ها معنا ندارد).
- **سایر (وب‌سایت/سایر)**: به‌صورت منبع لینکی نمایش داده می‌شوند؛ درخواست اتصال حساب ۴۰۰ می‌دهد.
- **انتشار خودکار**: هنگام ساخت توییت یا مقاله منتشرشده، اگر تحلیلگر منبع متصل با `auto_publish` داشته باشد، متن به‌صورت خودکار به تلگرام/ایکس ارسال می‌شود؛ نتیجه هر ارسال (sent/failed + خطا) در `post_deliveries` ذخیره و در پاسخ و فهرست نوشته‌ها برگردانده می‌شود؛ خطای یک شبکه مانع ثبت نوشته نمی‌شود. توییت‌ها/مقاله‌ها با `auto_publish` قابل روشن/خاموش‌کردن هستند (`PATCH /sources/{id}`).
- مسیرهای جدید: `POST /sources/{id}/connect`، `POST /sources/{id}/connect/x/start`، `GET /sources/oauth/x/callback`، `POST /sources/{id}/disconnect`، `PATCH /sources/{id}`؛ همه مدیریتی فقط مالک منبع یا ادمین. رخدادهای `source_connected`/`source_disconnected`/`source_connect_failed` در `ImmutableLog`.
- `/auth/config` حالا `payment_sandbox` و `x_oauth` را هم برمی‌گرداند.

### فرانت‌اند شبکه‌های اجتماعی
- `SourcesPanel` و `SourceConnectBox`: فرم اتصال درجا برای هر منبع (تلگرام: توکن ربات + chat_id؛ ایکس: دکمه OAuth یا access token؛ اینستاگرام/یوتیوب/لینکدین: access token)، چک‌باکس «ارسال خودکار توییت‌ها»، نشان «متصل»، دکمه «قطع اتصال»، پیام موفقیت/خطای بازگشت از OAuth.
- `FeedPanel`: نمایش پیام ارسال به کانال‌ها و نشان وضعیت ارسال/خطا برای هر نوشته.

### تست شبکه‌های اجتماعی
- در `tests/test_payments_social.py`: اتصال تلگرام (getMe/getChat) و مخفی‌بودن توکن، رد توکن نامعتبر، اتصال اینستاگرام، جریان کامل OAuth ایکس (ساخت URL با PKCE، یک‌بارمصرف‌بودن state، تبادل کد، دریافت پروفایل)، انتشار توییت به تلگرام + ایکس با ثبت delivery، کوتاه‌شدن متن بلند برای ایکس، خاموش‌کردن auto_publish، ثبت خطای ارسال بدون شکست نوشته، قطع اتصال، ۵۰۳ بودن OAuth ایکس بدون کلید، ۴۰۰ برای وب‌سایت، و ۴۰۳ برای مصرف‌کننده. کل pytest: **۳۸ تست موفق**.
- تست زنده روی سرور: `/api/auth/config` → `x_oauth=false` (کلید اپ X موجود نیست) و `payment_sandbox=true`؛ `POST /sources/{x}/connect/x/start` → ۵۰۳ با پیام راهنما؛ تلاش اتصال تلگرام با توکن ساختگی از سرور → ۵۰۲ «ارتباط با تلگرام برقرار نشد» (دسترسی خروجی سرور به `api.telegram.org` در این محیط برقرار نیست). UI منابع تحلیلگر (فرم اتصال تلگرام) با مرورگر بررسی شد.
- `npm run typecheck` موفق؛ build داکر `api` و `web` و دیپلوی زنده موفق؛ همه مسیرهای اصلی ۲۰۰ و health ۲۰۰.

## حساب ادمین مالک
- ایمیل حساب گوگل مالک که در تست ورود ساخته شده بود (`alipourkabeer99@gmail.com`) به `TRADEFORCE_ADMIN_EMAILS` در `.env` اضافه شد تا حساب گوگل مالک هم نقش ادمین داشته باشد (شماره `09920927912` از قبل ادمین است). در `env.example` فقط نام متغیرها هست.

## محدودیت‌ها / کارهای باقی‌مانده
- پرداخت واقعی (خارج از سندباکس) نیازمند ثبت merchant ID زرین‌پال مالک و `TRADEFORCE_ZARINPAL_SANDBOX=0` است؛ کد آماده است ولی با merchant واقعی تست نشده.
- OAuth ایکس با اپ واقعی تست نشده چون `TRADEFORCE_X_CLIENT_ID`/`SECRET` و ثبت callback در پنل X موجود نیست؛ پیاده‌سازی با MockTransport تست شده است.
- اتصال اینستاگرام/یوتیوب/لینکدین به access token کاربر وابسته است (اپ OAuth اختصاصی برای آن‌ها ساخته نشده)؛ انتشار خودکار فقط برای تلگرام و ایکس پیاده شد.
- بازپرداخت (refund) و اشتراک تمدیدی پیاده نشد.
