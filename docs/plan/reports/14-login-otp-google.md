# گزارش ورود با شماره موبایل و گوگل — 2026-12-21

## بک‌اند
- `app/auth.py`: سرویس `AuthService` روی SQLite (`data/auth.sqlite`): جدول‌های `users`، `otp_codes`، `sessions`، `login_codes`، `oauth_states`. توکن نشست تصادفی ۳۲ بایتی است و فقط هش SHA-256 آن ذخیره می‌شود.
- ورود با شماره: نرمال‌سازی شماره ایران (`09xxxxxxxxx`)، OTP شش‌رقمی با HMAC، انقضای ۱۲۰ ثانیه، ارسال مجدد ۹۰ ثانیه، حداکثر ۵ تلاش. ارسال پیامک با الگوی FarazSMS (کلیدها و الگوی `nimkaat_deploy`، متغیر `cod`، endpoint `POST /ws/v1/sms/pattern`). سرویس پیامک بدون کلید جدید و با همان پنل فعال است.
- ورود با گوگل: استفاده از همان OAuth Client متعلق به `nimkaat_deploy`. چون Google فقط `https://nimkaat.com/auth/google/callback` را برای این Client ثبت‌شده می‌پذیرد، درخواست با همان `redirect_uri` شروع می‌شود و در nginx مشترک، callbackهایی که `state` آن‌ها با `tf.` شروع شود به `https://tradeforce.ir/auth/google/callback` منتقل می‌شوند؛ سایر callbackهای نیمکت بدون تغییر به فرانت نیمکت می‌روند. تبادل کد با `client_secret` و همان `redirect_uri` در بک‌اند TradeForce انجام می‌شود؛ `state` یک‌بارمصرف و ۱۰ دقیقه‌ای است و بعد از ورود، کد یک‌بارمصرف ۱۲۰ ثانیه‌ای به نشست تبدیل می‌شود.
- مسیرهای API: `GET /auth/config`، `GET /auth/me`، `POST /auth/otp/request`، `POST /auth/otp/verify`، `GET /auth/google/url`، `POST /auth/google/exchange`، `POST /auth/logout`.
- وابستگی `auth` حالا هم توکن ثابت `TRADEFORCE_API_TOKEN` و هم توکن نشست کاربر را می‌پذیرد؛ توکن‌های نامعتبر ۴۰۱ می‌گیرند.
- متغیرهای جدید در `env.example` (بدون مقدار واقعی): `AUTH_SECRET`، `PUBLIC_APP_URL`، `GOOGLE_*`، `FARAZSMS_*`، `TRADEFORCE_ALLOWED_PHONES`، `TRADEFORCE_ALLOWED_EMAILS` و تنظیمات OTP/نشست. مقادیر واقعی فقط در `.env` سرور (gitignored).
- تست: `tests/test_auth.py` شامل جریان کامل OTP، رد کد اشتباه، توکن نشست روی مسیر محافظت‌شده، خروج، جریان گوگل با mock و جلوگیری از استفاده مجدد state؛ کل pytest: ۳۶ تست موفق.

## فرانت‌اند
- `/login` (کامپوننت `LoginForm`): ورود دومرحله‌ای شماره → کد تایید با شمارش معکوس پیام، دکمه «ورود با گوگل» (فقط وقتی سرور فعال کرده)، پیام‌های خطای فارسی، `next` امن برای بازگشت به مقصد.
- `/auth/google/callback`: تبادل `code`/`state`، ذخیره نشست و هدایت به مسیر مقصد.
- نشست در `tf-api-token` و کاربر در `tf-auth-user` نگه داشته می‌شود؛ هدر عمومی و داشبورد نام کاربر و دکمه «خروج» را نشان می‌دهند. در داشبورد، حالت بدون احراز هویت دکمه «ورود با شماره یا گوگل» را کنار ورودی توکن API نشان می‌دهد.
- استایل `.sg-auth*` و چیپ کاربر در `globals.css` با توکن‌های Soft Glass؛ اسکرین‌شات دسکتاپ/موبایل صفحه ورود بررسی شد. هر دو صفحه `noindex` هستند.

## تست زنده
- `GET http://tradeforce.ir/api/auth/config` → `phone_enabled=true, google_enabled=true`.
- `/login` و `/auth/google/callback` → ۲۰۰.
- رله nginx: `https://nimkaat.com/auth/google/callback?code=xyz&state=tf.abc` → ۳۰۲ به `https://tradeforce.ir/auth/google/callback?...`؛ callback عادی نیمکت → ۲۰۰.
- URL گوگل: `redirect_uri=https://nimkaat.com/auth/google/callback`، `state` با پیشوند `tf.`؛ صفحه Google بدون `redirect_uri_mismatch`.
- اعتبارسنجی OTP: شماره نامعتبر ۴۲۲، کد ناموجود ۴۰۰؛ کلید و الگوی FarazSMS با `account/balance` و `patterns/{code}` تایید شد (متغیر `cod`).
- build و deploy هر دو سرویس `api` و `web` موفق؛ سرویس `api` سالم.

## نکته امنیتی
- `TRADEFORCE_ALLOWED_PHONES` و `TRADEFORCE_ALLOWED_EMAILS` عمداً خالی‌اند تا مالک بتواند اولین ورود را انجام دهد؛ با خالی بودن، هر کاربر تاییدشده‌ای می‌تواند وارد شود. برای خصوصی ماندن ابزار، بعد از اولین ورود شناسه مالک را در `.env` قرار دهید و سرویس را ری‌استارت کنید.
- پچ رله در `/root/nimkaat_deploy/config/nginx/nimkaat.conf` (بکاپ: `nimkaat.conf.bak-tf`) اعمال شد و در صورت دیپلوی مجدد نیمکت باید حفظ شود.
