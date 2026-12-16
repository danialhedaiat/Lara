# محاسبه‌ی قیمت و موجودی از دیتابیس راهکاران (بدون `/price` و `/remainings`)

آخرین به‌روزرسانی: 2026-12-15

پیاده‌سازی: ریپوی [`lara_rahkaran_sync`](../lara_rahkaran_sync/) (ورکر، اسکریپت‌های Change Tracking در `sql/`).

هدف: سرویس sync قیمت و موجودی را مستقیم از دیتابیس راهکاران (`Lara_sg3`) بخواند و تغییرها را با **Change Tracking** بگیرد، تا دیگر به `ESales.svc/price` و `/remainings` نیاز نباشد. این سند فرمولی است که با مقایسه‌ی جدول‌ها و خروجی زنده‌ی API به دست آمد.

## روش آزمایش

- دیتابیس: بکاپ `Lara_sg3` از 2026-12-14 ساعت 22:00، ری‌استور روی SQL Server محلی.
- API زنده: `/price` (فروشگاه 4، `customerId=1`، تعداد 1) و `/remainings` (انبارهای 27، 18 و 4) برای **298 محصول**، در 2026-12-15 حدود 18:30 به وقت تهران، از داخل کانتینر `lara_fastapi` (آن موقع `lara_webhook`) روی سرور (فقط خواندن).
- نمونه: 150 محصولی که در یک سیاست تخفیف فعال هستند و 150 محصول تصادفی فروشگاه 4.
- **فاصله‌ی زمانی:** بکاپ حدود 20 ساعت قدیمی‌تر از جواب API است. هر اختلافی ممکن است فقط به خاطر تغییرهای همین فاصله باشد.

## نتیجه

| فیلد `/price` و `/remainings` | فرمول | درست |
| --- | --- | ---: |
| `fee` | آخرین لیست قیمت تأییدشده | **298 / 298** |
| `consumerFee` | `ConsumerFee` همان ردیف لیست قیمت | **298 / 298** |
| `discount` | **جمع** درصد سیاست‌های تخفیف خودکار فعال | **298 / 298** (با ورکر) |
| `remainings` | جمع سندهای انبار سال مالی جاری (وضعیت 1 و 2) | **846 / 894** جفت (محصول، انبار) |

### `fee` و `consumerFee`

```sql
-- برای هر محصول، ردیفِ برنده:
SELECT TOP 1 r.Fee, r.ConsumerFee
FROM RMS3.PriceListRetailProduct r
JOIN RMS3.PriceList pl ON pl.PriceListID = r.PriceListRef
WHERE r.ProductRef = @productId
  AND pl.State = 2                                  -- تأییدشده (1 = پیش‌نویس، 3 = بایگانی)
  AND pl.ValidFrom <= @now AND (pl.ValidTo IS NULL OR pl.ValidTo >= @now)
  AND (pl.IsEnterpriseWide = 1
       OR EXISTS (SELECT 1 FROM RMS3.PriceListRetailShop s
                  WHERE s.PriceListRef = pl.PriceListID AND s.RetailShopRef = 4))
  AND r.SettlementPolicyRef IS NULL AND r.SalesAreaRef IS NULL
  AND r.CustomerEntityGroupRef IS NULL AND r.ProductEntityGroupRef IS NULL
ORDER BY pl.ValidFrom DESC, pl.PriceListID DESC;
```

- `fee` = `ROUND(Fee)` (قیمت پیش از مالیات، ریال). `consumerFee` = `ConsumerFee` (با مالیات، ریال)؛ اگر خالی باشد API هم `null` می‌دهد (55 محصول نمونه).
- مالیات **محاسبه نمی‌شود**؛ در خود ردیف لیست قیمت ذخیره است. برای همین بعضی محصولات ۹٪ و بعضی ۱۰٪ دارند (لیست‌های قبل و بعد از تغییر نرخ). سیاست «مالیات» (`GNR3.BusinessPolicy` 113: ۱۰٪ برای همه به‌جز چند محصول) برای `/price` لازم نیست.
- **`State = 2` شرط اصلی است.** بدون آن فقط 201 از 269 درست بود.
- `RMS3.ProductPrice` (قیمت از پیش محاسبه‌شده برای هر فروشگاه) هم 259 از 269 درست بود؛ چند ردیف فروشگاه 4 آن از 2023 به‌روز نشده‌اند. **به آن تکیه نکن.**

### `discount`

`netOfFee = fee − discount` و `discount = fee × درصد ÷ 100`. درصد:

1. سیاست‌های `GNR3.BusinessPolicy` با `Type = 'Discount'`، `Status = 1`، `Enforcement = 1` (خودکار؛ `2` یعنی صندوق‌دار دستی انتخاب می‌کند، مثل تخفیف همکاران و تولد)، و `StartDate <= now < EndDate`.
2. که به فروشگاه 4 وصل‌اند: `RMS3.RetailShopPolicy` با `RetailShopRef = 4` یا `IsEnterpriseWide = 1`.
3. پارامتر سیاست (`GNR3.BusinessPolicyParameterAssociation` ← `BusinessPolicyParameter`) معمولاً «ProductRef گروه‌بندی‌شده» است با `EntityGroupingRef`.
4. ردیف‌های شرط (`BusinessPolicyCondition` با `Status = 0` ← `BusinessPolicyConditionRow`) ورودی را به‌صورت XML در `BusinessPolicyInputValue.Value` دارند (`Value="<EntityGroupID>"`) و خروجی را در `BusinessPolicyOutputValue.Value` (درصد).
5. محصول عضو گروه است اگر در `SLS3.ProductGroupMember` (`MemberID = ProductID`، `GroupRef = EntityGroupID`) باشد.
6. اگر دو سیاست **خودکار** (`Enforcement = 1`) هم‌زمان روی یک قلم اعمال شوند، درصدها **جمع** می‌شوند، همه روی همان `fee`. در فاکتورهای 2026 حدود ۸۰ قلم این‌طور بودند (مثلاً 392 با ۴۰٪ و 399 با ۲۰٪ = ۶۰٪). در عمل کسب‌وکار قبل از کمپین جدید سیاست قبلی را غیرفعال می‌کند (مثلاً بلک‌فرایدی، ۱۵٪ سینره را خاموش می‌کند)، پس این حالت کم پیش می‌آید.
   - تخفیف‌هایی که صندوق‌دار یا کد مشتری اضافه می‌کند (`Enforcement` 2 یا 4)، مثل **۲۰٪ پرسنلی (287)**، **پشت‌سرهم** حساب می‌شوند: روی مبلغ بعد از تخفیف خودکار. با ۱۵٪ سینره: ۱۰۰ → ۸۵ → ۶۸ (یعنی ۳۲٪، نه ۳۵٪). در 758 از 818 قلمی که هر دو را داشتند همین بود؛ ۶۰ قلم باقی‌مانده ۲۰٪ روی مبلغ اولیه گرفته‌اند و دلیلش معلوم نیست.
   - این تخفیف‌ها به مشتری بستگی دارند و جزو قیمت فروشگاه نیستند؛ `/price` هم آن‌ها را نمی‌دهد. اگر سایت روزی کد پرسنلی را بپذیرد، باید در checkout روی مبلغ بعد از تخفیف اعمال شود.
   - (اصلاح: قبلاً نوشته بودم «5,101 از 5,102 قلم جمع می‌شوند». آن عدد تخفیف‌های دستی و پرسنلی را هم شمرده بود و نتیجه‌گیری‌اش غلط بود.)
7. محصولی که لیست قیمت معتبر ندارد (`fee = 0`) تخفیف هم ندارد.
8. گروه انحصاری سیاست‌ها (`RMS3.BusinessPolicyGroup`) فقط یک ردیف غیرفعال از 2022 دارد؛ اگر فعال شود، قاعده‌ی جمع برای اعضایش صدق نمی‌کند.

سه موردی که اول جور درنمی‌آمدند (18652، 18781، 35585) محصول‌هایی بودند که لیست قیمت معتبر ندارند (`fee = 0`)؛ با قاعده‌ی ۷ حل شدند. همین‌طور شرط تاریخ خود «شرط» (`BusinessPolicyCondition.StartDate/EndDate`) هم باید با تاریخ ردیف در نظر گرفته شود.

پیچیدگی‌هایی که این نمونه نداشت و باید جدا امتحان شوند: سیاست‌های مبلغی (`CalculationMethod = 1`)، شرط‌های چندپارامتری (مثلاً گروه مشتری یا مبلغ سند)، و تخفیف روی خود ردیف لیست قیمت.

### `remainings`

```
موجودی (محصول، انبار) = Σ MajorUnitQuantity × (Direction = 1 ? +1 : −1)
  روی LGS3.InventoryVoucherItem ⨝ LGS3.InventoryVoucher (StoreRef = انبار، FiscalYearRef = سال جاری، State IN (1, 2))
  ⨝ LGS3.InventoryVoucherSpecification (Direction: 1 ورود، 2 خروج)
  محصول ← قطعه: SLS3.Product.PartRef = InventoryVoucherItem.PartRef
```

- با `State IN (1, 2)`: 846 از 894 درست. با همه‌ی وضعیت‌ها 831، فقط `2`: 718.
- کم کردن فروش‌های صندوق که هنوز به انبار نرفته‌اند (`RMS3.InvoiceItem` بدون ردیف در `RMS3.InventoryIntegrationItem`) نتیجه را **بدتر** کرد (819). یعنی یا `/remainings` آن‌ها را کم نمی‌کند، یا (محتمل‌تر) در این ۲۰ ساعت به انبار رفته‌اند. نامعلوم.

## قدم بعد: مقایسه در یک لحظه

برای نتیجه‌ی قطعی، درست هم‌زمان با گرفتن بکاپ (یا روی سرور تست راهکاران، مستقیم روی دیتابیس) `/price` و `/remainings` را برای چند هزار محصول بگیر و همین مقایسه را تکرار کن. اسکریپت‌ها: فرمول‌های بالا؛ API از `RahkaranClient.get_prices` و `get_remainings` در `Lara_fastapi/app/services/rahkaran.py`.

## Change Tracking

اسکریپت‌ها در [`lara_rahkaran_sync/sql/`](../lara_rahkaran_sync/sql/):

| فایل | کار |
| --- | --- |
| `01-enable.sql` | روشن کردن CT روی دیتابیس (نگهداری ۳ روز) و 24 جدول قیمت و موجودی؛ چند بار اجرا شدنش بی‌خطر است |
| `02-status.sql` | جدول‌های ردیابی‌شده، `min_valid_version` و نسخه‌ی فعلی |
| `03-read-changes-example.sql` | نمونه‌ی خواندن تغییرها با `CHANGETABLE` داخل تراکنش `SNAPSHOT` |
| `99-disable.sql` | خاموش کردن کامل |

- روی `Lara_sg3` محلی اجرا و تست شد (2026-12-15): یک `UPDATE` روی `RMS3.ProductPrice` در `CHANGETABLE` با `SYS_CHANGE_OPERATION = U` و ماسک ستون `ConsumerFee` دیده شد.
- **CT مقدار را مقایسه نمی‌کند.** `UPDATE ... SET x = x` هم «تغییر» ثبت می‌شود؛ ورکر باید مقدار جدید را با قبلی مقایسه کند.
- **CT تغییر زمان‌دار را نمی‌بیند.** شروع و پایان تخفیف‌ها (`StartDate`/`EndDate` سیاست‌ها و `ValidFrom`/`ValidTo` لیست قیمت) بدون تغییر ردیف اتفاق می‌افتد؛ ورکر باید برای این زمان‌ها خودش زمان‌بندی کند.
- ترتیب اجرا: محلی ← سرور تست راهکاران ← سرور اصلی. کاربری که اجرا می‌کند باید `ALTER` روی دیتابیس داشته باشد (`db_owner`). کاربر ورکر فقط `SELECT` و `VIEW CHANGE TRACKING` روی همین جدول‌ها لازم دارد.
- **چرا CT و نه trigger به دیتابیس دوم:** trigger داخل تراکنش خود راهکاران اجرا می‌شود؛ اگر خطا بدهد یا کند شود، ثبت فاکتور صندوق‌ها خطا می‌دهد یا کند می‌شود، و به‌روزرسانی نسخه‌ی راهکاران ممکن است trigger را بشکند یا پاک کند. CT جزو خود SQL Server است، روی تراکنش راهکاران فقط یک نوشتن کوچک داخلی اضافه می‌کند و خطای ما هیچ‌وقت به راهکاران برنمی‌گردد.
