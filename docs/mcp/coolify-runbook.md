# استقرار S3Geo در Coolify مشترک

وضعیت: کاندید آزمایش staging، نه انتشار تأییدشدهٔ تولید. دامنه و OAuth واقعی هنوز آزموده نشده‌اند؛ شواهد build محلی imageها و تست‌ها در qa-report و implementation-progress ثبت می‌شوند. ظرفیت آزاد سرور و تنظیمات Coolify از این محیط مشاهده نشده‌اند.

## ۱. مرز و جداسازی

یک resource جدید از `arazshah/s3geo` با `compose.coolify.yaml` بسازید؛ resource پروژهٔ دیگری reuse نشود. project name یکتا بماند. شبکه و volume فقط در محدودهٔ compose project هستند؛ پورت میزبان، container_name یا volume/network external نداریم. API و worker و دو PostgreSQL دامنهٔ عمومی نگیرند.

- frontend پورت داخلی 80: دامنه‌های `https://s3geo.com` و `https://mcp.s3geo.com`.
- identity پورت داخلی 8080: `https://auth.s3geo.com`.
- TLS در پراکسی Coolify؛ DNS هر سه آدرس به ورودی صحیح سرور.
- تنظیم شبکه‌های پروژه‌های دیگر، reverse proxy سراسری، firewall و پورت‌های 80/443 تغییر نکند.
- هیچ `prune`، stop سراسری، حذف volume یا `down -v` در این راهنما لازم نیست.

حدود مجموع حافظهٔ سرویس‌های ماندگار نزدیک 4.5 GiB است؛ این حدود رزرو ظرفیت یا تضمین بی‌اثری نیستند. فضای آزاد دیسک، رشد PostgreSQL، log، runtime و backup نیز حساب شود. build image در CI مستقل ترجیح دارد؛ build روی میزبان مشترک فشار runtime limits را رعایت نمی‌کند. در صورت کمبود ظرفیت، نصب روی این میزبان مناسب نیست.

## ۲. متغیرهای اختصاصی

از `.env.coolify.example` فقط نام متغیرها را بردارید و مقدار واقعی را در Environment/Secrets همین resource بگذارید. فایل واقعی به git نرود.

| متغیر | مقدار |
|---|---|
| S3GEO_ISSUER | `https://auth.s3geo.com/realms/s3geo` |
| S3GEO_AUDIENCE | `https://mcp.s3geo.com/mcp` |
| S3GEO_AUTH_ORIGIN | `https://auth.s3geo.com` |
| S3GEO_DB_PASSWORD | رمز تصادفی اختصاصی PostgreSQL محصول |
| S3GEO_IDENTITY_DB_PASSWORD | رمز متفاوت برای PostgreSQL هویت |
| S3GEO_IDENTITY_ADMIN | نام bootstrap مدیر Keycloak |
| S3GEO_IDENTITY_ADMIN_PASSWORD | رمز تصادفی bootstrap |
| S3GEO_WEB_CLIENT_SECRET | secret تصادفی کلاینت وب؛ در backend و import realm یکسان |
| S3GEO_SESSION_KEY | کلید Fernet معتبر؛ با تعویض آن نشست‌های قبلی خوانده نمی‌شوند |
| S3GEO_TRUSTED_PROXY_CIDR | IP/subnet دقیق پراکسی Coolify متصل به frontend؛ طبق بخش اصلاحات نهایی |
| S3GEO_TOKEN_PEPPER | حداقل ۳۲ کاراکتر تصادفی؛ تغییرش تمام PATهای فعلی را نامعتبر می‌کند |

کلید Fernet را در محیط امن با `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'` تولید کنید و خروجی را مستقیم در secret store نگه دارید. secretها برای گزارش QA ارسال نشوند.

## ۳. ترتیب راه‌اندازی staging

۱. منابع و backup پیش از نصب ثبت شود؛ هیچ دستور روی پروژه‌های دیگر لازم نیست.
۲. Coolify Compose را parse/build کند؛ `migrate` پس از DB سالم schema را در تراکنش آماده می‌کند و پیش از backend/worker پایان می‌یابد. volume runtime میان API و worker همین پروژه مشترک است.
۳. Keycloak realm از `deploy/keycloak/s3geo-realm.json` import می‌شود. import فقط realm جدید را ایجاد می‌کند؛ تغییر فایل، realm موجود را خودکار ارتقا نمی‌دهد. secret کلاینت موجود در ارتقا باید در پنجرهٔ کنترل‌شده همسو شود.
۴. در Keycloak، مدیر دائمی، MFA اجباری مدیر و سیاست رمز را فعال کنید؛ حساب bootstrap پس از اطمینان از مدیر جایگزین غیرفعال شود. SMTP تنظیم و یک کاربر دعوتی با ایمیل تأییدشده ساخته شود. ثبت‌نام عمومی فعلاً خاموش است.
۵. `KC_PROXY_HEADERS=xforwarded` فقط پشت پراکسی مورد اعتماد ایمن است؛ مطمئن شوید identity از host port یا مسیر دورزنندهٔ پراکسی قابل دسترسی نیست و headerهای ورودی مشتری بازنویسی می‌شوند. این مورد باید روی Coolify واقعی بررسی شود.
۶. health API، معرفی وب و metadata را بررسی کنید؛ health فقط liveness است و آمادگی DB/issuer/worker را ثابت نمی‌کند.
۷. با دو حساب، login/callback/CSRF/logout، پروژه و upload، ثبت job، نتیجه و دانلود را اجرا کنید. شناسهٔ فایل/پروژه/job حساب دیگر باید 404 بدهد.
۸. اتصال Claude Code و یک کلاینت گرافیکی با نسخهٔ ثبت‌شده آزمایش شود؛ callback و PKCE و audience/resource اشتباه باید رد شوند. کلاینت ابری بدون callback ثبت‌شده فعال نشود.
۹. قبل از عمومی شدن، build تمیز، worker crash/timeout، restore backup و مصرف هم‌زمان بررسی و ثبت شوند.

## ۴. مصرف و نگهداری

فایل فعلی فقط GeoJSON/WGS84، حداکثر 100 MiB است. API پیش از پردازش multipart احراز هویت می‌کند و هم‌زمان حداکثر دو upload در هر process می‌پذیرد. حداکثر ده job queued و یک running برای هر حساب؛ worker با فرایند جدا و deadline ۱۵ دقیقه اجرا می‌کند. سقف فضای حساب 1 GiB و خروجی job حداکثر250 MiB است. log rotation و محدودیت cpu/memory در Compose تعریف شده‌اند.

PostgreSQL و runtime و کلید رمز نشست را جداگانه backup کنید؛ رمزهای Keycloak نیز جزء دارایی بازیابی هستند. در صورت تغییر session key یا pepper، ابطال نشست/کلید را در برنامهٔ مهاجرت لحاظ کنید.

حذف resource/job در API soft-delete است؛ job فعال و پروژهٔ دارای فرزند حذف نمی‌شوند. فایل حذف‌شده فوراً از مسیر عمومی قابل دسترسی نیست ولی تا پاک‌سازی فیزیکی سهمیه را اشغال می‌کند. فرمان زیر فقط داخل کانتینر API همین resource، ابتدا بدون `--apply` بررسی شود:

```bash
python -m s3geo_public.maintenance
python -m s3geo_public.maintenance --apply
```

پاک‌سازی رکوردهای حذف‌شده پس از ۳۰ روز انجام می‌شود. سرویس maintenance همین resource اجرای دوره‌ای را بر عهده دارد؛ هیچ cron سراسری روی سرور نصب نشده است. reservationهای crash با مسیر ثبت‌شده پس از یک ساعت reconcile می‌شوند؛ مورد قدیمی فاقد مسیر نیازمند inventory مدیریتی است.

## ۵. دادهٔ قدیمی

بستهٔ جدید volume قدیمی را خودکار mount یا واگذار نمی‌کند. قبل از هر مهاجرت، inventory و backup، نگاشت صریح هر پروژه/فایل به مالک، dry-run و maintenance لازم است. ابزار copy-only انتقال GeoJSON با manifest صریح در بخش اصلاحات نهایی شرح داده شده است؛ دادهٔ قدیمی خارج manifest خصوصی/جدا می‌ماند و هرگز به اولین حساب واگذار نمی‌شود. volume خالی این بسته را جای volume قدیمی معرفی نکنید.

## ۶. انتشار و rollback

workflow قدیمی SSH deployment به‌صورت دستی و غیرفعال نگه داشته شد؛ CI جدید فقط تست/build دارد و به سرور وصل نمی‌شود. merge/push این تغییر به‌خودی‌خود مجوز دست‌کاری سایر resourceها نیست. Coolify فقط resource جدید S3Geo را deploy کند.

rollback برنامه به image قبلی همین محصول و schema سازگار باشد؛ نسخهٔ فاقد auth هرگز عمومی نشود. backup restore ابتدا در resource جدا تمرین شود. در رخداد کمبود منابع، فقط همین resource جدید را متوقف کنید، نه پراکسی یا سرویس‌های دیگر.

## اصلاحات نهایی پیکربندی و بازیابی

- `S3GEO_TRUSTED_PROXY_CIDR` باید IP یا subnet دقیق پراکسی Coolify متصل به frontend باشد، نه `0.0.0.0/0` و نه تمام شبکه‌های خصوصی. Nginx template از این مقدار برای real-IP استفاده می‌کند؛ header مشتریِ خارج از آن شبکه قابل اعتماد نیست. پس از نصب با دو client مستقل پشت پراکسی، limit را آزمون کنید. مقدار در این محیط حدس زده نشده است.
- سرویس `maintenance` داخل همین Compose هر ساعت reconciliation staging/reservation بالای یک ساعت و retention ۳۰روزه را انجام می‌دهد؛ job دارای lease معتبر را پاک نمی‌کند. محدودیت آن 0.25 CPU/128 MiB است. پاک‌سازی فایل باید پیش از آزادسازی سهمیه موفق شود و در شکست، سهمیه محفوظ می‌ماند. staging قدیمی فاقد storage_key از نسخه‌های مقدماتی فقط با inventory دستی پاک شود.
- worker در قطعی DB با backoff حداکثر۳۰ثانیه retry می‌کند. liveness وب به معنی سلامت worker نیست؛ یک job نمونه باید queued→running→succeeded شود. ماندن queued با worker روشن، یا `worker_lost`، نیازمند بررسی log همان worker و DB همین resource است.
- ابزار copy-only مهاجرت GeoJSON آماده است: `python -m s3geo_public.legacy --source-root /legacy --manifest /secure/manifest.json` ابتدا فقط گزارش می‌دهد. `--apply` فقط پس از backup و تطبیق ownerها استفاده شود. پوشهٔ legacy باید read-only mount شود. manifest شامل projects با legacy_id، owner_id، name و datasets با relative_path است؛ داده‌های خارج manifest هیچ‌وقت منتشر نمی‌شوند. این ابزار raster یا تمام متادیتای legacy را مهاجرت نمی‌دهد.
