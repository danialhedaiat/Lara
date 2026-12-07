# صفحه‌ی خالی وردپرس روی VPS: علت‌ها و راه‌حل

Dec 6, 2026 · @dan

## خلاصه

صفحه‌ی اصلی وردپرس روی VPS کد 200 برمی‌گرداند ولی بدنه‌اش ۰ بایت است. تا الان سه علت پیدا شده: دو تا درست شده‌اند و سومی (قفل لایسنس RTL-Theme) هنوز باز است.

| علت | وضعیت | راه‌حل |
| --- | --- | --- |
| فایل `font_list.php` روی VPS نبود | درست شد | فایل وارد git شد |
| حافظه‌ی PHP (128MB) کم بود | درست شد | در docker-compose روی 1GB گذاشته شد |
| قفل لایسنس RTL-CareUnit وضعیت «ناموفق» ذخیره می‌کند | باز | فعال‌سازی لایسنس از پنل RTL-CareUnit یا اتصال دامنه‌ی اصلی |

در حین تست‌ها همین مشکل روی لوکال هم ظاهر شد؛ از همان لحظه container لوکال (و خود ویندوز) به `rtl-theme.com` دسترسی ندارد.

## علت ۱: فایل font\_list.php روی VPS نبود

فایل `wp-content/plugins/elementor-pro/megatheme/includes/fonts/font_list.php` در `.gitignore` خود پلاگین Megatheme بود، پس هیچ‌وقت وارد git نشد و روی VPS وجود نداشت. نبودنش قفل لایسنس را فعال می‌کرد و فرانت‌اند خالی می‌شد.

- این فایل فقط لیست سریال‌شده‌ی ۶۷ فونت است و کلید یا رمزی ندارد.
- خط `font_list.php` از `.gitignore` حذف شد و فایل commit شد.
- فایل‌های دیگری هم هستند که gitignore شده‌اند و روی VPS نیستند (کش Elementor، thumbs، کش wpcode، redux). به نظر لازم نیستند، ولی اگر مشکل مشابهی دیدی اول اینجا را نگاه کن.

## علت ۲: حافظه‌ی PHP کم بود

سقف پیش‌فرض حافظه‌ی PHP در image رسمی وردپرس 128MB است، ولی صفحه‌ی اصلی حدود 136MB لازم دارد (Elementor Pro + فایل‌های ترجمه‌ی فارسی). PHP با خطای `Allowed memory size of 134217728 bytes exhausted` می‌میرد و Apache یک صفحه‌ی 200 خالی برمی‌گرداند.

راه‌حل در `docker-compose.yml` ثابت شده تا دوباره پیش نیاید:

- entrypoint سرویس `wordpress` قبل از بالا آمدن Apache فایل `zz-memory-limit.ini` را با `memory_limit=1024M` می‌نویسد.
- `WP_MEMORY_LIMIT` و `WP_MAX_MEMORY_LIMIT` هم در `WORDPRESS_CONFIG_EXTRA` روی همان مقدار تعریف شده‌اند.
- مقدار با متغیر `WORDPRESS_MEMORY_LIMIT` در `Lara_webhook/.env` قابل تغییر است (پیش‌فرض `1024M`).

چک کردن: `docker exec lara-wordpress-1 php -i | grep ^memory_limit` باید `1024M` نشان بدهد.

## علت ۳ (باز): قفل لایسنس RTL-CareUnit

با وجود دو اصلاح بالا، صفحه روی VPS هنوز خالی است و خطای PHP هم ثبت نمی‌شود. پلاگین RTL-CareUnit 2.9.1 در هر درخواست لایسنس را چک می‌کند و نتیجه را رمزشده در option `RTL-CareUnit-PCS` ذخیره می‌کند. وقتی نتیجه ناموفق باشد، فرانت‌اند خالی می‌شود.

آنچه دیده شد:

- برگرداندن مقدار قبلی `RTL-CareUnit-PCS` از بکاپ دیگر کمکی نمی‌کند، چون در اولین درخواست دوباره با مقدار ناموفق بازنویسی می‌شود.
- option `RTL-CareUnit-PIL` بعد از رمزگشایی این است: `Downloading / Fail / Install failed`.
- VPS به `rtl-theme.com` دسترسی دارد (HTTP 200 در 0.3 ثانیه)، ولی لوکال و container لوکال الان ندارند (timeout).
- روی localhost پلاگین با سرور RTL-Theme ارتباط نمی‌گیرد (طبق ترجمه‌هایش: «در localhost امکان handshake نیست»).
- پوشه‌های `RTL-CareUnit` و `rtl-theme-setup-ver-1.2.0` در ریشه‌ی Lara کمکی نمی‌کنند: اولی همان پلاگین نصب‌شده است و دومی یک نصب‌کننده‌ی رمزشده با ionCube.

کاری که باید انجام شود (با حساب RTL-Theme):

- [ ] در پیشخوان وردپرس، از پنل RTL-CareUnit لایسنس قالب Boom و افزونه‌ها را دوباره فعال کن.
- [ ] دامنه‌ی `larastores.ir` را از طریق Nginx Proxy Manager به VPS وصل کن و `WP_HOME` و `WP_SITEURL` را در `.env` روی VPS روی همان دامنه بگذار.

دور زدن قفل لایسنس (دستکاری فایل‌های رمزشده) انجام نشد و نباید انجام شود.

## دفعه‌ی بعد چطور عیب‌یابی کنیم

1. اندازه‌ی صفحه را ببین. `200 0` یعنی PHP وسط کار متوقف شده یا قفل لایسنس فعال شده: `curl -s -o /dev/null -w '%{http_code} %{size_download}' http://127.0.0.1:8080/`
2. صفحه را با PHP CLI و با نمایش خطاها اجرا کن تا خطای واقعی دیده شود: `docker exec -w /var/www/html lara-wordpress-1 php -d display_errors=1 -d error_reporting=-1 -r '$_SERVER["HTTP_HOST"]="x";$_SERVER["REQUEST_URI"]="/";$_SERVER["REQUEST_METHOD"]="GET"; include "index.php";' 2>&1 | grep -iE 'fatal|warning'`
3. خطای `Allowed memory size` → سقف حافظه را در `.env` با `WORDPRESS_MEMORY_LIMIT` بالا ببر.
4. بدون خطا و خروجی خالی → فایل‌های gitignore شده‌ی پلاگین‌ها را با لوکال مقایسه کن (`git status --ignored`)، بعد وضعیت لایسنس RTL-CareUnit را در پیشخوان ببین.
5. دسترسی container به سرور لایسنس: `docker exec lara-wordpress-1 curl -s -o /dev/null -w '%{http_code}' --max-time 20 https://www.rtl-theme.com/`

## تغییرات و commitها

| commit | ریپو | تغییر |
| --- | --- | --- |
| `53c9e07` | Lara | سقف حافظه‌ی PHP وردپرس 1GB در docker-compose |
| `6756c38` | Lara | به‌روزرسانی submodule `lara_wordpress` |
| `5fe0a329` | lara\_wordpress | حذف `font_list.php` از `.gitignore` و commit خود فایل |

هر سه روی VPS deploy شده‌اند و container وردپرس با `memory_limit = 1024M` بالاست.
