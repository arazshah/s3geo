# پیشرفت پیاده‌سازی S3Geo MCP

برنامه: `.planning/plans/s3geo-public-mcp.md`

- شروع: 2026-12-11؛ اجرای ترتیبی با executing-plans و TDD.
- الزام جدید: استقرار در Coolify مشترک با سرویس‌های حیاتی؛ بدون host port، container_name، network/volume دارای name ثابت، تغییر پراکسی سراسری، prune یا down سراسری.
- T01 هنوز کامل نیست: آزمون واقعی OAuth با Keycloak و دو کلاینت انجام نشده؛ انتشار MCP پیش از آن ممنوع.
- تصمیم: compose تولیدی مستقل از compose توسعه تهیه شود تا تنظیمات فعلی کاربر تغییر نکند. شبکه و volume فقط در محدوده compose project باشند.
- هیچ دستوری روی سرور اجرا نشده است.

## زیرساخت اولیه
- `compose.coolify.yaml` به عنوان پیش‌نویس افزوده شد؛ فعلاً فقط frontend/backend، نه بستهٔ کامل نهایی.
- تست isolation ابتدا به دلیل نبود فایل FAIL و سپس PASS شد (1 passed).
- محدودیت منابع و چرخش log، شبکه/volume پروژه‌ای و ارتباط API از همان origin تعریف شدند.
- Docker CLI موجود است ولی افزونهٔ Compose در محیط حاضر نصب نیست؛ اعتبارسنجی `docker compose ... config` انجام نشد و این مورد هنوز باز است.
- auth، PostgreSQL، Keycloak، worker، MCP و صفحه معرفی هنوز پیاده نشده‌اند؛ این compose برای انتشار عمومی آماده نیست.
- محدودیت runtime فشار build را پوشش نمی‌دهد؛ build روی سرور مشترک فقط پس از بررسی ظرفیت یا با image از پیش ساخته انجام شود.

## مرحلهٔ مرز مخزن و هویت — 2026-12-11

- شاخه: `codex/public-s3geo-platform`؛ تغییرات کاربر در spatial_query_filter حفظ شدند.
- upstream بررسی شد: نسخه 0.7.0، commit ثبت‌شده در core.lock.json، دارای MCP داخلی با shared key. تصمیم: استفادهٔ بعدی از adapter هسته؛ کد هسته دوباره کپی نمی‌شود و هنوز به محصول وصل نیست.
- پکیج مستقل s3geo-public ساخته شد؛ اعتبارسنجی RS256، issuer/audience، عمر حداکثر ۵ دقیقه و رد ID token؛ تنظیمات HTTPS fail-closed، metadata و challenge. نشست و ابطال/disabled-user هنوز پیاده نشده‌اند.
- تولید از legacy backend جدا شد؛ auth/me فعلی فقط bearer foundation است. GIS منتشر نشده و MCP پس از auth به‌عمد 503 است.
- Compose دارای DB محصول و DB مجزای Keycloak و محدودیت منابع شد؛ هیچ کانتینر یا عملیاتی روی میزبان Docker و سرور تولید اجرا نشد.
- تصحیح بررسی قبلی: docker compose plugin موجود نیست ولی docker-compose 1.29.2 موجود بود. config --quiet با placeholder غیرحساس موفق شد.
- TDD: تست‌های auth، app و deployment ابتدا failing و سپس سبز؛ مجموع ۱۵ تست با تست isolation. یک هشدار deprecation مربوط به httpx test client وجود دارد.
- security-engineer foundation را تأیید کرد و فقدان no-store در auth/me را یافت؛ تست RED→GREEN و اصلاح انجام شد.
- T01 هنوز کامل نیست: OAuth واقعی و دو کلاینت اجرا نشده‌اند. Keycloak realm، PostgreSQL application repository، BFF، مالکیت، job/worker، هفت ابزار و UI باقی‌اند. build و rollout انجام نشده است.

## تصمیم‌های اجرایی مرحلهٔ تکمیل

- Ruling: T01 روی دامنهٔ واقعی شرط release است؛ به علت نبود دسترسی Coolify/issuer عمومی، ادامهٔ کدنویسی و تست محلی با SDK واقعی و IdP شبیه‌سازی‌شده مجاز شد. خطر باقی: ناسازگاری callback/resource/realm تا آزمون staging اثبات نشده است.
- Ruling: planner آزاد هسته روی پیکربندی محدود عمومی در smoke test به مسیر نامرتبط می‌رفت؛ فعلاً چهار قابلیت مشخص و یک GeoJSON از همان هستهٔ pinشده مستقیم فراخوانی می‌شوند. کد الگوریتم کپی یا در مخزن هسته تغییر داده نشده است. هزینه: تمام تحلیل‌های هسته در محصول عمومی عرضه نمی‌شوند.
- Ruling: مدیریت grantهای OAuth به حساب خود کاربر در Keycloak واگذار شد؛ هیچ service account مدیریتی با مجوز سراسری برای این کار به API عمومی داده نمی‌شود. هزینه: مدیریت اتصال OAuth در صفحهٔ هویت باز می‌شود؛ PAT و نشست وب در API محصول باقی‌اند.
- Ruling: middleware body، concurrent spool و no-store، مدیریت credentials فقط با نشست وب، و cleanup پیش از آزادسازی quota بر اساس یافته‌های security-engineer اصلاح شدند و تست RED→GREEN دارند.
- Ruling: workflow قدیمی SSH deployment به دلیل انتقال به Coolify از trigger push حذف و غیرفعال شد. workflow جدید فقط تست/build دارد و به سرور وصل نمی‌شود. خطر: استقرار فعلی قدیمی دیگر با merge خودکار به‌روز نمی‌شود؛ مقصد مجاز جدید Coolify است.
- بازبینی Gate3.5: رقابت concurrent upload، backoff DB worker، reconciliation quota و trusted real-IP اصلاح شدند. تست‌های بازتولید مربوط به سه مورد کد سبز هستند؛ real-IP روی پراکسی واقعی باید آزموده شود.

## نتیجهٔ نهایی محلی پیش از انتشار شاخه

- 48 تست بک‌اند/DB/worker/MCP/هسته/مهاجرت/جداسازی موفق؛ همهٔ تست‌های DB در schema موقت مستقل اجرا شدند.
- 2 تست UI، TypeScript build و ESLint موفق؛ npm audit صفر آسیب‌پذیری گزارش کرد.
- هر دو Docker image عمومی با CPU و حافظهٔ محدود روی محیط محلی ساخته شدند؛ backend شامل schema و هستهٔ pinشده است و Nginx template داخل image frontend با `nginx -t` تأیید شد.
- تست گردش کامل REST + PostgreSQL + worker subprocess + GIS واقعی + دریافت خروجی موفق بود؛ IdP در این تست شبیه‌سازی شد.
- بازبینی مرورگری چهار مسیر در سه عرض موفق بود؛ حالت ناشناس mock بود. artifact screenshot محلی و خارج git است.
- کاربر اعلام کرد استقرار Coolify را دستی انجام می‌دهد؛ هیچ دسترسی سرور درخواست/استفاده نشد و هیچ remote deployment انجام نشده است.
- شبکهٔ این محیط برای manifest رجیستری Quay پاسخ403 داد؛ دسترسی image Keycloak و login/OAuth واقعی روی سرور باید در staging تأیید شوند.
- باقیماندهٔ عرضهٔ کامل معماری: آزمایش OAuth با دو کلاینت واقعی، تنظیم هویت/SMTP/MFA و trusted proxy روی سرور، restore و ظرفیت عملی؛ همچنین قابلیت‌های raster/چندلایه/planner آزاد خارج نسخهٔ فعلی عرضه هستند.

## اصلاح CI پس از اولین push

اولین اجرای CI فرانت‌اند موفق بود ولی job بک‌اند پیش از تست، در Docker create شکست خورد: runner کوتیشن تکی health-cmd را مثل shell تفسیر نکرد و -U را flag خود Docker دید. فرمان healthcheck به pg_isready بدون آرگومان فاصله‌دار اصلاح شد؛ تست کاربردی DB همچنان با user/db مشخص اجرا می‌شود. نتیجهٔ اجرای بعدی باید جدا ثبت شود.
