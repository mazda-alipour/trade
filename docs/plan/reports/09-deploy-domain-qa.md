# گزارش استقرار دامنه و QA — 2026-12-21

## دامنه و TLS
- Zone: `tradeforce.ir` (Cloudflare ID `909d6b45e10d6d2bc5a1832bdaa3fa8d`)؛ رکوردهای `A` proxied به `94.184.11.133` برای `tradeforce.ir`، `www`، `app`، `api`.
- تنظیمات Zone: `ssl=full`، `always_use_https=on`، `min_tls_version=1.2`.
- گواهی: Let's Encrypt webroot برای ۴ نام (`tradeforce.ir`، `www.tradeforce.ir`، `app.tradeforce.ir`، `api.tradeforce.ir`)؛ اعتبار تا 2027-03-21. hook تمدید: `ops/renew-cert.sh` (نصب در `letsencrypt/renewal-hooks/deploy/`).
- Edge: کانفیگ `ops/nginx-tradeforce.conf` به کانتینر مشترک `nimkaat-suite-nginx-1` متصل شد؛ mount دائمی در `/root/nimkaat_deploy/docker-compose.override.yml` برای `ops/nginx-tradeforce.conf` و `/root/tradeforce/certs`. پورت 80/443 سرویس‌های موجود دست‌نخورده ماند.

## نقشه سرویس‌ها روی ساب‌دامین‌ها
| دامنه | سرویس | مسیر |
|---|---|---|
| `tradeforce.ir` / `app.tradeforce.ir` | `web` (Next.js) | `172.18.0.1:3010` |
| `www.tradeforce.ir` | ریدایرکت 301 به `tradeforce.ir` | — |
| `api.tradeforce.ir` | `api` (FastAPI) | `172.18.0.1:8010` |
| `worker` | `python -m app.jobs.scheduler` | فقط شبکه داخلی Compose (بدون ورودی عمومی) |

## استقرار
- فایل `docker-compose.prod.yml` با imageهای آینه‌ای (`docker.arvancloud.ir`)، volume `tf_data`، healthcheck، rotation لاگ و پورت‌های bind روی `172.18.0.1`.
- `Dockerfile` و `web/Dockerfile` دارای `ARG` برای image پایه.
- `.env` سرور: `DOMAIN=tradeforce.ir`، `TRADEFORCE_API_TOKEN` تصادفی ۴۸ کاراکتری (۶۰۰)، `CRAWLER_SIMULATE=1`، `TRADEFORCE_ANALYSIS_IN_API=0`؛ `.env` در git ignore است.

## QA
- `pytest -q`: 31 passed.
- `npm run typecheck`: موفق؛ build قبلی compose موفق.
- `docker compose -f docker-compose.prod.yml config -q`: موفق؛ `bash -n ctl scripts/*.sh`: موفق.
- HTTPS: `tradeforce.ir` 200، `app.tradeforce.ir` 200، `www` 301، `api.tradeforce.ir/health` 200 با issuer Let's Encrypt.
- Auth API: بدون توکن 401، با توکن 200.
- Passive sync (`telegram-channels`): 5 رکورد؛ webhook (`social-x/x-posts`): 1 رکورد با hash.
- Active stream `BTCUSDT`: tick دریافتی، stop → `idle`.
- Task lifecycle 100M: start→running (progress/precision)، pause، resume، cancel، delete.
- `log/verify`: `valid=true`، 24 entry.
- Proxy وب: `https://app.tradeforce.ir/api/crawler/status` پاسخ 200 همگام با API.
- رندر مرورگر: `google-chrome --headless` صفحه را با عنوان TradeForce، بخش‌های «مدیریت داده کرالر» و «تسک‌های تحلیل» رندر کرد؛ اسکرین‌شات در `/tmp/opencode/tradeforce2.png`.
- توجه: DNS resolver محلی میزبان گاهی `tradeforce.ir` را resolve نمی‌کند؛ resolverهای عمومی و Cloudflare درست پاسخ می‌دهند (zone status همچنان `pending` است اما رکوردها serve می‌شوند).

## بدهی/نکات
- IP پل داکر `172.18.0.1` در کانفیگ nginx و compose هاردکد است؛ در تغییر شبکه باید به‌روزرسانی شود.
- رکوردهای DNS فعلاً از طریق API با توکن erpforce مدیریت شدند؛ در صورت چرخش توکن باید دسترسی Zone `tradeforce.ir` حفظ شود.
- `caddy` در compose اصلی برای استقرار مستقیم/تک‌سروری باقی ماند؛ در این سرور edge مشترک nginx استفاده شد.

## به‌روزرسانی دسترسی بدون اجبار SSL
- به درخواست مالک، رکوردهای DNS به حالت DNS-only (`proxied=false`) تغییر کردند و تنظیمات `ssl=off`، `always_use_https=off`، `automatic_https_rewrites=off` شد.
- در `ops/nginx-tradeforce.conf` بلوک‌های پورت 80 مستقیماً به سرویس‌ها proxy می‌کنند؛ `www` به `http://tradeforce.ir` ریدایرکت می‌شود. HTTPS با گواهی Let's Encrypt همچنان فعال است اما اجباری نیست.
- تست: `http://tradeforce.ir` و `http://app.tradeforce.ir` → 200، `http://api.tradeforce.ir/health` → 200، نسخه HTTPS هم 200.
