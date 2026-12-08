# راه‌اندازی Lara روی VPS

آخرین به‌روزرسانی: 2026-12-07

وردپرس فروشگاه لارا روی VPS با Docker Compose اجرا می‌شود و از طریق Nginx Proxy Manager روی `https://new.larastores.ir` در دسترس است. این سند مراحل راه‌اندازی، تنظیمات لازم و مشکلاتی را که در مسیر پیش آمد ثبت می‌کند.

## ساختار کلی

```
اینترنت ──► Nginx Proxy Manager (80 / 443، SSL)
                 │  شبکه‌ی داخلی Compose
                 ├──► wordpress:80      (Apache + PHP 8.3 + ionCube)
                 │        └──► mysql:3306
                 └──► lara_webhook:8001 (در صورت نیاز)
                          ├──► mysql:3306
                          └──► rabbitmq:5672 ◄── lara_worker
```

| مورد | مقدار |
| --- | --- |
| سرور | `94.184.20.235`، کاربر `deploy`، SSH روی پورت `2222` (و `22`)، دسترسی با `ssh lara-vps` |
| مسیر پروژه | `/srv/lara` (ریپوی `danialhedaiat/Lara` با submoduleهای `lara_wordpress` و `Lara_webhook`) |
| فایل تنظیمات | `/srv/lara/Lara_webhook/.env` (در git نیست؛ مخصوص همین سرور) |
| اجرای Compose | `docker compose --env-file Lara_webhook/.env ...` از داخل `/srv/lara` |
| Image‌ها | از mirror `docker.abrha.net` (Docker Hub از ایران 403 می‌دهد) |

## پورت‌ها

| سرویس | پورت روی سرور | از اینترنت باز است؟ |
| --- | --- | --- |
| Nginx Proxy Manager | `80`، `443` | بله (ورودی اصلی سایت) |
| پنل Nginx Proxy Manager | `81` | بله (موقت؛ باید محدود شود) |
| WordPress | `127.0.0.1:8080` | نه |
| MySQL | `3307` | بله (باید بسته شود) |
| RabbitMQ / API | `127.0.0.1:5673`، `127.0.0.1:15673`، `127.0.0.1:8001` | نه |

### چرا ufw برای پورت‌های Docker کافی نیست

Docker برای هر پورتی که publish می‌شود، خودش قانون iptables می‌سازد و این قانون‌ها **قبل از** قانون‌های ufw بررسی می‌شوند. یعنی اگر در compose بنویسیم `"8080:80"` (که یعنی `0.0.0.0:8080`)، حتی با `ufw deny 8080` پورت از اینترنت باز می‌ماند.

دو راه برای بستن واقعی پورت هست:

1. **bind روی `127.0.0.1`** در compose، مثل `"127.0.0.1:8080:80"`. پورت فقط از داخل خود سرور در دسترس است. سرویس‌های دیگر Compose (مثل Nginx Proxy Manager) از طریق شبکه‌ی داخلی Docker و با اسم سرویس (`wordpress:80`) وصل می‌شوند و به این پورت نیازی ندارند. این همان کاری است که برای WordPress انجام شد.
2. **قانون در زنجیره‌ی `DOCKER-USER`** در iptables (یا ابزار `ufw-docker`). وقتی لازم است پورت برای چند IP خاص باز باشد، این راه به‌کار می‌آید.

برای دسترسی مستقیم به WordPress روی سرور (بدون پروکسی)، از تونل SSH استفاده کن:

```
ssh -L 8080:127.0.0.1:8080 lara-vps
```

و بعد `http://localhost:8080` را در مرورگر باز کن.

## مراحل راه‌اندازی

1. **کد:** روی سرور `git pull` و `git submodule update --init lara_wordpress Lara_webhook`.
2. **فایل `.env`:** در `Lara_webhook/.env` مقدارهای `DB_NAME`، `DB_USER`، `DB_PASSWORD`، `MYSQL_ROOT_PASSWORD`، `RABBITMQ_*`، `LARA_COUPON_TOKEN`، `WP_HOME` و `WP_SITEURL` را بگذار. هیچ‌کدام از این مقدارها نباید وارد git شوند.
3. **دیتابیس:** dump دیتابیس را در کانتینر `mysql` import کن. کلاینت mysql داخل کانتینر به‌طور پیش‌فرض با `utf8mb4` کار می‌کند (تنظیم entrypoint سرویس `mysql`)، پس متن فارسی سالم می‌ماند.
4. **فایل‌های آپلود:** در volume `lara_wordpress_uploads` قرار می‌گیرند (جدا از image).
5. **Build و اجرا:** `docker compose --env-file Lara_webhook/.env up -d --build`. اگر کد وردپرس عوض شده، برای تازه شدن volume ناشناس `/var/www/html` از `--force-recreate --renew-anon-volumes` برای سرویس `wordpress` استفاده کن.
6. **دامنه:** یک رکورد DNS برای `new.larastores.ir` به `94.184.20.235`.
7. **Nginx Proxy Manager:** در پنل (پورت 81) یک Proxy Host بساز:
    - Domain: `new.larastores.ir`
    - Scheme: `http`، Forward Hostname: `wordpress`، Forward Port: `80`
    - Websockets Support و Block Common Exploits روشن
    - تب SSL: گواهی Let's Encrypt جدید، Force SSL و HTTP/2 روشن
8. **آدرس سایت:** در `.env` بگذار `WP_HOME=https://new.larastores.ir` و `WP_SITEURL=https://new.larastores.ir`، بعد `docker compose --env-file Lara_webhook/.env up -d --no-deps --force-recreate wordpress`.
9. **کش قالب بوم:** transientهای `boom_*` را از `wp_options` پاک کن تا با آدرس جدید دوباره ساخته شوند (پایین‌تر توضیح داده شده).
10. **لایسنس RTL:** در پیشخوان، `مدیریت هوشمند راست چین` ← `لایسنس` ← دکمه‌ی «اشکال زدایی». هر سه تست (Connection، Handshake، همگام‌سازی) باید موفق باشند.

## مشکلاتی که پیش آمد و راه‌حل هرکدام

| مشکل | نشانه | راه‌حل |
| --- | --- | --- |
| فایل `font_list.php` قالب Megatheme در `.gitignore` خود پلاگین بود و روی سرور وجود نداشت | صفحه‌ی اصلی 200 با بدنه‌ی خالی | از `.gitignore` حذف و commit شد (`5fe0a329` در `lara_wordpress`) |
| `memory_limit` پیش‌فرض PHP (128MB) کم بود؛ صفحه حدود 136MB لازم دارد | خطای `Allowed memory size exhausted` و صفحه‌ی خالی | در compose روی 1GB؛ قابل تغییر با `WORDPRESS_MEMORY_LIMIT` (`53c9e07`) |
| Handshake لایسنس RTL-CareUnit با آدرس IP شکست می‌خورد | پیام `(host) پیدا نشد` در اشکال‌زدایی؛ قالب بوم غیرفعال و صفحه‌ی خالی | سایت روی دامنه‌ی واقعی (`new.larastores.ir`) بالا آمد |
| `WP_HOME` هنوز روی IP بود | خطای CORS روی `Boom/dist/index.js`؛ ظاهر صفحه به‌هم ریخته | `WP_HOME`/`WP_SITEURL` روی دامنه + پاک کردن کش بوم |
| کش قالب بوم آدرس قدیمی را نگه داشته بود | لینک‌های IP در HTML حتی بعد از عوض شدن `WP_HOME` | پاک کردن transientهای `boom_*` |
| Proxy Host به `https://wordpress:8080` اشاره می‌کرد | خطای 502 روی دامنه | Scheme `http`، پورت `80` |
| پورت 8080 وردپرس از اینترنت باز بود | — | bind روی `127.0.0.1` (`a978fd4`) |

### پاک کردن کش قالب بوم

بعد از هر تغییر آدرس سایت اجرا شود (روی سرور):

```
docker exec -i lara-mysql-1 sh -c 'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; mysql -u root wordpress_db' <<'SQL'
DELETE FROM wp_options
WHERE option_name LIKE '\_transient\_boom\_%'
   OR option_name LIKE '\_transient\_timeout\_boom\_%';
SQL
```

### نکته درباره‌ی چک کردن با curl

قالب بوم به بعضی درخواست‌های curl گاهی بدنه‌ی خالی برمی‌گرداند، در حالی که مرورگر صفحه‌ی کامل را می‌گیرد. برای قضاوت درباره‌ی «صفحه‌ی خالی» صفحه را در مرورگر باز کن یا خروجی PHP را مستقیم بگیر:

```
docker exec -w /var/www/html lara-wordpress-1 php -d display_errors=1 -r '$_SERVER["HTTP_HOST"]="x";$_SERVER["REQUEST_URI"]="/";$_SERVER["REQUEST_METHOD"]="GET"; include "index.php";' 2>&1 | grep -iE "fatal|warning"
```

## انتقال به دامنه‌ی اصلی larastores.ir

وقتی سرور قدیمی خاموش شد:

1. رکورد DNS `larastores.ir` و `www.larastores.ir` را به `94.184.20.235` ببر.
2. در Nginx Proxy Manager این دو دامنه را به Proxy Host اضافه کن (یا Proxy Host جدید بساز) و **گواهی SSL جدید** بگیر. گواهی `new.larastores.ir` برای دامنه‌ی اصلی معتبر نیست. DNS باید قبل از درخواست گواهی به IP جدید اشاره کند.
3. `WP_HOME` و `WP_SITEURL` را در `.env` روی `https://larastores.ir` بگذار و سرویس `wordpress` را recreate کن.
4. کش قالب بوم را پاک کن.
5. در صفحه‌ی لایسنس RTL-CareUnit دوباره «اشکال زدایی» را بزن و در صورت نیاز لایسنس را برای دامنه‌ی اصلی فعال کن.

## امنیت و دسترسی SSH (2026-12-08)

- **ورود با رمز خاموش است**؛ فقط با کلید. `root` فقط با کلید (`prohibit-password`). فایل: `/etc/ssh/sshd_config.d/00-hardening.conf` (با `00-` تا بر `50-cloud-init.conf` غلبه کند). علت: حدود ۶۵۰ تلاش حدس رمز `root` در ساعت از IPهای مختلف.
- **fail2ban** نصب است؛ jail `sshd` هر دو پورت را می‌پاید (`/etc/fail2ban/jail.d/sshd-ports.local`).
- **پورت `2222`** کنار `22` باز است (`/etc/ssh/sshd_config.d/01-ports.conf`). اتصال روی `22` مدام با `kex_exchange_identification: Connection closed` قطع می‌شد در حالی که به sshd نمی‌رسید (فیلتر شبکه)؛ روی `2222` پایدار است. در `~/.ssh/config` محلی، `lara-vps` به پورت `2222` اشاره می‌کند. اوبونتو 24.04 SSH را با `ssh.socket` اجرا می‌کند، پس بعد از تغییر پورت: `systemctl daemon-reload && systemctl restart ssh.socket ssh`.
- `LogLevel VERBOSE` روشن است تا هر اتصالی که به sshd می‌رسد در `journalctl -u ssh` دیده شود.
- `authorized_keys` کاربر `deploy` دو کلید دارد: کلید خودمان (خط ۱) و احتمالاً کلید سرور `37.32.36.181` برای انتقال بکاپ (خط ۲، هنوز بررسی نشده). وقتی انتقال تمام شد، خط ۲ را بردار.

## کارهای باز

- [ ] بستن پورت `3307` MySQL (bind روی `127.0.0.1`)
- [ ] محدود کردن پنل Nginx Proxy Manager روی پورت `81` (`NGINX_ADMIN_BIND=127.0.0.1` و تونل SSH، یا قانون `DOCKER-USER`)
- [ ] عوض کردن رمز ادمین وردپرس، رمز دیتابیس و کلیدهای امنیتی (salts) بعد از ماجرای backdoor (`docs/backdoor-8528-report.md`)
- [ ] شناسایی خط ۲ `authorized_keys` کاربر `deploy` و برداشتنش بعد از انتقال بکاپ
- [x] `SYNC_RESERVE_OPEN_ORDERS` روشن شد (2026-12-08). سفارش‌های کهنه‌ی دیتابیس کپی‌شده هنوز شمرده می‌شوند؛ `docs/rahkaran-sync.md`، بخش «کارهای باز».
- [ ] بررسی دو ردیف باقی‌مانده در `wp_options` که هنوز IP قدیمی را دارند
