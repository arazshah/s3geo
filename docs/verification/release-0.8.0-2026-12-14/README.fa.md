# تحویل یکپارچه 0.8.0 — نامزد انتشار ۲۰۲۶-۱۲-۱۴

این سند وضعیت جدید را جایگزین محدودیت‌های تاریخی گزارش‌های پذیرش اولیه می‌کند. منابع هسته تغییر نکردند. کاربر تکمیل، مرج و دیپلوی را صریحاً مجاز کرده است.

## تغییرات قابل انتشار

- فرانت اصلی upstream0.8.0 در image API با checksum و commit ثابت بسته‌بندی می‌شود؛ live.s3geo.com/ همان رابط را می‌گیرد. سایت اصلی و حساب/ادمین رابط خودشان را نگه می‌دارند. لینک‌های Open workbench به دامنه live اشاره می‌کنند.
- gateway نشست/CSRF/owner، پروژه، upload، preview محدود در subprocess، download، history، result، map و output را به مدل پایدار محصول وصل می‌کند. مسیرهای global/config/connector خطرناک همچنان403 صریح هستند، نه موفقیت صوری.
- برنامه‌ریزی مدل با provider معتبر و policy فعال از صف اجرا می‌شود؛ هر درخواست HTTP واقعی مدل، preview، repair و تست مدیر از سهمیه روزانهٔ **تعداد فراخوانی** مصرف می‌کند. شکست/ابهام نیز شارژشده می‌ماند. این واحد token یا هزینه نیست. quota اتمیک و ماندگار است؛ browser هویت سهمیه را تعیین نمی‌کند.
- download sink جریان بالای64MiB را پشتیبانی می‌کند. مسیر native در صورت نبود FileSystemAccess به Downloads مرورگر می‌سپارد؛ لغو/پیشرفت پس از handoff در اختیار مرورگر است و completion برنامه تضمین نمی‌شود.
- SMTP/LLM/S3 در پنل مالک، write-only و رمزگذاری‌شده‌اند. پروفایل‌های S3 قدیمی از runtime به snapshot رمزگذاری‌شده وارد می‌شوند؛ objectهای قبلی مقصد/credential سابق خود را حفظ می‌کنند. service identity فقط از bootstrap مورد اعتماد وارد می‌شود و به مرورگر برنمی‌گردد.
- ذخیره SMTP با اعمال به Keycloak فرق دارد: action صریح، revision، audit و وضعیت sync وجود دارد. issuer ثابت و redirect ممنوع‌اند. sync موفق، اثبات تحویل ایمیل نیست.

## اعتبارسنجی پیش از انتشار

بازبینی مستقل امنیت: APPROVED با9 آزمون متمرکز. بازبینی مستقل کد Gate3.5: ACCEPT بدون blocker. suite نهایی محلی153passed/4warnings است؛ نتیجه CI باید جداگانه بررسی شود. UI13passed و build/lint موفق. image واقعی Nginx routing و asset/shell روی live در شبکه آزمایشی تأیید شد. آزمون stream واقعی65MiB، لغو و fallback اجرا شده؛ permission واقعی FileSystemAccess هنوز در همه مرورگرها تضمین‌شده نیست.

SMTP واقعی با t1.mail.chabokan.net587 STARTTLS و no-reply@postgis.ir: TLS و authentication موفق. smtpServer روی realm محصول اعمال و مقادیر غیرمحرمانه بازخوانی شدند؛ verifyEmail فعال باقی ماند. هیچ ایمیل آزمایشی توسط عامل ارسال نشد؛ ورود/OTP و دریافت ایمیل با مالک است. رمز admin موقت و UPDATE_PASSWORD/CONFIGURE_TOTP باقی است؛ هیچ رمز واقعی در repo/log نیست.

## حدود این انتشار

این انتشار رابط اصلی و کنترل عملیاتی آن را وصل می‌کند؛ اعلان تکمیل همه ایده‌های نقشه‌راه نیست. اشتراک خصوصی بین کاربران و library/versioning کامل، sandbox کانتینری پویا برای registry آزاد، connectorهای خارجی و مدیریت محتوای کامل هنوز جزو کارهای بعدی‌اند؛ هیچ مجوز وسیع یا endpoint خام برای پوشاندن نبود آن‌ها باز نشده است. اجرای کنونی allowlist محاسباتی و workspace خصوصی job است و OS sandbox کامل معرفی نمی‌شود. سرویس خارجی LLM با اعتبارنامه واقعی هنوز smoke نشده؛ آزمون provider از fixture HTTP واقعی محلی استفاده کرده است.

## rollout و rollback

CI باید wheel PyPI و archive دقیق را verify، suiteها و imageها را بسازد. rollout فقط resource S3Geo uuid wuo9zzslemzb8cwuzwx9obgy (شناسه اجرایی از کد release، نه متن) را تغییر می‌دهد؛ سرویس‌های دیگر دست‌نخورده‌اند. مقدار ضروری S3GEO_WORKBENCH_ARTIFACT_DIR=/opt/s3geo/workbench است. migrationها افزایشی‌اند؛ schemaها حذف یا ستون داده‌ای عوض نمی‌شوند. rollback image قبلی8071921b39cd01d54ce19662f883343078b59614 است؛ جدول‌های افزوده باقی می‌مانند، S3objectها حذف نمی‌شوند. در خطای سلامت، ورود یا نشت داده، rollout باید متوقف/برگردانده شود. bootstrap یک‌باره بعد از موفقیت حذف خواهد شد.
