# مشخصات MCP عمومی و امن S3Geo

**تاریخ ایجاد:** 2026-12-11
**وضعیت:** پیش‌نویس آمادهٔ بازبینی؛ معماری کلی تأیید شده، جزئیات اجرایی زیر پیشنهاد فنی هستند.
**نویسنده:** تیم S3Geo
**Epic:** انتشار امن S3Geo برای کاربران و کلاینت‌های MCP

## مسئله و هدف

کاربر باید بتواند از کلاینت سازگار با MCP به تحلیل‌های مکانی S3Geo متصل شود، داده‌های خودش را انتخاب کند و نتیجه و نقشه دریافت کند. اکنون برنامه FastAPI/React است، پروژه‌ها در JSON و فایل‌ها در runtime مشترک ذخیره می‌شوند و در APIهای بررسی‌شده احراز هویت و مالکیت وجود ندارد. انتشار عمومی MCP بدون اصلاح APIهای فعلی، داده‌ها را در معرض دسترسی متقاطع قرار می‌دهد.

موفقیت یعنی دو کاربر مستقل بتوانند وارد شوند، فقط دادهٔ خود را ببینند، تحلیل اجرا کنند و خروجی بگیرند؛ تغییر شناسه، مسیر قدیمی API یا لینک دانلود نباید مرز دسترسی را دور بزند. اتصال OAuth حداقل در Claude Code و یک کلاینت گرافیکی هدف، با نسخهٔ ثبت‌شده آزمایش می‌شود.

## دامنه و تصمیم‌ها

پنج بخش کاری: ۱) هویت و مالکیت کل سامانه؛ ۲) MCP اختصاصی؛ ۳) تحلیل پایدار و فایل؛ ۴) معرفی، ورود و حساب کاربری؛ ۵) استقرار و آزمون. این تفسیر عبارت «همهٔ ۵ مورد» است؛ هفت ابزار پیشنهادی قبلی نیز داخل بخش دوم هستند.

- الزام تأییدشده: MCP اختصاصی، صفحهٔ اصلی روی `https://mcp.s3geo.com/`، اتصال روی `https://mcp.s3geo.com/mcp`، بدون MCPHub.
- پیشنهاد فنی: Keycloak به‌عنوان صادرکنندهٔ هویت؛ گذرواژه، بازیابی، تأیید ایمیل و MFA در آن مدیریت شوند، نه در کد اختصاصی S3Geo. مبدأ پیشنهادی آن `https://auth.s3geo.com` است.
- پیشنهاد فنی: PostgreSQL برای مالکیت، کلیدهای شخصی، نشست وب و صف پایدار؛ فایل‌های GIS فعلاً روی volume باقی بمانند. پایگاه دادهٔ Keycloak حساب و مجوز مجزا داشته باشد.
- پیشنهاد فنی: ورودی واحد Nginx پشت پراکسی Coolify؛ API و MCP و worker از سرویس‌های application مشترک استفاده کنند. اجرای منطق تحلیل دوباره نوشته نشود.
- موارد اختیاری آینده: اشتراک پروژهٔ تیمی، پرداخت، نقشهٔ تعاملی داخل کلاینت از طریق MCP Apps، MCPHub، social login.
- خارج از دامنه: تغییر الگوریتم‌های مکانی، فروشگاه MCP، دسترسی عمومی به ابزارهای مدیریت سرور، انتقال کامل فایل‌های GIS به پایگاه داده، نصب همهٔ کلاینت‌ها، انتشار تولیدی در مرحلهٔ نگارش اسناد.

## داستان‌های کاربر

۱. به‌عنوان کاربر، وارد S3Geo می‌شوم، پروژه و دادهٔ خود را می‌بینم و در کلاینت AI با یک URL و تأیید مرورگری به آن دسترسی می‌دهم.
۲. به‌عنوان تحلیلگر، داده را در وب بارگذاری می‌کنم و از AI می‌خواهم تحلیل انجام دهد؛ با قطع اتصال نتیجه محفوظ می‌ماند.
۳. به‌عنوان مالک، اتصال یا کلید شخصی را لغو می‌کنم و فعالیت‌های خود را می‌بینم.
۴. به‌عنوان مدیر، دادهٔ قدیمی را پس از مشاهدهٔ گزارش dry-run به مالک مشخص واگذار می‌کنم؛ دادهٔ بدون مالک در دسترس کاربران قرار نمی‌گیرد.

## الزامات قابل آزمون

### R1 ـ ورود و اعتبارنامه

ورود وب با OIDC Authorization Code + PKCE S256 و نشست BFF انجام شود؛ کوکی host-only از نوع Secure، HttpOnly و SameSite=Lax؛ توکن در localStorage ذخیره نشود. درخواست تغییردهنده با نشست وب نیازمند CSRF و بررسی Origin است. کلاینت MCP با OAuth به همان هویت می‌رسد. توکن باید از نظر امضا، issuer، audience، زمان و scope اعتبارسنجی شود؛ ID token جای access token پذیرفته نشود. `subject` داخلی از زوج `(issuer, sub)` استخراج شود، نه ایمیل و نه body کاربر.

ثبت‌نام پیش‌فرض دعوتی باشد تا سرویس بدون سیاست مصرف عمومی نشود؛ مدیر حساب اولیه را با فرمان bootstrap یک‌بارمصرف و بدون گذرواژهٔ پیش‌فرض ایجاد کند. فعال کردن ثبت‌نام عمومی نیازمند تأیید ایمیل و تنظیم SMTP است. خروج نشست وب فوری است؛ ابطال اتصال باید refresh token را لغو کند. access token OAuth حداکثر ۵ دقیقه اعتبار داشته باشد؛ غیرفعال‌سازی محلی حساب فوراً همهٔ درخواست‌ها را رد کند. MFA مدیر اجباری باشد.

کلید شخصی اختیاری با ۳۲ بایت تصادفی، نمایش فقط یک‌بار، digest کلیددار و secret مجزای محیط، تاریخ انقضای پیش‌فرض ۳۰ روز، حداکثر ۹۰ روز و ابطال فوری عرضه شود. کلید فقط از هدر دریافت شود و scope آن از دسترسی مالک بیشتر نباشد. کلید شخصی مسیر جایگزین کلاینت‌های پشتیبان هدر است؛ ورود عمومی مبتنی بر OAuth باقی بماند.

### R2 ـ مالکیت در تمام ورودی‌ها

پروژه، dataset/upload، درخواست، job، گزارش، cache و artifact مالک داشته باشند. کاربر عادی فقط مالکیت شخصی دارد؛ اشتراک تیمی در این نسخه نداریم. APIهای `/api/v1` و aliasهای بدون نسخه هر دو محافظت شوند. مورد خارج از مالکیت با 404 پاسخ داده شود؛ اعتبارنامهٔ مفقود/نامعتبر 401 و scope ناکافی 403 باشد. تنظیمات plugin، connector secrets و LLM سراسری فقط مدیر باشند؛ پاسخ‌ها secret را برنگردانند. کاربر معمولی فقط دادهٔ ثبت‌شده و مجاز خود را به تحلیل معرفی کند؛ مسیر سرور، credential یا `user_context` نتواند هویت یا دسترسی را عوض کند.

سرویس فعلی از `app.state.service` مشترک استفاده می‌کند. باید resolver صریح هویت، runtime ایزولهٔ `tenants/<internal_user_id>/` و کنترل مالکیت در application service افزوده شود؛ تغییر process env یا state سراسری برای انتخاب tenant ممنوع است. فایل‌های JSON فعلی برای متادیتای GIS می‌توانند بمانند ولی رجیستری PostgreSQL مرجع مالکیت است. نوشتن فایل با staging و rename اتمیک و reconciler انجام شود؛ فایل ناقص هرگز آماده معرفی نشود.

### R3 ـ قرارداد MCP

SDK رسمی Python و Streamable HTTP؛ نسخهٔ دقیق SDK و پروتکل در spike سازگاری تثبیت و lock شود. مسیر MCP HTML یا redirect ورود وب برنگرداند. challenge 401 و protected-resource metadata معتبر به issuer واقعی اشاره کنند. resource canonical برابر `https://mcp.s3geo.com/mcp` باشد. OAuth resource binding، PKCE، redirect URI و روش ثبت کلاینت برای هر کلاینت هدف آزموده شوند؛ صرف کارکردن OIDC وب اثبات سازگاری MCP نیست. اگر Keycloak/کلاینت در spike سازگار نشد، انتشار متوقف و تصمیم معماری مستند شود؛ احراز هویت حذف نشود.

| ابزار | ورودی اصلی | خروجی |
|---|---|---|
| `list_projects` | cursor, limit حداکثر 100 | پروژه‌های مالک و next_cursor |
| `list_datasets` | project_id, cursor, limit | dataset_id و نام و نوع |
| `describe_dataset` | dataset_id | schema، CRS، bounds، شمارش و هشدار |
| `preview_analysis` | project_id, dataset_ids, query | ورودی لازم، امکان اجرا، هشدار؛ بدون اجرای تحلیل |
| `run_analysis` | همان ورودی + idempotency_key | job_id, status |
| `get_analysis_status` | job_id | status, timestamps, error_code |
| `get_analysis_results` | job_id | summary, artifacts, map_url و هشدار |

scopeها: `projects:read`، `datasets:read`، `analysis:preview`، `analysis:run`، `results:read`. consent فهرست دسترسی‌ها را نشان دهد؛ داشتن scope بدون مالکیت کافی نیست. خروجی ساخت‌یافته باشد، خطای ابزار استاندارد SDK و پیام قابل فهم بدهد، حداکثر پاسخ متنی 256 KiB؛ فایل حجیم وارد context نشود. خروجی شامل مسیر داخلی، credential، stack trace یا محتوای کاربران دیگر نباشد.

### R4 ـ job، فایل و مصرف

وضعیت job: `queued → running → succeeded | failed | cancelled`؛ کاربر با قطع اتصال job را از دست ندهد. صف PostgreSQL با claim اتمیک، lease و heartbeat توسط worker مستقل مصرف شود؛ یک worker در انتشار اول. پس از مرگ worker و انقضای lease، job به failed با `worker_lost` برسد و خودکار اجرای اثرگذار تکرار نشود. idempotency_key در محدودهٔ مالک یکتا باشد؛ بدنهٔ متفاوت با همان کلید 409 بدهد. سقف اولیه: یک job فعال و ده queued برای هر کاربر؛ زمان اجرای ۱۵ دقیقه با امکان تنظیم مدیر و توقف واقعی فرایند فرزند. submit باید پیش از اجرای GIS پاسخ دهد.

بارگذاری از UI احراز‌شده انجام شود؛ حداکثر 100 MiB هر فایل، سهمیهٔ اولیهٔ 1 GiB هر کاربر، کنترل extension/content، محدودیت archive extraction و جلوگیری از zip-slip. URL دلخواه و مسیر filesystem از MCP پذیرفته نشود؛ connectorهای remote فقط allowlist مدیر و با کنترل SSRF و redirect و DNS باشند. دانلود و preview نقشه بعد از بررسی مالکیت انجام شوند. نسخهٔ اول لینک به صفحهٔ وب احراز‌شده می‌دهد؛ لینک bearer عمومی یا فایل static عمومی تولید نمی‌شود. نتیجهٔ آماده تا حذف مالک باقی بماند و خط‌مشی نگهداری در حساب نمایش داده شود. دادهٔ حذف‌شده soft-delete و غیرقابل دسترس شود؛ پاک‌سازی فیزیکی طبق فرمان مدیریتی و پس از ۳۰ روز.

### R5 ـ صفحه و حساب

روی `/` معرفی عمومی، URL قابل کپی، ابزارها، مثال، محدودیت و راهنمای اتصال. روی `/docs` مستندات عمومی MCP؛ با Swagger فعلی اشتباه نشود. `/account` شامل هویت، کلیدها، اتصال‌ها، مصرف و فعالیت خود کاربر. ورود باید در UI فعلی S3Geo هم افزوده شود. وضعیت‌های loading، empty، forbidden، session expired و error با متن فارسی مشخص شوند؛ RTL، صفحه‌کلید، focus، کنتراست و اندازه‌های 360/768/1440 پوشش داده شوند. جزئیات طراحی و prototype قبل از ساخت UI به Design Gate برسند.

راهنمای Claude Code پس از تست با فرمان زیر منتشر شود:
`claude mcp add --transport http s3geo https://mcp.s3geo.com/mcp`
سپس `/mcp` و ورود مرورگری. کلاینت دوم و نسخهٔ دقیق در spike ثبت شود؛ سازگاری همهٔ کلاینت‌ها یا نمایش inline نقشه ادعا نشود.

### R6 ـ استقرار و مهاجرت

یک ورودی عمومی برای ساب‌دامین، TLS در Coolify، مسیرهای API/MCP/metadata/BFF پیش از SPA fallback. PostgreSQL و worker عمومی نباشند. TLS و cookie و مبدأ واقعی پشت پراکسی با trusted proxy محدود تنظیم شوند؛ `X-Forwarded-*` دلخواه کاربر قابل اعتماد نباشد. buffering/cache برای MCP غیرفعال؛ Origin در صورت وجود اعتبارسنجی شود و کلاینت بومی بدون Origin با توکن معتبر پشتیبانی شود. health عمومی فقط liveness حداقلی بدهد؛ diagnostics فعلی مدیریتی شود.

مهاجرت: inventory و backup volume، گزارش dry-run، پنجرهٔ توقف نوشتن، نگاشت صریح هر دادهٔ قدیمی به مالک یا quarantine، تطبیق شمارش و checksum، سپس فعال‌سازی حفاظت. اولین ثبت‌نام‌کننده مالک داده‌های قدیمی نمی‌شود. rollback به نسخهٔ بدون auth فقط در شبکهٔ خصوصی مجاز است. هیچ legacy endpoint عمومی بدون حفاظت باقی نماند.

## مدل دادهٔ پیشنهادی

همهٔ جداول دامنه UUID، `created_at`, `updated_at`, `deleted_at` دارند؛ متن با TEXT و زمان با TIMESTAMPTZ، ایندکس جزئی برای رکوردهای فعال. مطابق قواعد پروژه FK اضافه نشود و تمامیت رابطه با تراکنش و تست application تضمین شود.

| جدول | فیلدهای اصلی و قیود |
|---|---|
| users | issuer, subject، unique فعال روی زوج، role, disabled_at |
| web_sessions | user_id, session_digest، tokenهای رمز‌شده، expires_at، revoked_at |
| resources | resource_id، kind، owner_id، project_id، relative_storage_key، state؛ unique فعال kind/resource_id |
| personal_tokens | user_id، prefix، digest، scopes، expires_at، revoked_at |
| analysis_jobs | owner_id، project_id، query، dataset_ids، status، request_id، idempotency_key، body_hash، lease_until، heartbeat_at، error_code؛ unique فعال owner/idempotency_key |
| audit_events | actor_id، action، resource_id، outcome، correlation_id؛ بدون token و بدنهٔ حساس |

اعتبارنامهٔ Keycloak در این جداول تکثیر نشود. DB، فایل و job با قرارداد service واحد همسو شوند؛ تراکنش SQL چندجدولی یک واحد اتمیک است ولی atomicity مشترک DB/filesystem ادعا نشود.

## API پیشنهادی

مسیرهای جدید: `/api/v1/auth/login`، `/api/v1/auth/callback`، `/api/v1/auth/logout`، `/api/v1/auth/me`؛ `/api/v1/account/tokens` برای ایجاد/لیست و `DELETE /api/v1/account/tokens/{id}` برای ابطال؛ `/api/v1/analysis-jobs` و زیرمسیرهای `/{job_id}` و `/{job_id}/results`. نشست‌ها از `/api/v1/account/sessions` فهرست و با `DELETE /api/v1/account/sessions/{id}` ابطال شوند؛ ابطال اتصال OAuth شامل revoke سمت issuer نیز باشد. `/api/v1/account/usage` و `/api/v1/account/activity` فقط سهمیه و فعالیت مالک را بازگردانند. `/api/v1/auth/me` علاوه بر مشخصات غیرحساس، CSRF token نشست را برای client وب برگرداند و cache نشود؛ این مقدار access token نیست. شناسه‌ها و JSON به صورت snake_case مطابق API فعلی.

نمونهٔ submit: `{"project_id":"prj-example","dataset_ids":["ds-example"],"query":"حریم ۵۰۰ متری بساز","idempotency_key":"client-unique-key"}`؛ پاسخ 202: `{"job_id":"UUID","status":"queued"}`. پاسخ خطا: `{"detail":{"code":"scope_required","message":"مجوز اجرای تحلیل لازم است","correlation_id":"UUID"}}`.

## لبه‌ها و معیار آزمون

- توکن جعلی/منقضی، issuer/audience اشتباه، scope ناکافی، حساب غیرفعال: رد درخواست بدون اجرای تحلیل.
- حدس زدن شناسهٔ پروژه، dataset، request، job یا فایل کاربر دیگر: 404 در API قدیم، جدید و MCP.
- تغییر `user_context`، `metadata`، path، symlink، archive یا URL: عدم تغییر هویت و عدم دسترسی به شبکه/فایل غیرمجاز.
- درخواست هم‌زمان و کلید تکراری: یک job؛ بدنهٔ متفاوت 409؛ دو worker یک job را claim نکنند.
- restart worker، قطع کلاینت، timeout، فایل ناقص یا DB قطع: وضعیت پایدار و خطای قابل پیگیری، بدون انتشار خروجی ناقص.
- دادهٔ بی‌مالک قدیمی، cache مشترک، شمارش لیست و audit: هیچ افشای بین کاربران رخ ندهد.
- curl بدون ورود به MCP: 401 همراه metadata، نه HTML؛ وب ناشناس صفحهٔ معرفی را ببیند.
- token revoke، logout، CSRF، open redirect و refresh rotation: مطابق R1 آزموده شوند.

## وابستگی‌ها و منابع

DNS/TLS و دسترسی استقرار Coolify، PostgreSQL، Keycloak، secrets تولیدی و backup؛ SMTP برای ثبت‌نام عمومی/بازیابی ایمیلی، دادهٔ آزمایشی دو کاربر. منابع بررسی‌شده در 2026-12-11:
- https://www.keycloak.org/securing-apps/overview
- https://www.keycloak.org/securing-apps/oidc-layers
- https://github.com/keycloak/keycloak/blob/main/docs/guides/securing-apps/client-registration.adoc
- https://modelcontextprotocol.io/specification/latest/basic/authorization
- https://github.com/modelcontextprotocol/python-sdk

## بازبینی Gate 1

### تکمیل قراردادهای اجرایی پس از بازبینی مستقل

- اتصال MCP با refresh token کلاینت یکسان با نشست وب نیست. جدول `oauth_connections` شامل owner_id، issuer، client_id، شناسهٔ session/grant سمت issuer و revoked_at اضافه شود؛ توکن کلاینت از او دریافت یا ذخیره نشود. عملیات سروری محدود به مشاهده/ابطال grant همان مالک باشد. قابلیت واقعی این نگاشت و ابطال در T01 اثبات شود؛ اگر issuer شناسهٔ قابل اتکایی نداد، نمایش اتصال و ابطال آن تا حل این قرارداد آماده تلقی نشود. پنجرهٔ حداکثر پنج دقیقه برای access token به کاربر نمایش داده شود.
- تمام ورودی‌های اجرای GIS، از جمله `/query` و aliasهای قدیمی، باید از JobService و محدودیت worker عبور کنند. API هم‌زمان قدیمی می‌تواند با انتظار محدود روی همان job سازگار بماند؛ پس از ۲۰ ثانیه پاسخ 202 با job_id بدهد و هرگز اجرای جداگانه آغاز نکند. frontend برای هر دو پاسخ آماده شود.
- جدول `storage_reservations` با owner_id، bytes، kind، expires_at و state افزوده شود. بارگذاری هم‌زمان و خروجی تحلیل پیش از نوشتن، سهمیه را در تراکنش رزرو کنند؛ خروجی هر job حداکثر 250 MiB و در هر حال محدود به ظرفیت باقی‌ماندهٔ کاربر باشد. staging رهاشده پس از یک ساعت reconcile و آزاد شود؛ پاک شدن فایل با آزاد شدن رزرو همسو باشد.
- `DELETE /api/v1/resources/{resource_id}` و `DELETE /api/v1/analysis-jobs/{job_id}` soft-delete انجام دهند؛ حذف job در حال اجرا با 409 رد شود تا cancellation کامل شود. پس از حذف، فایل و لینک فوراً 404 شوند؛ سهمیهٔ فیزیکی تا پاک‌سازی فایل آزاد نشود. فرمان مدیریتی purge پس از ۳۰ روز، idempotent و قابل resume باشد. حذف پروژه با job فعال یا فرزند حذف‌نشده 409 دهد؛ حذف cascade ضمنی نداریم.

مسئله، معیار موفقیت، داستان‌ها، مرز دامنه، مدل داده، API، UI، خطاها، مهاجرت، وابستگی‌ها و آزمون‌ها تعریف شده‌اند. این بررسی کامل بودن سند است، نه نتیجهٔ آزمون اجرایی یا تأیید نهایی جزئیات توسط کاربر. ظرفیت واقعی و نسخه‌های dependency در spike تعیین می‌شوند؛ انتشار پیش از تکمیل معیارهای فوق ممنوع است.
