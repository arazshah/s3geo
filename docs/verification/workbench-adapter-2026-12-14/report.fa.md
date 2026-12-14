> گزارش تاریخی این مرحله؛ وضعیت جدید و محدودیت‌های انتشار در [گزارش تحویل 0.8.0](../release-0.8.0-2026-12-14/README.fa.md) ثبت شده است.

# وضعیت adapter — ۲۰۲۶-۱۲-۱۴

نسخه محلی اتصال در ریپوی S3Geo اضافه شد؛ checkout هسته و استقرار زنده تغییر نکردند. این گزارش پذیرش عمومی یا تکمیل همه امکانات پلتفرم نیست.

## پیاده‌سازی

- قرارداد `/api/spatial` روی نشست، CSRF، PostgreSQL، صف job و StorageService موجود. شناسه مرورگر فقط پس از تطبیق owner/project پذیرفته می‌شود؛ inline data/path و هویت ادعایی مرورگر authority نیستند.
- پروژه، upload، data sources، preview، دانلود، history، result، map layers و output manifest به مدل فعلی نگاشت شدند. آپلود از منطق مشترک quota و storage استفاده می‌کند.
- query برای چهار عملیات allowlisted موجود به job پایدار وصل می‌شود؛ idempotency بر اساس request ID، انتظار حداکثر ۲۵ ثانیه و بررسی مجدد نشست پیش از پاسخ. timeout job را تکرار نمی‌کند؛ نتیجه از History بازیابی می‌شود.
- preview در subprocess دارای محدودیت حافظه و زمان، با ظرفیت یک درخواست برای هر کاربر و دو درخواست در مجموع اجرا می‌شود. کار sync query و خواندن نتیجه خارج از event loop است.
- همان archive اصلی 0.8.0 با SHA256 ثابت دریافت می‌شود. fetch، manifest/version/commit/dirty، موجودی فایل‌ها، hash assetها و مسیرهای archive را کنترل می‌کند. bundle هسته تغییر نمی‌کند.
- shell اختیاری `/live` با `S3GEO_WORKBENCH_ARTIFACT_DIR` مسیر پوشه استخراج‌شده فعال می‌شود. bootstrap جدا قبل از mount، نشست/CSRF و callback 401/403 را فراهم می‌کند؛ ورود در تب دیگر انجام می‌شود تا workbench باز بماند. هیچ service key به مرورگر داده نمی‌شود.
- package و artifact در lockهای محلی 0.8.0/قرارداد1.0.0 قفل شدند. این قفل به معنی deploy یا پذیرش production نیست.

## شواهد واقعی

- `126 passed, 4 warnings` برای `services/public_api/tests tests` با PyPI0.8.0، PostgreSQL UTF-8 مستقل و artifact واقعی؛ بدون skip. هشدارها از rasterio هستند.
- ۱۱ آزمون فرانت‌اند S3Geo موفق.
- Chromium در عرض 1280 و375 با **artifact اصلی و gateway واقعی**: mount پنج ابزار، پروژه، آپلود، preview، دانلود، منع عملیات global، CSRF نامعتبر و پایان نشست موفق. callback issuer و هویت در fixture محلی هستند؛ OIDC زنده آزموده نشده است. درخواست‌های CRUD با fetch مرورگر انجام شدند؛ تمام فرم‌ها تعاملی آزموده نشده‌اند.
- آزمون centroid از gateway تا اجرای واقعی core، ذخیره artifact و دانلود GeoJSON موفق؛ worker در این آزمون محلی به‌صورت callback انجام می‌شود و اثبات supervisor کانتینری نیست.
- بازبینی امنیت اولیه دو یافته availability داشت: parse preview در process API و sync IO در event loop. هر دو اصلاح شدند؛ نتیجه بازبینی مجدد جدا ثبت خواهد شد.

لاگ‌ها کنار این فایل‌اند. fixtureهای مرورگر در `tests/browser/` فقط برای محیط آزمون هستند؛ مسیرهای ثابت `/tmp/s3geo-adapter-browser` و پورت8449 دارند، نشست آزمایشی تولید می‌کنند و نباید به production منتقل شوند. Playwright در `/tmp/s3geo-adapter-browser/node_modules` نصب شده بود؛ `workbench_check.cjs` را برای اجرا کنار آن کپی کنید.

## باقی‌مانده‌های صریح

- Natural-language planning هنوز تا ساخت gateway سهمیه مدل بسته است؛ queryهای خارج از عملیات قطعی فعلی HTTP503 روشن می‌گیرند. سهمیه token/هزینه، مدل واقعی، preview/retry accounting و supervisor/sandbox کامل ساخته نشده‌اند.
- تغییر config/plugin/weights و connector خارجی سمت سرور403 است. تغییر metadata منبع و feedback هم فعلاً بسته‌اند؛ وجود route به معنی پیاده‌سازی این قابلیت‌ها نیست. فهرست plugin فعلاً inventory محاسبات امن را نشان می‌دهد.
- فایل بالای64MiB نیازمند sink میزبان است؛ sink streaming مرورگر هنوز اضافه نشده است. download سرور streaming است، اما fallback اصلی frontend سقف64MiB دارد.
- پارس‌پک واقعی از داخل این adapter آزمایش نشده؛ آزمون‌ها از storage محلی خصوصی استفاده کردند. SMTP/ورود واقعی مالک، همه فرم‌های UI، runtime تحت sandbox و آزمون LLM واقعی باز هستند.
- مسیر `/live` opt-in محلی است؛ تنظیم Nginx، image کامل حاوی archive و compose برای سوییچ دامنه به این shell هنوز تغییر نکرده‌اند. هیچ build/release/push/merge/deploy انجام نشده است.

## اقدام کاربر

برای آزمون نهایی ورود، SMTP مورد تأیید مالک باید در Secrets تنظیم شود؛ رمز در چت ارسال نشود. فعلاً برای ادامه کدنویسی adapter، اقدام خارجی ضروری نیست. فعال‌کردن مدل مرکزی و تعیین سهمیه هر کاربر پس از تکمیل gateway مربوطه انجام شود؛ صرف قرار دادن API key، مسیر مدل فعلی این adapter را فعال نمی‌کند.

## اجرای محلی

1. `python deploy/fetch-workbench.py /tmp/s3geo-workbench-080`
2. نصب وابستگی‌های lock و `smart_spatial_system==0.8.0` در venv مجزا.
3. تنظیم `S3GEO_WORKBENCH_ARTIFACT_DIR=/tmp/s3geo-workbench-080` روی API محلی؛ session/DB محلی طبق تنظیمات موجود لازم است.
4. آزمون: `PYTHONPATH=services/public_api S3GEO_TEST_DATABASE_URL=<isolated UTF8 database> S3GEO_TEST_WORKBENCH_ARTIFACT=/tmp/s3geo-workbench-080 python -m pytest services/public_api/tests tests -q`.
5. برای fixture مرورگر، ایجاد TLS محلی در `/tmp/s3geo-adapter-browser`، سپس اجرای `tests/browser/workbench_host.py` و کپی/اجرای `workbench_check.cjs` در پوشه نصب Playwright؛ این fixture جای ورود واقعی را نمی‌گیرد.

بازبینی مجدد امنیت: APPROVED برای رفع دو یافته و ادامه آزمون محلی؛ یافته مسدودکننده تازه مشاهده نشد. این تأیید، پذیرش عمومی یا supervisor را اثبات نمی‌کند.

بازبینی کد Gate3.5 دو ناسازگاری در inventory افزونه‌ها یافت: capability string به جای object مورد انتظار UI و enabled ثابت. آزمون قرارداد ابتدا شکست خورد؛ پس از اصلاح projection و وضعیت مبتنی بر policy، suite نهایی **۱۲۶ موفق، ۴ هشدار** شد. قابلیت‌های بیرون چهار عملیات فعلی با دلیل انگلیسی unavailable معرفی می‌شوند. لاگ RED و GREEN ثبت است.


## الحاقیه بسته‌بندی UI

بسته‌بندی archive اصلی در image API، routing دامنه live و sink دانلود streaming اکنون در کد اضافه شده‌اند. وضعیت و محدودیت‌های دقیق در [گزارش تکمیلی](live-ui-packaging.md) ثبت است؛ بندهای قبلی درباره نبود این سه پیاده‌سازی وضعیت پیش از این تغییر را توصیف می‌کنند. آزمون متمرکز با PostgreSQL و artifact واقعی: ۲۴ موفق. مسیر fallback دانلود به Download Manager مرورگر واگذار می‌شود و لغو آن از داخل برنامه تضمین نمی‌شود. این الحاقیه تأیید deploy، SMTP یا سهمیه مدل نیست.
