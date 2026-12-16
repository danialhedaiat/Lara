# endpointهای راهکاران در FastAPI لارا

آخرین به‌روزرسانی: 2026-12-16

FastAPI لارا (`Lara_fastapi`، روی VPS) سه endpoint دارد که ورکرِ **FastAPI راهکاران** (`lara_rahkaran_sync`، داخل شبکه‌ی هلدینگ) صدا می‌زند:

| endpoint | چه کسی صدا می‌زند | کار |
| --- | --- | --- |
| `POST /rahkaran/prices` | ورکر، هر وقت قیمتی عوض شد | قیمت‌های تغییرکرده را در دیتابیس سایت می‌نویسد |
| `POST /rahkaran/stock` | ورکر، هر وقت موجودی‌ای عوض شد | موجودی‌های تغییرکرده را در دیتابیس سایت می‌نویسد |
| `GET /rahkaran/products/skus` | ورکر، فقط وقتی `POST /products/refresh` روی FastAPI راهکاران صدا زده شود | فهرست SKU محصول‌های سایت را برمی‌گرداند |

کد:

- `Lara_fastapi/app/api/routes/rahkaran.py`: خود endpointها و توکن
- `Lara_fastapi/app/services/rahkaran_push.py`: تبدیل داده و نوشتن در دیتابیس
- `Lara_fastapi/tests/test_rahkaran_push.py`: تست‌ها

## مسیر کلی

```text
 شبکه‌ی هلدینگ                                       VPS
┌────────────────────────────────────┐            ┌──────────────────────────────┐
│ دیتابیس راهکاران (Change Tracking) │            │ FastAPI لارا                 │
│              │                     │   HTTPS    │   POST /rahkaran/prices      │
│              ▼                     │ ─────────▶ │   POST /rahkaran/stock       │──▶ دیتابیس وردپرس
│ ورکر ◀── FastAPI راهکاران          │ ◀───────── │   GET  /rahkaran/products/skus│
│          POST /products/refresh    │            └──────────────────────────────┘
└────────────────────────────────────┘
```

1. ادمین محصولی به سایت اضافه می‌کند، و بعد `POST /products/refresh` را روی FastAPI راهکاران صدا می‌زند.
2. ورکر `GET /rahkaran/products/skus` را از FastAPI لارا می‌گیرد و فهرست را در Redis نگه می‌دارد. محصول‌های تازه‌ی فهرست همان لحظه قیمت و موجودی فعلی‌شان را می‌گیرند.
3. از آن به بعد، هر بار که در راهکاران قیمت یا موجودی محصولی از این فهرست عوض شود، ورکر فقط همان‌ها را به `POST /rahkaran/prices` و `POST /rahkaran/stock` می‌فرستد.
4. FastAPI لارا SKU را در سایت پیدا می‌کند، در دیتابیس وردپرس می‌نویسد، و بعد از commit برای هر قلم نتیجه برمی‌گرداند.

`productNumber` در راهکاران همان بارکد است، و بارکد همان SKU سایت است.

## احراز هویت

هر سه endpoint هدر زیر را لازم دارند:

```text
Authorization: Bearer <RAHKARAN_PUSH_TOKEN>
```

| حالت | جواب |
| --- | --- |
| `RAHKARAN_PUSH_TOKEN` در `.env` خالی است | `503` (endpointها خاموش‌اند) |
| هدر نیست یا توکن اشتباه است | `401` |

در ورکر، همین مقدار در `ENDPOINT_TOKEN` می‌نشیند (هم برای POSTها، هم برای گرفتن فهرست SKU).

## `POST /rahkaran/prices`

درخواست (همه‌ی مبلغ‌ها **ریال**):

```json
{
  "type": "price",
  "trigger": "poll",
  "serverTime": "2026-12-16T10:15:00",
  "items": [
    {"productId": 16565, "productNumber": "6260374026103",
     "fee": 9000000, "discount": 1350000, "netOfFee": 7650000, "consumerFee": 9900000,
     "discountPercent": 15.0, "policies": [304]},
    {"productId": 16567, "productNumber": "6260374026110", "removed": true}
  ]
}
```

نحوه‌ی تبدیل (همان تابع `shop_price` که sync قبلی استفاده می‌کرد):

| فیلد سایت | فرمول | مثال بالا |
| --- | --- | --- |
| `_regular_price` (تومان) | `consumerFee ÷ 10`، گرد | ۹۹۰٬۰۰۰ |
| `_sale_price` (تومان) | `netOfFee × consumerFee ÷ fee ÷ 10`، گرد؛ یعنی مالیات خود محصول (۹٪ یا ۱۰٪) روی قیمت بعد از تخفیف | ۸۴۱٬۵۰۰ |

- قیمت حراج فقط وقتی نوشته می‌شود که `discount`، `netOfFee` و `fee` هر سه بیشتر از صفر باشند و حاصل از قیمت عادی کمتر باشد. وگرنه قیمت حراج پاک می‌شود.
- با `SYNC_SALE_PRICES=false` فقط قیمت عادی نوشته می‌شود.
- قلمی که `consumerFee` ندارد (یا صفر است)، یا `removed: true` دارد، به قیمت سایت **دست نمی‌زند** و نتیجه‌اش `no_price` است.
- `discountPercent` و `policies` فقط برای اطلاع‌اند و نوشته نمی‌شوند.

## `POST /rahkaran/stock`

درخواست:

```json
{
  "type": "stock",
  "trigger": "poll",
  "serverTime": "2026-12-16T10:15:00",
  "items": [
    {"productId": 16581, "productNumber": "6260374026127", "stores": {"27": 4.0, "18": 2.0}}
  ]
}
```

- برای هر محصول **یک** قلم با **همه‌ی** انبارها می‌آید، حتی اگر فقط یکی عوض شده باشد. پس FastAPI لارا لازم نیست چیزی از قبل نگه دارد.
- موجودی سایت = جمع انبارهای `SYNC_STOCK_STORE_IDS` (الان `27,18`: دومان و سنا)، بعد عدد صحیح، و حداقل صفر. در مثال بالا: ۶.
- انبار منفی (فروش بیش از موجودی) از انبار دیگر کم می‌شود: `{"27": -2, "18": 5}` می‌شود ۳.
- انباری که در `SYNC_STOCK_STORE_IDS` نیست نادیده گرفته می‌شود؛ انباری که در پیام نیست صفر حساب می‌شود.
- اگر `SYNC_RESERVE_OPEN_ORDERS=true` باشد، واحدهایی که سفارش‌های باز سایت برداشته‌اند کم می‌شوند (همان قاعده‌ی sync قبلی).
- فقط محصول‌هایی که در سایت «مدیریت موجودی» روشن دارند عوض می‌شوند؛ بقیه `not_managed` می‌گیرند.

## `GET /rahkaran/products/skus`

```json
{"count": 6127, "skus": ["08010573124461", "08010573124660", "..."]}
```

همه‌ی SKUهای غیرخالیِ محصول‌ها و variationهای منتشرشده یا خصوصی. والدِ محصول متغیر حساب نمی‌شود (موجودی و قیمت روی variationها است). عدد ۶٬۱۲۷ از دیتابیس محلی وردپرس است.

## جواب POSTها

جواب بعد از commit برمی‌گردد:

```json
{
  "applied": true,
  "stores": [27, 18],
  "products_written": 1,
  "trigger": "poll",
  "results": [
    {"productId": 16581, "productNumber": "6260374026127", "status": "applied"}
  ]
}
```

(`stores` فقط در جواب موجودی هست.)

| `status` | معنی | ورکر چه می‌کند |
| --- | --- | --- |
| `applied` | نوشته شد | درست |
| `unchanged` | سایت همین مقدار را داشت | درست |
| `not_managed` | مدیریت موجودی این محصول در سایت خاموش است | درست |
| `dry_run` | عوض می‌شد، ولی `RAHKARAN_PUSH_APPLY=false` است | در لاگ و `not_applied` می‌شمارد |
| `not_found` | محصولی با این SKU در سایت نیست | در لاگ و `not_applied` می‌شمارد |
| `no_price` | قیمت قابل استفاده نیامد؛ قیمت سایت دست نخورد | در لاگ و `not_applied` می‌شمارد |
| `invalid` | قلم موجودی بدون `stores` درست | در لاگ و `not_applied` می‌شمارد |

کدهای HTTP:

| کد | معنی |
| --- | --- |
| `200` | پردازش شد؛ نتیجه‌ی هر قلم در `results` |
| `401` / `503` | توکن (بالا را ببینید) |
| `422` | بدنه‌ی نامعتبر، یا بیش از ۵٬۰۰۰ قلم در یک درخواست (ورکر ۵۰۰ تا ۵۰۰ تا می‌فرستد) |
| `500` | نوشتن در دیتابیس شکست خورد. ورکر نسخه‌ی CT را جلو نمی‌برد و همان تغییرها را دوباره می‌فرستد |

**تکرار بی‌خطر است:** FastAPI لارا همیشه مقدار نهایی را می‌نویسد، نه اختلاف را. پس اگر یک دسته دو بار برسد، بار دوم `unchanged` می‌شود.

## چه چیزی در دیتابیس نوشته می‌شود

نوشتن با همان `wc_db_writer.apply_updates` است که sync قبلی استفاده می‌کرد:

- `wp_postmeta`: `_stock`، `_stock_status`، `_regular_price`، `_sale_price`، `_price` (و پاک کردن بازه‌ی تاریخ حراج)
- `wp_wc_product_meta_lookup`: موجودی، وضعیت، کمترین و بیشترین قیمت، `onsale`
- برچسب `outofstock` در `product_visibility`
- والد محصول‌های متغیر: قیمت و وضعیت از روی variationها دوباره حساب می‌شود و transientهای `wc_var_prices` پاک می‌شوند
- کش‌ها: جعبه‌های محصول قالب Boom، فهرست حراج WooCommerce، و نسخه‌ی کش کوئری‌های محصول

اگر دو محصول سایت یک SKU داشته باشند، هر دو به‌روز می‌شوند.

## تنظیمات (`Lara_fastapi/.env`)

| متغیر | پیش‌فرض | کار |
| --- | --- | --- |
| `RAHKARAN_PUSH_TOKEN` | خالی | توکن Bearer. خالی = endpointها خاموش (`503`) |
| `RAHKARAN_PUSH_APPLY` | `false` | `false`: فقط می‌گوید چه چیزی عوض می‌شد (`dry_run`) و چیزی نمی‌نویسد |
| `SYNC_STOCK_STORE_IDS` | `27,18` | انبارهایی که جمع می‌شوند |
| `SYNC_SALE_PRICES` | `true` | قیمت حراج هم نوشته شود |
| `SYNC_RESERVE_OPEN_ORDERS` | `false` | کم کردن سفارش‌های باز از موجودی (روی سرور از 2026-12-08 روشن است، پس اینجا هم اعمال می‌شود) |
| `RAHKARAN_AMOUNT_MULTIPLIER` | `10` | ریال به تومان |

و در ورکر (`lara_rahkaran_sync/.env`):

```text
PRICE_ENDPOINT_URL=https://api.new.larastores.ir/rahkaran/prices
STOCK_ENDPOINT_URL=https://api.new.larastores.ir/rahkaran/stock
SITE_PRODUCTS_URL=https://api.new.larastores.ir/rahkaran/products/skus
ENDPOINT_TOKEN=<همان RAHKARAN_PUSH_TOKEN>
```

## تست دستی

```powershell
$h = @{ Authorization = "Bearer <token>" }
Invoke-RestMethod https://api.new.larastores.ir/rahkaran/products/skus -Headers $h | Select-Object count
$body = '{"items":[{"productId":16581,"productNumber":"6260374026127","stores":{"27":4,"18":2}}]}'
Invoke-RestMethod https://api.new.larastores.ir/rahkaran/stock -Method Post -Headers $h -ContentType "application/json" -Body $body
```

با `RAHKARAN_PUSH_APPLY=false` درخواست دوم چیزی نمی‌نویسد و فقط `dry_run` یا `unchanged` برمی‌گرداند.

## نتیجه‌ی تست کامل محلی (2026-12-16)

ورکر روی دیتابیس محلی راهکاران (`Lara_sg3`) ← FastAPI لارا روی دیتابیس محلی وردپرس، با `RAHKARAN_PUSH_APPLY=false`. چیزی نوشته نشد.

| | عوض می‌شد | بدون تغییر | بقیه |
| --- | --- | --- | --- |
| قیمت (۵٬۷۰۶ قلم) | ۸۱۸ | ۴٬۸۸۷ | ۱ `no_price` |
| موجودی (۲٬۵۵۱ محصول) | ۸۰۰ | ۱٬۷۵۰ | ۱ `not_managed` |

کل دور ۱۵.۶ ثانیه. اختلاف‌ها طبیعی‌اند، چون کپی محلی وردپرس و بکاپ راهکاران مال روزهای مختلف‌اند.

## نکته‌ها و کارهای باز

- **با `lara_sync` هم‌زمان روشن نشود.** هر دو در همان جاها می‌نویسند. `lara_sync` الان خاموش است (`docs/rahkaran-sync.md`).
- **محصول بدون سند انبار:** محصولی که در سال مالی جاری هیچ سند انباری در راهکاران ندارد، هیچ‌وقت پیام موجودی نمی‌گیرد. فقط وقتی تازه به فهرست سایت اضافه شود صفر می‌گیرد. اگر سایت برایش عدد دیگری داشته باشد، همان می‌ماند.
- **هنوز روی سرور نرفته.** commitها: `Lara_fastapi` در `be0e643` و `lara_rahkaran_sync` در `6d89cb6`، هر دو فقط محلی. برای راه‌اندازی: push، دیپلوی `lara_fastapi`، گذاشتن `RAHKARAN_PUSH_TOKEN` در `.env` سرور، و اول با `RAHKARAN_PUSH_APPLY=false`.
- این endpointها از راه `api.new.larastores.ir` عمومی‌اند و فقط توکن از آن‌ها محافظت می‌کند. توکن را بلند و تصادفی بسازید (مثلاً `openssl rand -hex 32`).

## مرتبط

- `lara_rahkaran_sync/README.md`: ورکر و FastAPI راهکاران
- `docs/rahkaran-price-stock-model.md`: قیمت و موجودی چطور از دیتابیس راهکاران حساب می‌شوند
- `docs/rahkaran-sync.md`: sync قبلی (`lara_sync`) که این مسیر جایش را می‌گیرد
