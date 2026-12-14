> گزارش تاریخی این مرحله؛ وضعیت جدید و محدودیت‌های انتشار در [گزارش تحویل 0.8.0](release-0.8.0-2026-12-14/README.fa.md) ثبت شده است.

# گزارش مستقل تحویل هسته 0.8.0

تاریخ بررسی: ۲۰۲۶-۱۲-۱۲. شاخه S3Geo: `codex/integrated-platform-live`.

**تصمیم: اصالت انتشار تأیید شد؛ پذیرش اتصال کامل به S3Geo معلق است (HOLD).** هیچ ایراد مسدودکننده‌ای در artifact منتشرشده یا regression فعلی پیدا نشد، اما معیارهای اختصاصی اتصال رابط اصلی به S3Geo هنوز اجراشدنی نیستند، چون adapter آن ساخته نشده است. بنابراین این گزارش تحویل را «پذیرفته‌شده برای S3Geo» اعلام نمی‌کند. مطابق درخواست این مرحله، lockهای فعال، کد محصول، هسته مستقل و استقرار زنده تغییر نکردند.

## مشخصات تأییدشده

| مورد | مقدار |
|---|---|
| PyPI | `smart_spatial_system==0.8.0`؛ نصب واقعی از index در venv تمیز |
| Tag | `v0.8.0`؛ annotated tag به commit زیر resolve شد |
| Commit | `f76faf99133c50e51c688c1bb8dbc7590b5f5a1d` |
| قرارداد | `1.0.0` |
| SHA-256 فرانت‌اند | `fb3a0ebfdb58aa591a323bf2b3ff95d3ee7f31e482b3626ecaf54d86cad80ae0` |
| SHA-256 wheel | `c0d2c236583d272952b4980099b7f952bc1c09fa41e09d9e192d14edfebbb80d` |
| workflow انتشار | `48990205853`؛ `completed/success` روی همین commit |

منابع مستقیم: [PyPI](https://pypi.org/project/smart-spatial-system/0.8.0/)، [Release](https://github.com/arazshah/smart_spatial_system/releases/tag/v0.8.0)، [workflow](https://github.com/arazshah/smart_spatial_system/actions/runs/48990205853)، [archive فرانت‌اند](https://github.com/arazshah/smart_spatial_system/releases/download/v0.8.0/smart-spatial-system-0.8.0-frontend.tar.gz).

آرشیو فرانت‌اند جدا از wheel دریافت شد؛ hash فایل فشرده با مقدار تحویل و `SHA256SUMS` تطبیق داشت. تمام memberها فایل عادی با مسیر نسبی امن بودند؛ استخراج با data filter انجام شد. manifest بیرونی و داخلی برابرند: هر دو نسخه `0.8.0`، قرارداد `1.0.0`، commit دقیق و `dirty=false`. موجودی کامل فایل‌ها و hash هر پنج asset بررسی شد؛ فایل اضافه یا غایب نبود. build مستقل سورس همان tag، هر پنج asset را با همان hash بازتولید کرد. پوشه dist تحویلی برای آزمون مرورگر دست‌کاری نشد؛ build در پوشه جدا بود.

مستندات integration، API matrix، schema، migration و validation از tag ثابت دریافت و با پیاده‌سازی فعلی تطبیق داده شدند. رسید URL مبتنی بر commit و hash محتوا در `core-0.8.0/source-receipts.json` است. داده‌های ساختاریافته نتیجه در `core-0.8.0/acceptance.json` ثبت شده‌اند؛ این فایل lock اجرایی نیست.

## آزمون‌های مستقل این بررسی

| آزمون | نتیجه و حدود اثبات |
|---|---|
| نصب تمیز PyPI با extrasهای raster/postgis/mcp/dev و `pip check` | موفق؛ importهای api/orchestrator/core از site-packages همان venv، نه checkout هسته |
| smoke wheel نصب‌شده از بیرون checkout | موفق: auth، project، upload/preview، config بسته، query و restart history |
| آزمون‌های قرارداد روی wheel نصب‌شده | **۹ موفق**؛ auth/policy همه مسیرهای غیرعمومی، هویت جعلی مرورگر، runtime policy، connector preview، mount/root_path، باینری 8 MiB و Range، preview برداری 12000 feature، دو worker هم‌زمان و restart |
| `npm ci --ignore-scripts` روی سورس tag در `/tmp` | موفق؛ npm هنگام نصب صفر vulnerability گزارش کرد |
| `npm test` فرانت‌اند | **۶۲ موفق در ۷ فایل**؛ شامل transport، auth، download و guardهای build |
| `npm run lint` | صفر خطا؛ **۵ هشدار** dependency hook React موجود در upstream |
| `npm run build` | موفق؛ هشدار import ایستا/پویا؛ hash خروجی برابر archive منتشرشده |
| اجرای verifier روی **dist تحویلی** | موفق در `1280×900` و `375×812`؛ پنج ورودی Projects، Data Sources، History، Plugins و Settings و نبود متن ثابت فارسی در نمای بررسی‌شده |
| چهار سناریوی مرورگر تحویلی | **۴ موفق**؛ query/outputs با 401/403، cookie و CSRF آزمایشی، حفظ draft و نتیجه در دسکتاپ و موبایل؛ gateway این آزمون mock است |
| نصب dependency lock فعلی S3Geo در همان venv، سپس `pip check` | موفق؛ ناسازگاری dependency تشخیص داده نشد |
| suite فعلی `services/public_api/tests tests` با core نصب‌شده 0.8.0 و PostgreSQL مستقل UTF-8 | **۱۰۷ موفق، بدون skip، ۴ هشدار rasterio**؛ شامل اجرای واقعی چندمرحله‌ای برداری و NDVI با پاسخ ثابت مدل، مالکیت، نشست/CSRF، MCP و storage آزمایشی |

فرمان regression:

```bash
PYTHONPATH=services/public_api \
S3GEO_TEST_DATABASE_URL=postgresql://araz@127.0.0.1:55483/s3geo_acceptance \
OPENBLAS_NUM_THREADS=1 \
/tmp/s3geo-core-080-acceptance/venv/bin/python -m pytest services/public_api/tests tests -q
```

آزمون‌های wheel از سه فایل آزمون release در پوشه‌ای بیرون source کپی و بدون conftestِ واردکننده سورس اجرا شدند. این تکرار مستقل آزمون‌های تحویلی است؛ آزمون اختصاصی استقرار S3Geo محسوب نمی‌شود. suite کامل ۲۶۸۸تایی هسته در این بررسی تکرار نشد؛ عدد آن فقط ادعای گزارش upstream است.

اجرای نخست regression، ۳۱ شکست و ۷۶ موفق داشت. علت محیطی اثبات شد: `initdb --no-locale` پایگاه موقت را `SQL_ASCII` ساخته بود؛ psycopg متن را bytes برمی‌گرداند و Unicode نیز خطا داشت. با ساخت دیتابیس UTF-8 از template0، بدون تغییر هیچ کد یا آزمونی، هر ۱۰۷ آزمون موفق شد. لاگ اجرای اولیه و نهایی هر دو نگه داشته شده‌اند. اجرای اولیه TestClient داخل sandbox نیز معطل ماند؛ اجراهای موفق فوق با مجوز اجرای محلی خارج از آن محدودیت انجام شدند و اجرای معطل شاهد موفقیت محسوب نشده است.

لاگ‌ها و دو freeze محیط اولیه PyPI و محیط سازگار با lock فعلی S3Geo در پوشه `core-0.8.0/` کنار گزارش‌اند. این بررسی از credential واقعی کاربران یا پارس‌پک در آزمون‌های محلی استفاده نکرد.

## شکاف‌های واقعی adapter و تصمیم اجرایی

۱. **قرارداد query یکسان نیست.** `resources.py` فعلی ورودی `Submission` با dataset IDs و idempotency را می‌گیرد و job با HTTP 202 برمی‌گرداند؛ رابط هسته `query/inputs/request_id` و پاسخ نتیجه با status/output/layers را انتظار دارد. تغییر base URL به‌تنهایی کار نمی‌کند. adapter باید اجرای محدود و قابل رهگیری را به job موجود وصل کند و پاسخ واقعی را در schema مورد انتظار ارائه دهد؛ retry خودکار mutation ممنوع است. صف و الگوریتم موجود بازنویسی نمی‌شوند.

۲. **project/upload/history/output نیاز به projection دارند.** مدل فعلی S3Geo UUID، مالکیت، داده PostgreSQL و objectهای S3 دارد؛ هسته `project_id`، `upload_id`، `request_id` و manifest دیگری دارد. بخش مهم عملیات موجود است، اما `/requests/*`، `/uploads/*/file`، preview JSON و downloadهای هسته مستقیم به مسیرهای فعلی وصل نیستند. mapping صریح ID و version، metadata سازگار، نام فایل امن و streaming از StorageService لازم است. raw path و object key به مرورگر داده نمی‌شود.

۳. **bootstrap نشست و احیای ورود هنوز به artifact اصلی متصل نیست.** session امن `__Host-s3geo`، CSRF و OIDC در S3Geo موجودند؛ باید پیش از mount به `__SMART_SPATIAL_HOST__` وصل شوند، تمام درخواست‌ها از gateway یکسان بگذرند و 401/403 draft یا نتیجه را پاک نکند. کلید سرور در browser/build/localStorage/URL قرار نمی‌گیرد. تأیید ایمیل طبق تصمیم قبلی دور زده نمی‌شود؛ SMTP برای ورود واقعی مالک باقی است.

۴. **مرز worker فعلی برای همه endpointهای رابط کافی نیست.** executor فعلی یک subprocess محدود برای هر job با allowlist محاسباتی دارد؛ worker context کامل برای پروژه/upload/history/config/state/weights/reports/cache نمی‌سازد. factory جدید ابزار مناسبی برای این کار است، اما supervisor با cwd/env ثابت، mount خصوصی، filesystem/egress/DB role و محدودیت منابع باید در میزبان پیاده و آزموده شود. process جدا اثبات sandbox نیست.

۵. **policy کاربر و سیاست مرکزی باید تفکیک شوند.** admin settings و MFA/audit موجود قابل استفاده‌اند. plugin config عمومی فقط سه schema allowlist دارد؛ سایر configها server-managed هستند. تغییر plugins/weights/provider برای کاربر عادی مجوز سراسری ایجاد نمی‌کند. مسیرهای raw config/runtime و status query باید سمت سرور کنترل شوند. اتصال URL/WFS/PostGIS تا وقتی sandbox و egress قابل اعمال نیستند صریحاً deny می‌شود؛ UI غیرفعال جای policy نیست.

۶. **storage و سهمیه مدل باید در مسیر کامل قرار بگیرند.** adapter خصوصی S3 و quota فضای ذخیره در S3Geo موجودند؛ آزمون موفق قبلی پارس‌پک جای آزمون همین رابط جدید نیست. فایل‌ها، نسخه‌ها، خروجی‌ها و provenance باید به همان مالکیت متصل شوند. provider فعلی مستقیم از executor استفاده می‌شود؛ gateway سهمیه مرکزی، رزرو/تسویه مصرف و حساب‌کردن preview/retry هنوز برای رابط اصلی ساخته نشده است. پاسخ ثابت مدل در regression، سرویس LLM واقعی را اثبات نمی‌کند.

ماتریس جامع ۴۵ عملیات، ۴۳ تابع client و ۲۷ مؤلفه در [ماتریس خوانا](core-0.8.0/adapter-matrix.fa.md) و [JSON](core-0.8.0/adapter-matrix.json) است. ۱۱ مؤلفه در App یا وابستگی‌های آن فعال‌اند؛ ۱۶ مؤلفه در baseline اصلی mount نشده‌اند. این محدودیت upstream مستند است؛ نباید آن‌ها را حذف‌شده یا دارای پذیرش مرورگر معرفی کرد. اختلاف نام placeholderها در ارزیابی مسیرها نرمال شده است؛ این مقایسه صرفاً شکل مسیر را نشان می‌دهد، نه سازگاری feature/schema.

## معیارهای باقی‌مانده و نتیجه قفل‌گذاری

آزمون اختصاصی S3Geo برای نشست معتبر/منقضی و CSRF نامعتبر از داخل UI اصلی، preview و دانلود بزرگ از پارس‌پک، منع مستقیم config/weights/runtime، دو context تحت supervisor واقعی، همه فرم‌های پنل‌ها، provider واقعی و سهمیه کاربر **اجرا نشده‌اند**. علت، نبود adapter کامل و در مورد ورود مالک، SMTP معوق است. نتیجه این موارد skip/pass صوری ثبت نشده؛ `not_run` است.

در این مرحله به سیشن هسته درخواست تغییر تازه‌ای لازم نیست؛ مانع مشاهده‌شده در لایه اتصال میزبان است. مرحله بعد ساخت adapter در محیط محلی/آزمایشی با همین artifact تأیید اصالت‌شده و اجرای معیارهای بالا است. این کار جزو گزارش اولیه فعلی انجام نشد.

پس از رفع موارد و پذیرش واقعی، `core.lock.json` باید نسخه، commit و checksum wheel PyPI را قفل کند؛ fetch فعلی که از Git wheel می‌سازد نیز باید مصرف wheel تأییدشده را اعمال کند. `deploy/frontend.lock.json` باید URL نسخه‌دار و hash archive را قفل و دانلود/استخراج را امن بررسی کند؛ قرارداد `1.0.0` در lock ثبت شود. `settings.core_version` فعلی `0.7.0` نیز آن زمان باید با نسخه نصب‌شده هماهنگ شود تا metadata اشتباه ندهد. اکنون هیچ‌کدام تغییر نکرده‌اند.

این تصمیم به معنی رد اصالت یا خرابی release نیست؛ به معنی بازماندن دروازه پذیرش S3Geo است. هیچ deploy، تغییر Coolify/DNS/Secrets، merge یا انتشار image در این بررسی انجام نشد؛ checkout هسته و دو فایل تغییرکرده قبلی کاربر دست‌نخورده‌اند.

## بازبینی مستقل گزارش

بازبین Gate 3.5 به‌صورت خواندنی، checksum/manifest/assets و build بازتولیدشده، لاگ آمار ۹/۶۲/۴/۱۰۷ آزمون، ماتریس ۴۵ عملیات، شکاف‌های کد adapter و تغییرنکردن lockها را مستقل کنترل کرد. نتیجه: **ACCEPT برای صحت گزارش، HOLD برای پذیرش اتصال S3Geo**؛ ایراد مهمی پیدا نشد. PostgreSQL موقت پس از آزمون‌ها خاموش شد و فرایندهای معطل اولیه متوقف شدند.
