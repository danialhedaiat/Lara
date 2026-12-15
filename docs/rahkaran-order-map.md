# نقشه‌ی سفارش‌های سایت در دیتابیس راهکاران (Lara_sg3)

آخرین به‌روزرسانی: 2026-12-15 (بکاپ راهکاران 2026-12-14 ساعت 22:00)

سفارش‌های سایت لارا در راهکاران به‌صورت **فاکتور فروشگاهی (Retail)** در اسکیمای `RMS3` ثبت شده‌اند، روی **فروشگاه 4 (اینترنتی)**. کلید اتصال، **شماره‌ی تراکنش پرداخت** است. این نتیجه با تطبیق دیتابیس وردپرس سرور (`wordpress_db` روی `lara-vps`) و نسخه‌ی محلی `Lara_sg3` روی SQL Server به دست آمد؛ فقط خواندن بود و چیزی نوشته نشد. اسکیمای کامل: [lara-sg3-schema.md](lara-sg3-schema.md).

## مسیر

```
وردپرس (wp_posts, post_type='shop_order')
  └─ wp_postmeta._transaction_id
        = RMS3.EReceipt.TransactionNumber        (RetailShopRef = 4)
            ▲ DataRef
  RMS3.CustomerSettlementItem (SettlementNature = 'EReceipt')
            ▲ CustomerSettlementRef
  RMS3.Invoice (RetailShopRef = 4)  ── InvoiceID ──►  RMS3.InvoiceItem
            │                                       RMS3.InvoicePolicyResult / InvoiceItemPolicyResult
            └─ CustomerRef ──► SLS3.Customer
```

| چیز | وردپرس | راهکاران |
| --- | --- | --- |
| سفارش | `wp_posts.ID` | `RMS3.Invoice` (فروشگاه 4) |
| کلید اتصال | `_transaction_id` | `RMS3.EReceipt.TransactionNumber` |
| مبلغ | `_order_total` (تومان) | `Invoice.NetPrice` (ریال) = مبلغ × 10 |
| اقلام | `wp_woocommerce_order_items` | `RMS3.InvoiceItem` |
| مشتری | billing | `Invoice.CustomerRef` → `SLS3.Customer`؛ اغلب `1` (مشتری عمومی) |

فرمت کلید:
- **اسنپ‌پی قدیمی (تا حدود فروردین 1405):** `EReceipt.TransactionNumber` = `<timestamp>-<شماره سفارش>`، مثل `1720707813-84451`؛ همان `_transaction_id` ووکامرس.
- **به‌پرداخت ملت:** `EReceipt.TransactionNumber` = عدد مرجع بانک (همان `_transaction_id`).
- **اسنپ‌پی جدید (`WC_Gateway_SnappPay`، از حدود 2026-04):** این درگاه در ووکامرس `_transaction_id` ذخیره **نمی‌کند**. در راهکاران پرداخت به‌صورت `ThirdPartyCoupon` است و `ThirdPartyCoupon.Number` = `<timestamp>-<شماره سفارش>`؛ پس با **شماره‌ی سفارش ته این عدد** به `wp_posts.ID` وصل می‌شود.

## کوئری

```sql
SELECT i.InvoiceID, i.Number, i.DocumentDate, i.NetPrice, e.TransactionNumber
FROM RMS3.Invoice i
JOIN RMS3.CustomerSettlementItem csi
  ON csi.CustomerSettlementRef = i.CustomerSettlementRef AND csi.SettlementNature = 'EReceipt'
JOIN RMS3.EReceipt e ON e.EReceiptID = csi.DataRef
WHERE i.RetailShopRef = 4
  AND e.TransactionNumber = @wc_transaction_id;

-- اسنپ‌پی جدید
SELECT i.InvoiceID, i.Number, i.DocumentDate, i.NetPrice, t.Number
FROM RMS3.Invoice i
JOIN RMS3.CustomerSettlementItem csi
  ON csi.CustomerSettlementRef = i.CustomerSettlementRef AND csi.SettlementNature = 'ThirdPartyCoupon'
JOIN RMS3.ThirdPartyCoupon t ON t.ThirdPartyCouponID = csi.DataRef
WHERE i.RetailShopRef = 4
  AND t.Number LIKE '%-' + CAST(@wc_order_id AS varchar(20));
```

## نتیجه‌ی تطبیق (بکاپ 2026-12-14)

بکاپ جدید تا **2026-12-14** داده دارد (آخرین فاکتور فروشگاه 4: 2026-12-10). فاکتورهای فروشگاه 4: **10,108**.

سفارش‌های `wc-completed` سایت که فاکتورشان با کلید (تراکنش یا شماره سفارش) پیدا شد:

| سال | سفارش تکمیل‌شده | با فاکتور | |
| --- | ---: | ---: | ---: |
| 2021 (از خرداد) | 750 | 370 | ۴۹٪ |
| 2022 | 1,014 | 964 | ۹۵٪ |
| 2023 | 1,099 | 1,098 | ۱۰۰٪ |
| 2024 | 2,831 | 2,812 | ۹۹٪ |
| 2025 | 2,167 | 2,161 | ۱۰۰٪ |
| 2026 | 2,340 | 741 | ۳۲٪ |

- از 8,221 جفت کلیددار، مبلغ 8,192 تا دقیقاً برابر است (`NetPrice = total × 10`).
- همه‌ی جفت‌ها در فروشگاه 4 هستند؛ هیچ سفارش سایتی در فروشگاه دیگری پیدا نشد.
- **سفارش‌های باسلام** (`wc-bslm-*`) هیچ‌کدام فاکتور کلیددار ندارند.

### 2026: فاکتورهای بی‌کلید

از 2026-04 حدود 1,450 فاکتور فروشگاه 4 (`EReceipt` و `ThirdPartyCoupon`) **هیچ** شماره‌ی تراکنش، شماره‌ی پیگیری یا توضیحی ندارند. ساعتشان اغلب `00:00` است، یعنی احتمالاً دستی ثبت شده‌اند. اینها را فقط با **مبلغ دقیق + فاصله‌ی ۰ تا ۲۱ روز** می‌شود حدس زد:

- 870 جفت یکتا (827 اسنپ‌پی جدید، 42 باسلام). پخش فاصله‌ی روزها همان شکل جفت‌های کلیددار را دارد (بیشترش ۲ تا ۷ روز)، پس حدس معقول است، ولی **قطعی نیست**.
- 251 فاکتور چند نامزد هم‌مبلغ دارند و 337 تا هیچ نامزدی.
- با این حدس، پوشش ماهانه‌ی 2026: فروردین تا مرداد ۵۴ تا ۸۱٪، شهریور و مهر ۸۹ تا ۹۴٪، آبان ۵۲٪، و آذر (دسامبر) ۲٪، چون فاکتورهای دسامبر هنوز ثبت نشده‌اند.

برای تطبیق قطعی 2026، باید شماره‌ی سفارش موقع ثبت فاکتور در راهکاران نوشته شود (مثلاً در `ThirdPartyCoupon.Number` یا `EReceipt.TrackingNumber`)، کاری که کد `Lara_webhook` می‌کند (`trackingNumber` = شماره سفارش).

## نکته‌های سرور

- روی سرور، سفارش‌ها در `wp_posts`/`wp_postmeta` هستند؛ `wp_wc_orders` (HPOS) خالی است.
- 20,272 سفارش از 2018 تا الان؛ چند سفارش تاریخ شمسی‌شده دارند (`1397-…`، `2648-…`) که باید جدا بررسی شوند.
