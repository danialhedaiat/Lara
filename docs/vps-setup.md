# راه‌اندازی Lara روی VPS

آخرین به‌روزرسانی: 2026-12-12

وردپرس فروشگاه لارا، سرویس پایتونی `Lara_fastapi` (API و همگام‌سازی راهکاران) و سامانه‌ی پایش روی یک VPS با Docker Compose اجرا می‌شوند و از طریق Nginx Proxy Manager در دسترس‌اند. این سند سرویس‌ها، پورت‌ها، مراحل راه‌اندازی و مشکلاتی را که در مسیر پیش آمد ثبت می‌کند.

دیتابیس این سرور **کپی سایت اصلی از ۱۳ دسامبر ۲۰۲۶ (۲۲ آذر) ساعت ۱۰:۳۸** است (پیش از آن کپی ۳ دسامبر بود) و سفارش تازه نمی‌گیرد. برنامه: محیط آزمایشی با همین داده جلو می‌رود و در پایان یک بار انتقال نهایی انجام می‌شود (بخش «انتقال نهایی از هاست فعلی»).

## ساختار کلی

```
اینترنت ──► Nginx Proxy Manager (80 / 443، SSL)
                 │  شبکه‌ی lara_default
                 ├── new.larastores.ir      ──► wordpress:80      (Apache + PHP 8.3 + ionCube) ──► mysql
                 ├── api.new.larastores.ir  ──► lara_fastapi:8001 (FastAPI) ──► mysql، redis، rabbitmq
                 └── grafana.new.larastores.ir ──► grafana:3000   (پروژه‌ی جدای lara-monitoring)

rabbitmq ◄── lara_sync   (همگام‌سازی راهکاران، صف rahkaran_sync)  ──► mysql، redis، راهکاران
rabbitmq ◄── lara_worker (فاکتور سفارش‌ها، صف woocommerce_orders) — فعلاً اجرا نمی‌شود
```

دو پروژه‌ی Compose روی سرور هست:

| پروژه | فایل | سرویس‌ها |
| --- | --- | --- |
| `lara` | `/srv/lara/docker-compose.yml` | `mysql`، `wordpress`، `nginx_proxy_manager`، `redis`، `rabbitmq`، `lara_fastapi`، `lara_sync`، `lara_worker` |
| `lara-monitoring` | `/srv/lara/monitoring/docker-compose.yml` | Prometheus، Grafana، Alertmanager، exporterها، `sales_report` ([monitoring.md](monitoring.md)) |

| سرویس | کار | وضعیت (2026-12-12) |
| --- | --- | --- |
| `wordpress` | سایت فروشگاه | روشن |
| `mysql` | دیتابیس وردپرس (MySQL 8.0، ساعت UTC؛ `post_date` به وقت تهران) | روشن |
| `nginx_proxy_manager` | پروکسی، گواهی SSL و کش صفحه برای مهمان‌ها ([page-cache.md](page-cache.md)) | روشن |
| `lara_fastapi` | API: `/health`، `/sync/rahkaran/*`، وب‌هوک سفارش ووکامرس؛ متریک Prometheus روی پورت داخلی 9101 | روشن |
| `lara_sync` | همگام‌سازی موجودی و قیمت از راهکاران ([rahkaran-sync.md](rahkaran-sync.md)) | **خاموش** به درخواست کاربر؛ `SYNC_ENABLED=false` |
| `lara_worker` | ساختن فاکتور راهکاران از سفارش سایت | **اجرا نمی‌شود**؛ هنوز idempotency ندارد و نباید روی سفارش واقعی روشن شود |
| `redis` | کش همگام‌سازی و گزارش آخرین دور | روشن |
| `rabbitmq` | صف Celery (vhost `lara`) | روشن |

پروژه‌ی دیگری به اسم **happic** هم روی همین سرور است (کانتینرهای `happic-*`، مثلاً `127.0.0.1:8003`). مال لارا نیست؛ به آن دست نزن. مانیتورینگ هم آن را نادیده می‌گیرد.

| مورد | مقدار |
| --- | --- |
| سرور | `94.184.20.235`، کاربر `deploy`، SSH روی پورت `2222` (و `22`)، دسترسی با `ssh lara-vps` |
| مسیر پروژه | `/srv/lara` (ریپوی `danialhedaiat/Lara` با submoduleهای `lara_wordpress` و `Lara_fastapi`) |
| فایل تنظیمات | `/srv/lara/Lara_fastapi/.env` (در git نیست؛ مخصوص همین سرور) |
| اجرای Compose | `docker compose --env-file Lara_fastapi/.env ...` از داخل `/srv/lara` |
| Image‌ها | از mirror `docker.abrha.net` (Docker Hub از ایران 403 می‌دهد)؛ اگر نداشت `docker.arvancloud.ir` |
| Docker | نسخه‌ی 29 (containerd image store) |
| ساعت | گزارش‌ها و زمان‌های برنامه به وقت تهران (`APP_TIMEZONE=Asia/Tehran`) |
| اینترنت از سرور | GitHub و grafana.com باز است؛ **تلگرام بسته است** (پیام‌رسان ما بله است) |

## دامنه‌ها و Proxy Hostها

DNS دامنه‌ی `larastores.ir` در **پارس‌پک** است.

| دامنه | رکورد | Proxy Host | توضیح |
| --- | --- | --- | --- |
| `new.larastores.ir` | A ← `94.184.20.235` | `wordpress:80` | سایت |
| `api.new.larastores.ir` | A ← `94.184.20.235` | `lara_fastapi:8001` | API؛ مثلاً `POST /sync/rahkaran/stock` با هدر `X-Sync-Token` |
| `grafana.new.larastores.ir` | A ← `94.184.20.235` | `grafana:3000`، Websockets روشن | داشبوردها |

> سرویس API از 2026-12-16 اسمش `lara_fastapi` است (قبلاً `lara_webhook`). اسم قدیمی به‌عنوان alias شبکه در `docker-compose.yml` مانده تا proxy host قدیمی (`lara_webhook:8001`) کار کند. بعد از این‌که در پنل Nginx Proxy Manager مقصد را به `lara_fastapi:8001` عوض کردید، alias را بردارید.

برای هر Proxy Host: Scheme `http`، تب SSL ← گواهی Let's Encrypt جدید، Force SSL و HTTP/2 روشن.

**اگر گرفتن گواهی «Internal Error» داد:** تقریباً همیشه DNS است. لاگ واقعی:
```
docker compose --env-file Lara_fastapi/.env exec nginx_proxy_manager tail -50 /data/logs/letsencrypt.log
```
- `NXDOMAIN` / `no valid A records`: رکورد هنوز پخش نشده، یا نوعش A نیست (یک بار برای `grafana.new` به‌اشتباه TXT ساخته شده بود). با `nslookup <دامنه> 1.1.1.1` چک کن؛ برای دیدن جواب خود پارس‌پک: `dig +norecurse @ns1.parspack.co <دامنه> A`.
- جواب «پیدا نشد» در کش Let's Encrypt تا حدود ۳ ساعت می‌ماند؛ بعد از درست کردن رکورد اگر باز خطا داد کمی صبر کن.

## پورت‌ها

| سرویس | پورت روی سرور | از اینترنت باز است؟ |
| --- | --- | --- |
| Nginx Proxy Manager | `80`، `443` | بله (ورودی اصلی سایت) |
| پنل Nginx Proxy Manager | `81` | بله (موقت؛ باید محدود شود) |
| WordPress | `127.0.0.1:8080` | نه |
| MySQL | `3307` | بله (باید بسته شود) |
| RabbitMQ / API | `127.0.0.1:5673`، `127.0.0.1:15673`، `127.0.0.1:8001` | نه (API از طریق `api.new.larastores.ir`) |
| Grafana / Prometheus / Alertmanager | `127.0.0.1:3000`، `127.0.0.1:9090`، `127.0.0.1:9093` | نه (Grafana از طریق `grafana.new.larastores.ir`) |
| SSH | `22`، `2222` | بله |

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

1. **کد:** روی سرور `git pull` و `git submodule update --init lara_wordpress Lara_fastapi`.
2. **فایل `.env`:** در `Lara_fastapi/.env` مقدارهای `DB_NAME`، `DB_USER`، `DB_PASSWORD`، `MYSQL_ROOT_PASSWORD`، `RABBITMQ_*`، `LARA_COUPON_TOKEN`، `WP_HOME` و `WP_SITEURL` را بگذار. هیچ‌کدام از این مقدارها نباید وارد git شوند.
3. **دیتابیس:** dump دیتابیس را در کانتینر `mysql` import کن. کلاینت mysql داخل کانتینر به‌طور پیش‌فرض با `utf8mb4` کار می‌کند (تنظیم entrypoint سرویس `mysql`)، پس متن فارسی سالم می‌ماند.
4. **فایل‌های آپلود:** در volume `lara_wordpress_uploads` قرار می‌گیرند (جدا از image).
5. **Build و اجرا:** `docker compose --env-file Lara_fastapi/.env up -d --build`. اگر کد وردپرس عوض شده، برای تازه شدن volume ناشناس `/var/www/html` از `--force-recreate --renew-anon-volumes` برای سرویس `wordpress` استفاده کن.
6. **دامنه:** یک رکورد DNS برای `new.larastores.ir` به `94.184.20.235`.
7. **Nginx Proxy Manager:** در پنل (پورت 81) یک Proxy Host بساز:
    - Domain: `new.larastores.ir`
    - Scheme: `http`، Forward Hostname: `wordpress`، Forward Port: `80`
    - Websockets Support و Block Common Exploits روشن
    - تب SSL: گواهی Let's Encrypt جدید، Force SSL و HTTP/2 روشن
8. **آدرس سایت:** در `.env` بگذار `WP_HOME=https://new.larastores.ir` و `WP_SITEURL=https://new.larastores.ir`، بعد `docker compose --env-file Lara_fastapi/.env up -d --no-deps --force-recreate wordpress`.
9. **کش قالب بوم:** transientهای `boom_*` را از `wp_options` پاک کن تا با آدرس جدید دوباره ساخته شوند (پایین‌تر توضیح داده شده).
10. **لایسنس RTL:** در پیشخوان، `مدیریت هوشمند راست چین` ← `لایسنس` ← دکمه‌ی «اشکال زدایی». هر سه تست (Connection، Handshake، همگام‌سازی) باید موفق باشند. لایسنس فعلی به دامنه‌ی `larastores.ir` بسته است و روی `new.larastores.ir` فعال نمی‌شود؛ وضعیت و راه‌ها در [wordpress-optimization.md](wordpress-optimization.md).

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

### آدرس عکس‌ها در دیتابیس (2026-12-12)

دیتابیس کپی سایت اصلی است، پس تنظیمات قالب، صفحه‌های صفحه‌ساز بوم و نوشته‌ها عکس‌ها را از `larastores.ir` می‌گرفتند، در حالی که خود فایل‌ها روی این سرور هم بودند. ۲۹۸ آدرس `/wp-content/uploads/` به `new.larastores.ir` عوض شد (`custom_theme_options`، `_boom_doc` و نوشته‌های منتشرشده). بکاپ ردیف‌ها: `/srv/lara/backups/old-image-urls-2026-12-12.sql` روی سرور.

اگر دیتابیس در انتقال نهایی از بکاپ تازه import شود، آدرس‌ها خودشان `larastores.ir` و درست‌اند. اگر **همین** دیتابیس نگه داشته شود، `new.larastores.ir` باید در همین سه جا به `larastores.ir` برگردد. `custom_theme_options` سریالایز شده است؛ با `REPLACE` ساده‌ی SQL عوضش نکن.

### BBR روی پروکسی (2026-12-12)

روش پیش‌فرض لینوکس (`cubic`) با هر بسته‌ی گم‌شده سرعت را کم می‌کند؛ BBR روی اینترنت ناپایدار بهتر است. فقط برای کانتینر `nginx_proxy_manager` روشن است (`sysctls` در `docker-compose.yml`) و بقیه‌ی سرور روی `cubic` مانده.

روی هاست باید ماژول `tcp_bbr` بارگذاری باشد، وگرنه کانتینر پروکسی بالا نمی‌آید. روی سرور تازه یک بار اجرا شود (با `/etc/modules-load.d` بعد از ریبوت هم می‌ماند):

```
echo tcp_bbr | sudo tee /etc/modules-load.d/bbr.conf && sudo modprobe tcp_bbr
```

بررسی: `docker exec lara-nginx_proxy_manager-1 cat /proc/sys/net/ipv4/tcp_congestion_control` باید `bbr` بدهد. برای خاموش کردن، خط‌های `sysctls` را بردار و همین سرویس را با `up -d --no-deps` دوباره بساز.

اندازه‌گیری: ۱۴ دانلود یکی‌درمیان ۳۱۸ کیلوبایتی، میانه‌ی ۱٫۲ ثانیه با BBR (HTTPS) در برابر ۲٫۶ ثانیه با `cubic` (SSH همان سرور). صفحه‌ی اصلی در ۱۰ بارگذاری با BBR بین ۴ تا ۲۰ ثانیه (میانه ۸) و در ۵ بارگذاری درست قبل از آن ۸ تا ۱۸ ثانیه (میانه ۱۱) بود؛ شبکه بین دورها ثابت نبود. تکرار همان مقایسه در 2026-12-13 ساعت 00:34، وقتی بسته‌ای گم نمی‌شد، فرقی نشان نداد (میانه‌ی هر دو ۱٫۰ ثانیه)؛ سود BBR مال شبکه‌ی پرخطاست.

### سبک کردن عکس‌های صفحه‌ی اصلی (2026-12-13)

۳۲ فایل در `uploads/2026/11` با همان اسم و آدرس سبک شدند (۱۶۴۶ به ۶۵۶ کیلوبایت): ۹ آیکون دسته‌بندی از ۱۲۵۴ به ۲۵۶ پیکسل، ۱۲ لوگوی برند و ۱۱ بنر با همان ابعاد و فشرده‌سازی بیشتر. متادیتای آیکون‌ها در وردپرس هنوز ۱۲۵۴ پیکسل می‌گوید؛ در صفحه‌ی اصلی اثری ندارد.

فایل‌های اصلی در `/srv/lara/backups/homepage-images-2026-12-13.tar` روی سرورند. برگرداندن:

```
docker exec -i lara-wordpress-1 tar -C /var/www/html/wp-content/uploads -xf - < /srv/lara/backups/homepage-images-2026-12-13.tar
```

پروکسی عکس‌ها را ۳۰ دقیقه نگه می‌دارد و مرورگر تا ۰۰:۳۰ بعدی. اگر `uploads` در انتقال نهایی از هاست قبلی دوباره کپی شود، نسخه‌های سنگین برمی‌گردند. برای بنر و آیکون تازه، قبل از آپلود: آیکون حداکثر ۲۵۶ پیکسل، بنر WebP با کیفیت حدود ۸۰.

## انتقال نهایی از هاست فعلی

سایت اصلی الان روی یک هاست ابری است که SSH ندارد؛ فقط بکاپ شبانه‌اش را می‌شود دانلود کرد. پس دیتابیس این سرور را مدام تازه نمی‌کنیم و انتقال یک بار در آخر انجام می‌شود:

1. یکی دو روز قبل: TTL رکوردهای `larastores.ir` را در پارس‌پک کم کن (مثلاً ۵ دقیقه).
2. یک بار **تمرین** با یک بکاپ واقعی روی همین سرور، و زمان‌گرفتن هر مرحله.
3. شب انتقال: سایت قدیمی را در حالت تعمیر (maintenance) بگذار، **بعد** بکاپ بگیر. سفارش‌هایی که بین بکاپ و خاموش کردن ثبت شوند در بکاپ نیستند.
4. بکاپ را در `mysql` این سرور import کن، کش بوم را پاک کن، و مراحل «انتقال به دامنه‌ی اصلی» پایین را انجام بده.
5. بعد از تازه شدن دیتابیس: `reserved_units` همگام‌سازی را دوباره نگاه کن ([rahkaran-sync.md](rahkaran-sync.md)) و تصمیم روشن کردن `lara_sync` را بگیر.

### تمرین گرفتن و import دیتابیس (2026-12-13)

هاست فعلی cPanel دارد ولی بخش «Download a MySQL Database Backup» ندارد. خروجی phpMyAdmin در لحظه ساخته و فرستاده می‌شود، پس با قطع شدن دانلود باید از اول گرفته شود و Internet Download Manager هم نمی‌تواند ادامه‌اش بدهد. برای کم کردن این خطر در Export: `Custom`، فرمت `SQL`، و در `Output` گزینه‌ی `Compression: gzipped` (حجم حدود یک‌دهم).

| مرحله | حجم / زمان |
| --- | --- |
| Export در phpMyAdmin (بدون فشرده‌سازی) | ۵۸۶ مگابایت، ۱۰۳ جدول |
| فشرده کردن روی کامپیوتر (`gzip -6`) | ۶۳ مگابایت، ۸ ثانیه |
| آپلود به سرور (`scp`) | حدود ۱۱ دقیقه |
| import در دیتابیس جدا | ۳ دقیقه و ۴۷ ثانیه |

فایل: `/srv/lara/backups/larastores-2026-12-13.sql.gz`. در دیتابیس آزمایشی `lara_import_test` import شد و `wordpress_db` دست نخورد. import این‌طوری:

```
docker exec lara-mysql-1 sh -c 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot -e "CREATE DATABASE lara_import_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"'
zcat larastores-2026-12-13.sql.gz | docker exec -i lara-mysql-1 sh -c 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -uroot --default-character-set=utf8mb4 lara_import_test'
```

در مقایسه با `wordpress_db`: ۲۱۹ سفارش، ۱۵۷ کاربر و حدود ۱۶۰۰ دیدگاه بیشتر. ۱۱ عکس بعد از ۳ دسامبر آپلود شده که فایلشان روی این سرور نیست (`uploads/2026/12`، از جمله آیکون‌های تازه‌ی Dusty-Rose). ۱۰ جدول فقط روی این سرور است: `lara_grafana_*` (پایش؛ از `monitoring/mysql/grafana-views.sql` دوباره ساخته می‌شود)، `wp_e_submissions*` و `wp_redirection_*` (خالی؛ افزونه‌ها موقع فعال شدن می‌سازند). در دیتابیس سایت اصلی `home` برابر `https://www.larastores.ir` و `siteurl` برابر `https://larastores.ir` است.

### جایگزینی دیتابیس سرور با کپی تازه (2026-12-13)

همان بکاپ بالا جای `wordpress_db` نشست. ترتیب، که شب انتقال نهایی هم همین است:

1. بکاپ کامل دیتابیس فعلی: `/srv/lara/backups/wordpress_db-before-refresh-2026-12-13.sql.gz`.
2. جدول‌های فعلی با `RENAME TABLE` به دیتابیس `lara_prev_20261203` رفتند (پاک نشدند) و جدول‌های `lara_import_test` جایشان آمدند. viewها را نمی‌شود بین دیتابیس‌ها جابه‌جا کرد؛ قبلش حذف و بعد از `monitoring/mysql/grafana-views.sql` دوباره ساخته شدند. `group_concat` پیش‌فرض ۱۰۲۴ بایت است و فهرست جدول‌ها را می‌بُرد؛ `group_concat_max_len` را بالا ببر.
3. **قبل از هر بارگذاری وردپرس**، چیزهایی که فقط روی این سرور فرق دارند از `lara_prev_20261203` برگشتند:
    - `active_plugins` و `recently_activated`. در سایت اصلی ۱۷ افزونه روشن است که این‌جا خاموش‌اند (پیامک ووکامرس، Raychat، فید Searchwise، Keepa، Site Kit، Yoast، کوپن هوشمند، درگاه Aldypay و...) و Elementor این‌جا روشن است. اگر فهرست سایت اصلی بماند، نسخه‌ی آزمایشی ممکن است به مشتری‌ها پیامک بفرستد یا با سرویس‌های بیرونی همگام شود.
    - رمز و نقش مدیر کاربر `danialhedaiat` (شناسه‌ی 10182)، که در سایت اصلی مدیر نیست.
    - جدول‌هایی که فقط این‌جا بودند: `wp_e_submissions*` و `wp_redirection_*`.
4. آدرس عکس‌ها دوباره به `new.larastores.ir` (۴۸ در تنظیمات قالب، ۵۳ در ۳ سند صفحه‌ساز، ۱۸۹ در ۲۵ نوشته)، `notification_image` ناموجود دوباره خالی شد و transientهای بوم پاک شدند. بکاپ ردیف‌ها: `/srv/lara/backups/old-image-urls-2026-12-13.sql`.
5. `wp_upgrade()` برای نسخه‌ی وردپرس این سرور (`db_version` از 61833 به 64486)؛ ووکامرس و Elementor خودشان به‌روز شدند. Elementor Pro یک بار در اولین بارگذاری پنل خطای «Duplicate key» برای جدول‌های فرم داد، چون جدول‌ها از قبل ساخته شده بودند؛ بی‌اثر است.
6. خالی کردن کش صفحه و عکس‌ها ([page-cache.md](page-cache.md)).

**فایل‌های آپلود:** فایل‌هایی که پیوست‌های دیتابیس تازه می‌خواهند و روی سرور نبودند از `www.larastores.ir` دانلود شدند، بدون بازنویسی: ۱۱۳۹ فایلِ استفاده‌شده (۳۴ مگابایت؛ ۲۴۸ تایشان در پاکسازی ۶ دسامبر پاک شده بودند و حالا استفاده می‌شوند) و ۲۱۴۰ فایل دیگر (۹۰ مگابایت؛ ۲۱۷ تا روی سایت اصلی هم نبودند). فهرست: `/srv/lara/backups/copied-images-2026-12-13.txt`. همین فایل‌ها و ۱۵۱۰ عکس ۱۲ دسامبر در `lara_wordpress/wp-content/uploads` کامپیوتر محلی هم کپی شدند؛ این پوشه در git نیست.

**پیوست‌های بی‌استفاده:** پاکسازی ۶ دسامبر (`/home/deploy/uploads-cleanup`) ۱۱٬۰۹۷ پیوست بی‌استفاده را از دیتابیس و ۱۱۹٬۸۹۹ فایل (۴ گیگ) را از دیسک پاک کرده بود. دیتابیس تازه این ردیف‌ها را دوباره دارد ولی فایل‌هایشان (۱۳۱٬۸۱۲ فایل) عمداً دانلود نشدند. پاکسازی همان روز دوباره اجرا شد و ۱۰٬۹۲۵ پیوست بی‌فایل پاک شدند. همه‌شان در فهرست ۶ دسامبر هم بودند و هیچ‌کدام عکس محصول یا عکس استفاده‌شده‌ی دیگری نبود. ۱۷۲ مورد از فهرست قدیم ماندند، چون حالا فایل دارند. حالا ۱۳٬۰۴۶ پیوست مانده است.
- ردیف‌های پاک‌شده: `/srv/lara/backups/orphan-attachments-before-delete-2026-12-13.sql.gz`
- فهرست شناسه‌ها: `/home/deploy/uploads-cleanup/results-2026-12-13/`
- `orphan_attachments.py` پوشه‌ی uploads را از روی دیسک می‌خواند، ولی کاربر deploy به volume داکر دسترسی ندارد. اگر پوشه خوانده نشود، همه‌ی پیوست‌ها بی‌فایل حساب می‌شوند. برای همین از `orphan_attachments_list.py` استفاده شد که فهرست فایل‌ها را از داخل کانتینر (`find`) می‌گیرد. شب انتقال هم همین را اجرا کن.

دیتابیس `lara_prev_20261203` تا مطمئن شدن از نسخه‌ی تازه نگه داشته می‌شود (حدود ۹۰۰ مگابایت).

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
- [ ] بعد از انتقال نهایی: حذف کاربران قبلی پنل وردپرس و ساخت کاربر تازه فقط برای افراد لازم، و عوض کردن رمز دیتابیس؛ رمزهای محیط stage فعلاً عوض نمی‌شوند ([مراحل](backdoor-8528-report.md))
- [ ] شناسایی خط ۲ `authorized_keys` کاربر `deploy` و برداشتنش بعد از انتقال بکاپ
- [x] `SYNC_RESERVE_OPEN_ORDERS` روشن شد (2026-12-08). سفارش‌های کهنه‌ی دیتابیس کپی‌شده هنوز شمرده می‌شوند؛ `docs/rahkaran-sync.md`، بخش «کارهای باز».
- [ ] بررسی دو ردیف باقی‌مانده در `wp_options` که هنوز IP قدیمی را دارند
- [ ] صفحه‌ی Swagger API (`https://api.new.larastores.ir/docs`) عمومی است؛ endpointها توکن می‌خواهند ولی بهتر است `/docs` بسته شود
- [ ] `lara_sync` خاموش است تا کاربر اعلام کند
- [ ] `lara_worker`: قبل از روشن کردن روی سفارش واقعی، idempotency اضافه شود (`Lara_fastapi/README.md`)
- [ ] پیام‌رسان بله برای هشدار و گزارش فروش: ساخت ربات و گروه‌ها ([monitoring.md](monitoring.md))
