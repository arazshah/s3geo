# گزارش بررسی محلی — 2026-12-11

## دامنهٔ بررسی

برنامهٔ عمومی این مخزن؛ هیچ دستور روی Coolify یا سرور تولید اجرا نشده است. دیتابیس تست PostgreSQL 16 با Unix socket اختصاصی و بدون پورت TCP بود؛ هر تست schema مستقل ساخت و حذف کرد.

## شواهد

- 48 تست بک‌اند و 2 تست رابط کاربری موفق شدند.
- مالکیت، token/نشست، scope، CSRF، upload، PostgreSQL واقعی، idempotency و claim هم‌زمان، SDK MCP واقعی، هستهٔ pinشده، timeout فرزند، quota/purge/reconciliation آزمایش شدند.
- E2E محلی: ورود با IdP test double، ساخت پروژه، بارگذاری GeoJSON، ثبت REST job، اجرای worker subprocess واقعی، دریافت نتیجهٔ GIS و دانلود JSON موفق بود.
- آزمون frontend، TypeScript build و ESLint موفق‌اند. npm audit پس از به‌روزرسانی سازگار dependencyها آسیب‌پذیری گزارش نکرد.
- مرورگر Chromium واقعی: صفحهٔ اصلی، docs، account و workspace در عرض‌های 360، 768 و 1440 بدون horizontal overflow بررسی شدند. API برای حالت ناشناس در این تست مرورگری 401 شبیه‌سازی شد؛ خطاهای console شبکه مربوط به همین 401های مورد انتظارند. این تست، ورود واقعی تولید یا حساب واردشده را ثابت نمی‌کند.
- screenshot محلی: `output/playwright/s3geo-desktop.png`؛ artifact وارد git/image نمی‌شود.
- Compose با placeholderهای غیرمحرمانه parse شد. backend image ساخته شد و import پکیج و وجود schema داخل آن تأیید شد. هر دو image backend/frontend ساخته شدند و Nginx template داخل image با nginx -t موفق بود.

## بازبینی مستقل

security-engineer و phase-reviewer موارد body parsing پیش از auth، scope مدیریت حساب، cache، cleanup quota، رقابت upload، recovery DB و trusted proxy را شناسایی کردند. موارد کد با تست بازتولید و اصلاح سبز شدند؛ رفتار trusted proxy در محیط واقعی هنوز باید آزموده شود. بررسی محدود پیش از commit secret واقعی یا نقص بحرانی جدید پیدا نکرد.

## موارد وابسته به نصب دستی کاربر

- HTTPS/DNS، CIDR واقعی پراکسی و محدودیت درست هر client پشت Coolify.
- import realm، secret کلاینت، SMTP، MFA مدیر و ورود واقعی دو حساب.
- اتصال OAuth در Claude Code و کلاینت گرافیکی با نسخه و callback دقیق.
- backup/restore عملی، ظرفیت بار هم‌زمان و سازگاری منابع با سرویس‌های حیاتی میزبان.
- manifest مخزن `quay.io/keycloak/keycloak:26.5.7` در شبکهٔ این محیط 403 داد؛ دسترسی registry و image باید در شبکهٔ سرور بررسی شود. این پاسخ اثبات نبودن tag نیست.

## محدودیت محصول فعلی

یک GeoJSON و چهار عملیات عرضه‌شده؛ raster، تحلیل چندلایه و برنامه‌ریزی آزاد هسته در این release فعال نیستند. preview فقط validation است. ابطال grant از حساب Keycloak مالک انجام می‌شود و access token قبلی تا حداکثر۵دقیقه عمر دارد. مهاجرت legacy تنها فایل‌های GeoJSON در manifest صریح را کپی می‌کند.
