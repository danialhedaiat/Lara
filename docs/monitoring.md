# مانیتورینگ (Prometheus + Grafana)

آخرین به‌روزرسانی: 2026-12-12

## خلاصه

| ابزار | کارش |
| --- | --- |
| **Prometheus** | هر ۱۵ ثانیه از exporterها عدد جمع می‌کند و ۱۵ روز (حداکثر ۵ گیگ) نگه می‌دارد. قاعده‌های هشدار را هم بررسی می‌کند. |
| **Grafana** | داشبوردها. از Prometheus (وضعیت سیستم) و MySQL (فروش و محصولات) می‌خواند. |
| **Alertmanager** | هشدارها را به گروه فنی در پیام‌رسان **بله** می‌فرستد. تا ربات و گروه ساخته نشده‌اند گیرنده ندارد و هشدارها فقط در Prometheus و Grafana دیده می‌شوند. |
| **sales_report** | هر روز ساعت ۹ صبح خلاصه‌ی فروش دیروز را به گروه فروش در بله می‌فرستد (تا `BALE_SALES_CHAT_ID` تنظیم نشده، چیزی نمی‌فرستد). |
| exporterها | node_exporter (سرور)، cAdvisor (کانتینرها)، mysqld_exporter، redis_exporter، blackbox_exporter (سایت و API از بیرون)، پلاگین داخلی RabbitMQ، و `/metrics` خود Lara_webhook. |

همه در پوشه‌ی [`monitoring/`](../monitoring/) هستند و یک پروژه‌ی Compose **جدا** به اسم `lara-monitoring` می‌سازند. یعنی `docker compose up` استک اصلی به آن‌ها دست نمی‌زند و برعکس. به شبکه‌ی `lara_default` وصل‌اند تا `mysql`، `redis`، `rabbitmq` و `lara_webhook` را با اسم پیدا کنند.

**هیچ پورتی رو به اینترنت باز نیست.** Grafana (3000)، Prometheus (9090) و Alertmanager (9093) فقط روی `127.0.0.1` سرورند. Grafana از بیرون فقط از طریق Nginx Proxy Manager در دسترس است.

مصرف: حدود ۵۰۰ تا ۸۰۰ مگ رم در کل (برای هر سرویس `mem_limit` گذاشته شده).

## چه چیزی کجا اندازه‌گیری می‌شود

| job در Prometheus | منبع | نمونه |
| --- | --- | --- |
| `node` | node_exporter | CPU، رم، دیسک، load سرور |
| `cadvisor` | cAdvisor | هر کانتینر: روشن است؟ CPU، رم، تعداد ری‌استارت. کانتینرهای پروژه‌ی happic (روی همین سرور) در `prometheus.yml` حذف می‌شوند و ذخیره نمی‌شوند. |
| `mysql` | mysqld_exporter | کوئری در ثانیه، کوئری کند، اتصال‌ها، آمار performance_schema |
| `redis` | redis_exporter | حافظه، دستور در ثانیه |
| `rabbitmq`، `rabbitmq_queues` | پلاگین `rabbitmq_prometheus` (پورت 15692) | پیام‌های منتظر هر صف |
| `lara_webhook` | `app/core/metrics.py` (پورت 9101، داخلی) | درخواست‌های API و گزارش آخرین دور سینک راهکاران |
| `blackbox_http` | blackbox_exporter | `https://new.larastores.ir/` و `https://api.new.larastores.ir/health`: جواب می‌دهند؟ چقدر طول می‌کشد؟ SSL کی منقضی می‌شود؟ |

### متریک‌های خود Lara_webhook

روی پورت **9101** سرو می‌شوند، نه زیر API. Nginx Proxy Manager فقط پورت 8001 را پروکسی می‌کند، پس از اینترنت دیده نمی‌شوند.

- `lara_http_requests_total{method, route, status}` و `lara_http_request_duration_seconds`: برچسب `route` الگوی مسیر است (مثلاً `/sync/rahkaran/{job}`)، نه آدرس خام. آدرس‌های ناشناخته (ربات‌هایی که دنبال `/.env` و `/wp-login.php` می‌گردند) همه `unmatched` می‌شوند تا تعداد سری‌ها منفجر نشود.
- `lara_sync_enabled`، `lara_sync_apply`، `lara_sync_prices`: تنظیمات فعلی (۰ یا ۱).
- `lara_sync_running{job}`، `lara_sync_last_finished_timestamp_seconds{job}`، `lara_sync_last_duration_seconds{job}`، `lara_sync_last_stock_changes`، `lara_sync_last_to_out_of_stock`، `lara_sync_last_regular_price_changes`، `lara_sync_last_sale_price_changes`، `lara_sync_last_lookups_failed`، `lara_sync_last_write_errors`، `lara_sync_last_unmatched_skus`، `lara_sync_last_reserved_units`: از گزارش آخرین دور که `lara_sync` در Redis می‌گذارد، در لحظه‌ی scrape خوانده می‌شوند.

`GET /health` (عمومی): اتصال API به MySQL و Redis. جواب `{"status": "ok", "checks": {"mysql": "ok", "redis": "ok"}}` با کد 200، یا 503 اگر یکی قطع باشد. جزئیات خطا فقط در لاگ است.

## داشبوردها

| داشبورد | منبع |
| --- | --- |
| **Lara – نمای کلی** | ساخته‌ی خودمان: کانتینرها، سایت و API از بیرون، SSL، سرور، API، سینک راهکاران، MySQL/Redis/RabbitMQ |
| **Lara – فروش** | ساخته‌ی خودمان، از MySQL: سفارش و فروش امروز و بازه‌ی انتخابی، فروش روزانه، وضعیت سفارش‌ها، ساعت‌های پرفروش، پرفروش‌ترین محصولات، موجودی کم، ناموجودها |
| Node Exporter Full | grafana.com/1860 |
| Cadvisor exporter | grafana.com/14282 |
| MySQL Exporter Quickstart and Dashboard | grafana.com/14057 |
| Redis Dashboard for Prometheus Redis Exporter 1.x | grafana.com/763 |
| RabbitMQ-Overview | grafana.com/10991 |
| Prometheus Blackbox Exporter | grafana.com/7587 |

دو پوشه در Grafana:

- **Lara** (`monitoring/grafana/dashboards/system/`): همه به جز فروش. فقط ادمین.
- **فروش لارا** (`monitoring/grafana/dashboards/sales/`): فقط «Lara – فروش». برای تیم فروش هم باز است.

داشبوردهای grafana.com را با `uid` ثابت (`lara-...`) و منبع داده‌ی `prometheus` ذخیره کرده‌ایم. Grafana موقع شروع از روی این فایل‌ها می‌سازد (provisioning). uid پوشه‌ها: `lara` و `lara-sales-folder` (نه `lara-sales`؛ در Grafana پوشه و داشبورد uid مشترک دارند و `lara-sales` مال خود داشبورد است).

**ویرایش داشبورد:** در Grafana قابل ویرایش و ذخیره است، ولی اگر فایل JSON در repo عوض شود، نسخه‌ی فایل جایگزین می‌شود. برای ماندگار کردن یک تغییر: Share ← Export ← Save to file، و فایل را در پوشه‌ی مربوط زیر `monitoring/grafana/dashboards/` جایگزین و commit کن. دو داشبورد Lara با اسکریپت ساخته شده‌اند؛ تغییر کوچک را مستقیم در JSON بده.

### داشبورد فروش و دسترسی Grafana به MySQL

Grafana با کاربر `grafana_reader` به MySQL وصل می‌شود که **فقط** اجازه‌ی خواندن سه view را دارد (`monitoring/mysql/grafana-views.sql`):

| view | ستون‌ها |
| --- | --- |
| `lara_grafana_orders` | شناسه، تاریخ، وضعیت، مبلغ کل سفارش |
| `lara_grafana_order_lines` | شناسه‌ی سفارش، تاریخ، وضعیت، محصول، تعداد، مبلغ ردیف |
| `lara_grafana_products` | محصول/variation، نام، SKU، موجودی، وضعیت موجودی، قیمت، حراج |

هیچ اطلاعات مشتری (نام، تلفن، آدرس)، کاربران یا رمزها از این مسیر خوانده نمی‌شود. view جدید یعنی اول به آن فایل اضافه کن، بعد `GRANT` را در `setup.sh`.

- **روز = روز تهران.** MySQL روی UTC است ولی ووکامرس `post_date` را به وقت تهران ذخیره می‌کند. منبع داده‌ی MySQL در Grafana جلسه را روی `+03:30` می‌گذارد تا `CURDATE()` و گروه‌بندی روزانه روز تهران باشد.
- **مبلغ‌ها به تومان** (`woocommerce_currency = IRT`).
- **«پرداخت‌شده»** = `processing`، `completed`، `on-hold` و وضعیت‌های باسلام (`wc-bslm-completed`، `wc-bslm-shipping`، `wc-bslm-preparation`).
- چند سفارش تاریخ نامعتبر دارند (سال 2648). پنل «آخرین سفارش» تاریخ‌های آینده را نادیده می‌گیرد؛ بقیه‌ی پنل‌ها فقط بازه‌ی انتخابی را می‌خوانند و این‌ها را نمی‌بینند.
- جدول آماری خود ووکامرس (`wp_wc_order_stats`) ناقص است (حدود ۹۰۰ از ۲۰ هزار سفارش، و چند تاریخ نامعتبر مثل سال 2648)، برای همین از آن استفاده نکردیم.
- داشبورد فروش هر ۱۵ دقیقه تازه می‌شود تا بار روی دیتابیس سایت کم بماند.
- **دیتابیس سایت جدید کپی حدود ۳ دسامبر است**؛ تا وقتی تازه نشود یا سایت جدید خودش سفارش نگیرد، آخرین سفارش همان تاریخ است.

## کاربر فقط فروش

کسی که فقط باید فروش را ببیند: بعد از ورود مستقیم به «Lara – فروش» می‌رود و داشبوردهای سیستمی را اصلاً نمی‌بیند.

**یک بار** (یا هر وقت دسترسی‌ها به هم خورد)، روی سرور:

```bash
ssh -t lara-vps "cd /srv/lara && sh monitoring/grafana-sales-access.sh"
```

رمز ادمین Grafana را می‌پرسد (موقع تایپ دیده نمی‌شود) و این کارها را می‌کند:

- تیم **فروش** را می‌سازد (اگر نباشد).
- پوشه‌ی **Lara**: فقط ادمین. نقش‌های Viewer و Editor برداشته می‌شوند.
- پوشه‌ی **فروش لارا**: فقط تیم فروش (و ادمین) می‌بیند.
- صفحه‌ی اول (Home) تیم فروش = «Lara – فروش».

**برای هر نفر**، در خود Grafana:

1. Administration ← Users and access ← Users ← **New user**: نام، نام کاربری و رمز. ایمیل اختیاری است.
2. در صفحه‌ی همان کاربر، نقش سازمان (Organization role) را **Viewer** بگذار.
3. Administration ← Users and access ← Teams ← **فروش** ← Add member ← همان کاربر.

نتیجه: کاربر بعد از ورود داشبورد فروش را می‌بیند، نمی‌تواند چیزی را ویرایش کند، Explore ندارد، و در Dashboards فقط پوشه‌ی «فروش لارا» را می‌بیند.

**آدرس بدون منو:** اگر می‌خواهی فقط خود داشبورد دیده شود (بدون منوی کناری)، این لینک را به او بده:
`https://grafana.new.larastores.ir/d/lara-sales?kiosk`
(با Esc از این حالت خارج می‌شود؛ قفل نیست.)

**محدودیت نسخه‌ی رایگان Grafana:** دسترسی به **منبع داده** (نه داشبورد) را نمی‌شود محدود کرد؛ این امکان فقط در Grafana Enterprise است. یعنی کسی که با API کار بلد باشد، می‌تواند مستقیم از Prometheus یا MySQL پرس‌وجو بزند. ضررش محدود است: کاربر MySQL فقط سه view فروش را می‌بیند (بدون اطلاعات مشتری) و Prometheus فقط عدد وضعیت سرور و سرویس‌ها دارد. با این حال این حساب‌ها را فقط به آدم‌های مورد اعتماد بده.

## هشدارها

قاعده‌ها در `monitoring/prometheus/rules/lara.yml`:

| هشدار | کی |
| --- | --- |
| `TargetDown` | یک exporter دو دقیقه در دسترس نیست |
| `ContainerDown` | یکی از mysql، redis، rabbitmq، wordpress، lara_webhook، nginx_proxy_manager دو دقیقه دیده نشده. `lara_sync` و `lara_worker` عمداً حذف شده‌اند چون فعلاً خاموش‌اند؛ وقتی روشن شدند به این قاعده اضافه‌شان کن. |
| `ContainerRestarting` | یک کانتینر در ۱۵ دقیقه بیش از ۲ بار ری‌استارت شده |
| `SiteDown`، `SiteSlow` | سایت یا API دو دقیقه جواب نمی‌دهد، یا ۱۰ دقیقه بیش از ۵ ثانیه طول می‌کشد |
| `CertificateExpiresSoon` | کمتر از ۱۴ روز به انقضای SSL مانده |
| `DiskAlmostFull`، `MemoryLow`، `CpuBusy` | دیسک کمتر از ۱۵٪ خالی، رم کمتر از ۱۰٪ آزاد، CPU بیش از ۹۰٪ برای ۱۵ دقیقه |
| `MySQLDown`، `RedisDown` | exporter به سرویس وصل نمی‌شود |
| `QueueBacklog` | بیش از ۱۰۰ پیام برای ۱۵ دقیقه در یک صف RabbitMQ |
| `ApiErrors` | خطای 5xx در API برای ۱۰ دقیقه |
| `StockSyncStale`، `CatalogSyncStale` | فقط وقتی سینک روشن است: دور موجودی ۳۰ دقیقه، یا دور قیمت ۱ ساعت، تمام نشده |
| `SyncWriteErrors` | آخرین دور سینک نتوانست بعضی محصولات را بنویسد |

دیدن هشدارهای فعال: Grafana ← Alerting، یا Prometheus در `http://127.0.0.1:9090/alerts` (با تونل SSH).

### هشدار و گزارش در بله

تلگرام از سرور در دسترس نیست (فیلتر). API ربات **بله** (`tapi.bale.ai`) همان قالب API تلگرام را دارد و از سرور باز است، پس هم Alertmanager و هم گزارش فروش به بله می‌فرستند.

ربات کسی را «نمی‌شناسد»: فقط به `chat_id`هایی پیام می‌دهد که این‌جا تنظیم شده‌اند. تفکیک با گروه است:

| چه | کجا |
| --- | --- |
| هشدارهای فنی (Alertmanager) | گروه فنی، `chat_id` در `monitoring/alertmanager/alertmanager.yml` |
| گزارش روزانه‌ی فروش (`sales_report`) | گروه فروش، `BALE_SALES_CHAT_ID` در `monitoring/.env` |

هر کس در گروه باشد پیام را می‌بیند؛ کسی که خودش ربات را Start کند چیزی نمی‌گیرد. ربات فقط می‌فرستد و به پیام‌ها جواب نمی‌دهد.

**راه‌اندازی:**

1. در بله با `@BotFather` ربات بساز و توکن را بگیر.
2. توکن را روی سرور بگذار (خودت؛ در git نمی‌رود):
   ```bash
   install -m 644 /dev/null /srv/lara/monitoring/bale/token
   nano /srv/lara/monitoring/bale/token
   ```
   دسترسی 644 لازم است چون Alertmanager با کاربر `nobody` اجرا می‌شود. روی این سرور کاربر دیگری جز deploy نیست.
3. گروه فنی و گروه فروش را بساز، ربات را عضو هر دو کن و در هر گروه یک پیام بفرست. بعد `chat_id`ها:
   ```bash
   cd /srv/lara && docker compose -f monitoring/docker-compose.yml --env-file monitoring/.env run --rm sales_report python /reports/sales_report.py --chats
   ```
4. گزارش فروش: `BALE_SALES_CHAT_ID=<id گروه فروش>` (و اگر خواستی `REPORT_TIME=09:00`) را در `monitoring/.env` بگذار و `up -d sales_report`.
   - پیش‌نمایش بدون ارسال: `... run --rm sales_report python /reports/sales_report.py --print --date 2026-12-02`
   - یک بار ارسال همین حالا: همان با `--send`
   - هر روز ساعت `REPORT_TIME` (وقت تهران) گزارش **دیروز** را می‌فرستد: تعداد سفارش و فروش (پرداخت‌شده‌ها، همان وضعیت‌های داشبورد)، مقایسه با همان روز هفته‌ی قبل، میانگین سفارش، لغوشده‌ها، ۵ محصول پرفروش. تاریخ شمسی.
   - این سرویس از image `lara-webhook:local` (پایتون و PyMySQL) استفاده می‌کند؛ اول باید پشته‌ی اصلی build شده باشد.
5. هشدارهای فنی: در `monitoring/alertmanager/alertmanager.yml` گیرنده را `bale` کن:
   ```yaml
   route:
     receiver: bale
     # ... بقیه مثل قبل
   receivers:
     - name: "null"
     - name: bale
       telegram_configs:
         - api_url: https://tapi.bale.ai
           bot_token_file: /etc/bale/token
           chat_id: <id گروه فنی>
           parse_mode: ""
           message: '{{ template "bale.message" . }}'
           send_resolved: true
   ```
   متن پیام در `monitoring/alertmanager/bale.tmpl` است. بعد: `restart alertmanager`.

## راه‌اندازی روی سرور

از `/srv/lara`، بعد از `git pull` و بالا بودن استک اصلی:

```bash
# ۱. یک بار: ساخت monitoring/.env با رمزهای تصادفی + کاربرهای MySQL + viewها.
#    دوباره اجرا کردنش بی‌خطر است (رمزها را عوض نمی‌کند، کاربرها و viewها را به‌روز می‌کند).
sh monitoring/setup.sh

# ۲. lara_webhook را دوباره بساز تا /metrics و /health را داشته باشد (فقط بعد از تغییر کد).
docker compose --env-file Lara_webhook/.env up -d --build --no-deps lara_webhook

# ۳. بالا آوردن مانیتورینگ. sales_report از image lara-webhook:local استفاده می‌کند،
#    پس استک اصلی باید یک بار build شده باشد.
docker compose -f monitoring/docker-compose.yml --env-file monitoring/.env up -d --build
```

**رمزها** فقط در `monitoring/.env` روی سرور هستند (دسترسی 600، در git نیست):

| کلید | برای |
| --- | --- |
| `GRAFANA_ADMIN_PASSWORD` | ورود اول به Grafana با کاربر `admin`. فقط در اولین شروع Grafana استفاده می‌شود؛ بعد از ورود عوضش کن. |
| `GRAFANA_MYSQL_PASSWORD` | کاربر `grafana_reader` در MySQL |
| `MYSQLD_EXPORTER_PASSWORD` | کاربر `mysqld_exporter` در MySQL |
| `GRAFANA_ROOT_URL`، `LARA_DB_NAME` | آدرس عمومی Grafana و اسم دیتابیس وردپرس |
| `BALE_SALES_CHAT_ID`، `REPORT_TIME` | گروه بله‌ی گزارش فروش و ساعت ارسال (اختیاری) |

توکن ربات بله در فایل جدای `monitoring/bale/token` است (در git نیست).

دیدن رمز اولیه‌ی Grafana (رمز ادمین روی سرور فعلی عوض شده و این مقدار دیگر کار نمی‌کند؛ رمز فعلی فقط دست مدیر است و `grafana-sales-access.sh` آن را می‌پرسد):

```bash
ssh lara-vps "grep ^GRAFANA_ADMIN_PASSWORD= /srv/lara/monitoring/.env"
```

### دسترسی به Grafana از بیرون

1. رکورد DNS: `grafana.new` → `94.184.20.235` (A).
2. Nginx Proxy Manager ← Proxy Hosts ← Add:
   - Domain: `grafana.new.larastores.ir`
   - Scheme: `http`، Forward Hostname: `grafana`، Forward Port: `3000`
   - **Websockets Support را روشن کن** (Grafana Live از آن استفاده می‌کند)
   - Block Common Exploits
   - تب SSL: Request a new certificate، Force SSL، HTTP/2
3. با `admin` و رمز بالا وارد شو و رمز را عوض کن.

بدون DNS، با تونل SSH:

```bash
ssh -N -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 lara-vps
```

و بعد `http://localhost:3000` (Grafana) و `http://localhost:9090` (Prometheus).

### دستورهای روزمره

```bash
cd /srv/lara
M="docker compose -f monitoring/docker-compose.yml --env-file monitoring/.env"

$M ps                                   # وضعیت
$M logs -f --tail 100 prometheus        # لاگ یک سرویس
curl -X POST http://127.0.0.1:9090/-/reload   # بعد از تغییر prometheus.yml یا rules
$M restart grafana                      # بعد از تغییر provisioning یا داشبوردها
$M up -d --build                        # بعد از git pull
```

بررسی درستی کانفیگ قبل از reload:

```bash
docker run --rm -v /srv/lara/monitoring/prometheus:/etc/prometheus:ro --entrypoint promtool \
  docker.abrha.net/prom/prometheus:v3.5.0 check config /etc/prometheus/prometheus.yml
```

## image‌ها

Docker Hub مستقیم در دسترس نیست. image‌ها از میرورها می‌آیند:

| سرویس | image |
| --- | --- |
| prometheus، alertmanager، grafana، node_exporter، blackbox_exporter | `docker.abrha.net/...` |
| mysqld_exporter | `docker.arvancloud.ir/prom/mysqld-exporter` (در `docker.abrha.net` نیست) |
| cAdvisor | از باینری رسمی GitHub ساخته می‌شود (`monitoring/exporters/cadvisor/`)، با بررسی SHA-256 که GitHub برای همان فایل منتشر می‌کند. هیچ میروری `gcr.io/cadvisor` را ندارد و image قدیمی `google/cadvisor` مال ۲۰۱۹ است. **حداقل v0.53 لازم است:** Docker 29 روی سرور از containerd image store استفاده می‌کند و نسخه‌های قدیمی‌تر هیچ کانتینری نمی‌بینند (`failed to identify the read-write layer ID`). |
| redis_exporter | از باینری رسمی GitHub ساخته می‌شود (`monitoring/exporters/redis_exporter/`)، با بررسی `sha256sums.txt` همان release. هیچ‌کدام از دو میرور آن را ندارند. |

ارتقا: نسخه را در `docker-compose.yml` (یا `VERSION` و `SHA256` در Dockerfile) عوض کن.

## محدودیت‌های فعلی

- **شبکه‌ی سرور:** node_exporter عمداً در شبکه‌ی bridge است (در حالت host پورت 9100 روی اینترنت باز می‌شد). برای همین نمودارهای شبکه‌ی Node Exporter Full ترافیک همان کانتینر را نشان می‌دهند، نه کل سرور. CPU، رم و دیسک درست‌اند.
- **کانتینر خاموش:** cAdvisor کانتینری که متوقف شده را بعد از چند دقیقه دیگر نشان نمی‌دهد. در «نمای کلی» فقط کانتینرهای در حال اجرا دیده می‌شوند؛ هشدار `ContainerDown` کانتینرهای ضروری را پوشش می‌دهد.
- **وردپرس و Nginx Proxy Manager** متریک داخلی ندارند؛ فقط از بیرون (blackbox) و از cAdvisor دیده می‌شوند.
- **Celery:** celery-exporter فعلاً اضافه نشده (`lara_sync` و `lara_worker` خاموش‌اند و متریک سینک از گزارش Redis می‌آید). وقتی `lara_worker` روشن شد، اضافه کردنش (image `docker.abrha.net/danihodovic/celery-exporter` در دسترس است) به همراه `worker_send_task_events` بررسی شود.
- **تلگرام** از سرور در دسترس نیست؛ برای همین هشدار و گزارش به بله می‌رود.
- **کش صفحه:** `https://new.larastores.ir/` معمولاً از کش جواب می‌گیرد ([page-cache.md](page-cache.md))؛ سرعت خود وردپرس را پروب `https://new.larastores.ir/?nocache=1` نشان می‌دهد.
- **لاگ‌ها:** هنوز نه. قدم بعد Loki است تا لاگ‌ها هم در Grafana باشند.
