# برنامهٔ اجرای MCP عمومی و امن S3Geo

> مجری باید spec را همراه این سند بخواند و با `superpowers:executing-plans` به ترتیب وابستگی‌ها اجرا کند. هر checkbox فقط پس از مشاهدهٔ نتیجه علامت بخورد. این سند مجوز انتشار تولیدی یا ادعای اجرای تست نیست.

**هدف:** اتصال امن کاربران به تحلیل مکانی S3Geo از وب و MCP روی یک ساب‌دامین.
**معماری:** Keycloak هویت را صادر می‌کند؛ FastAPI اعتبارنامه و مالکیت را کنترل می‌کند؛ MCP و REST از application facade یکسان استفاده می‌کنند. PostgreSQL مالکیت و job پایدار و Nginx مسیریابی صفحه و MCP را فراهم می‌کند.
**پشته:** Python 3.11+، FastAPI، SDK رسمی MCP، React/Vite/TypeScript، PostgreSQL، Keycloak، Nginx، Docker/Coolify. انتخاب نسخهٔ دقیق و کتابخانهٔ OIDC/SQL در T01 ثبت و قفل می‌شود.
**Spec:** [مشخصات](../specs/s3geo-public-mcp.md)
**تاریخ:** 2026-12-11
**وضعیت:** پیش‌نویس آمادهٔ بازبینی؛ هیچ task اجرایی انجام نشده است.

## محدودیت‌های سراسری

- تمام خروجی متنی کاربر فارسی؛ نام ابزار و JSON مطابق قرارداد انگلیسی و snake_case.
- بدون MCPHub؛ `/` معرفی و `/mcp` اتصال؛ `/docs` مستندات عمومی MCP.
- هویت از `(issuer, sub)` معتبر؛ هیچ fallback ناشناس برای APIهای داده یا MCP وجود نداشته باشد.
- مالکیت در REST قدیم و جدید و MCP و فایل و worker یکسان اعمال شود.
- TDD برای کد محصول: تست شکست‌خورده، مشاهدهٔ شکست مربوط، پیاده‌سازی حداقلی، اجرای سبز و refactor. هر task حداکثر سه فایل محصول/تست؛ split بیشتر در صورت نیاز.
- تغییرات موجود کاربر در `backend/plugins/spatial_query_filter.py` و `backend/tests/test_spatial_query_filter.py` حفظ و وارد commit این کار نشوند.
- UI جدید قبل از implementation نیازمند prototype و Design Gate است.
- backup و dry-run پیش از مهاجرت؛ هیچ دادهٔ قدیمی حذف یا خودکار به اولین حساب واگذار نشود.

## مبنای کد و اجزای درگیر

| فایل موجود | تغییر برنامه‌ریزی‌شده |
|---|---|
| `backend/api/main.py` | ثبت auth، job، MCP و سیاست حفاظت routeها؛ lifecycle مناسب |
| `backend/api/support.py` | resolve کردن facade هویت‌دار به جای service مشترک بدون هویت |
| `backend/orchestrator/service.py` | استفادهٔ مجدد از منطق فعلی، بدون افزودن auth به الگوریتم‌ها |
| `backend/orchestrator/runtime_paths.py` | ساخت مسیر tenant بدون state سراسری |
| `backend/orchestrator/project_store.py` | سازگاری migration و نوشتن اتمیک متادیتا در tenant |
| `backend/api/routers/*.py` | جایگزینی فراخوانی‌ها با facade مجاز، کنترل مدیریتی تنظیمات |
| `frontend/src/App.tsx`, `frontend/src/lib/api.ts` | ورود، نشست منقضی، CSRF و اتصال UI فعلی |
| `deploy/nginx.conf`, `docker-compose.yaml` | ورودی واحد و سرویس‌های داخلی |
| `backend/pyproject.toml`, `frontend/package.json` | وابستگی‌های قفل‌شده و ابزار آزمون لازم |

اجزای جدید: principal validator، resource repository، authorized facade، BFF session، token service، durable jobs و worker، MCP adapter، معرفی و حساب کاربری. مسیرهای جدید زیر پیشنهاد هستند و در زمان ساخت با الگوی موجود تطبیق داده شوند؛ الزام سه‌فایلی هر task حفظ شود.

## قراردادهای مشترک

- `Principal(user_id: UUID, role: Literal['user','admin'], scopes: frozenset[str])` در `backend/auth/principal.py`.
- `authenticate_bearer(token: str) -> Principal` در `backend/auth/validation.py`؛ secret و توکن وارد لاگ نشوند.
- `ResourceRepository.require_owned(principal: Principal, kind: str, resource_id: str) -> ResourceRecord`؛ خارج از مالکیت `ResourceNotFound`، بدون افشای وجود داده.
- `get_authorized_service(principal: Principal) -> AuthorizedSpatialService`؛ resolver در `backend/application/authorized_spatial.py` سرویس tenant را برمی‌گرداند و mutable service مشترک میان tenantها ممنوع است.
- facade: `list_projects(principal, cursor=None, limit=50)`، `list_datasets(principal, project_id, cursor=None, limit=50)`، `describe_dataset(principal, dataset_id)`، `preview_analysis(principal, submission)`؛ نوع خروجی مدل Pydantic متناظر در `backend/application/contracts.py`.
- `AnalysisSubmission(project_id: str, dataset_ids: list[str], query: str, idempotency_key: str)` و `JobReceipt(job_id: UUID, status: str)` در همان contracts؛ `JobService.submit(principal, submission) -> JobReceipt`، `status(principal, job_id)`، `results(principal, job_id)` در `backend/jobs/service.py`.
- دامنهٔ خطا: `Unauthenticated=401`, `ScopeRequired=403`, `ResourceNotFound=404`, `IdempotencyConflict=409`, `QuotaExceeded=429`؛ map یکسان در REST/MCP ولی قالب خطا متناسب transport.

## تمرکز بازبینی

۱. مسیرهای بدون نسخه و فایل و diagnostics نباید راه دور زدن auth باشند؛ T07 تا T10.
۲. state سراسری و cache نباید هویت دو کاربر هم‌زمان را مخلوط کند؛ T05 و T06.
۳. OIDC وب به معنی سازگاری MCP نیست؛ resource binding و ثبت کلاینت واقعاً آزموده شوند؛ T01 و T16.
۴. crash بین نوشتن فایل و DB یا پس از claim job نباید خروجی ناقص منتشر کند؛ T11 تا T14.
۵. توکن کوتاه‌عمر، نشست وب، کلید شخصی و لغو اتصال رفتار ابطال متفاوت دارند؛ T03، T04، T17 و آزمون نهایی.

## وظایف به ترتیب وابستگی

### T01 ـ اثبات سازگاری هویت و MCP؛ پیش‌نیاز همهٔ کد محصول

فایل‌ها: ایجاد `docs/mcp/compatibility.md`، `deploy/identity.compose.yaml` و `backend/tests/integration/test_mcp_oauth_compatibility.py`.

- [ ] نسخهٔ SDK، Keycloak و دو کلاینت هدف را ثبت؛ نمونهٔ جدا از محصول برای OAuth آماده کن. تنظیمات realm/client در سند شامل PKCE، audience، resource، redirect دقیق و سیاست محدود ثبت کلاینت باشد.
- [ ] تست discovery → challenge → login/consent → token → tool را ابتدا با اعتبارنامهٔ غلط شکست بده، سپس اعتبارنامهٔ معتبر را بپذیر. issuer/audience/resource غلط باید رد شوند.
- [ ] مسیر logout و refresh و ثبت کلاینت را در Claude Code و یک کلاینت گرافیکی واقعی ثبت کن؛ client secret مدیریتی یا ثبت آزاد نامحدود منتشر نشود.
- [ ] `cd backend && python -m pytest tests/integration/test_mcp_oauth_compatibility.py -v`؛ موفقیت یعنی جریان واقعی هر دو کلاینت و موارد منفی ثبت شده‌اند، نه صرفاً mock سبز. ناسازگاری، مانع ادامهٔ وابستگی است.

### T02 ـ متادیتای SQL و migration

فایل‌ها: ایجاد `backend/infrastructure/database.py`، `backend/migrations/001_identity_resources_jobs.sql` و `backend/tests/test_identity_schema.py`.

- [ ] تست ابتدا schema مفقود را نشان دهد؛ سپس جداول users، web_sessions، resources، personal_tokens، analysis_jobs و audit_events مطابق spec ساخته شوند.
- [ ] تست PostgreSQL واقعی: uniqueness زوج issuer/sub و owner/idempotency، soft-delete، rollback تراکنش چندجدولی و عدم FK. migration در DB خالی و اجرای مجدد کنترل‌شده نتیجهٔ مشخص بدهد.
- [ ] `cd backend && python -m pytest tests/test_identity_schema.py -v`؛ تمام موارد سبز. credentials SQL نقش حداقلی و connection lifecycle مشخص باشد.

### T03 ـ principal و اعتبارسنجی access token

فایل‌ها: ایجاد `backend/auth/principal.py`، `backend/auth/validation.py` و `backend/tests/test_auth_validation.py`.

- [ ] تست‌های signature، alg نامجاز، issuer، audience، exp، nbf، ID token، scope و حساب غیرفعال را بنویس و شکست مرتبط را مشاهده کن.
- [ ] validator با discovery/JWKS از issuer پیکربندی‌شده، cache محدود و refresh روی kid جدید ساخته شود؛ issuer دلخواه از توکن دریافت نشود.
- [ ] `cd backend && python -m pytest tests/test_auth_validation.py -v`؛ principal معتبر و رد همهٔ ورودی‌های نامعتبر بدون network دلخواه.

### T04 ـ نشست وب و OIDC

فایل‌ها: ایجاد `backend/auth/web_sessions.py`، `backend/api/routers/auth.py` و `backend/tests/test_auth_web.py`.

- [ ] تست failing برای login/callback با state و nonce و PKCE، CSRF، open redirect، session fixation، logout و refresh هم‌زمان بنویس.
- [ ] BFF با توکن رمز‌شده در DB و کوکی مطابق R1؛ session id پس از ورود rotate شود، return_to فقط مسیر داخلی مجاز، endpointهای login/callback/me/logout مطابق spec.
- [ ] `cd backend && python -m pytest tests/test_auth_web.py -v`؛ تمام حالت‌ها سبز، هیچ token در پاسخ مرورگر یا log نباشد.

### T05 ـ رجیستری مالکیت و runtime ایزوله

فایل‌ها: ایجاد `backend/infrastructure/resource_repository.py` و `backend/tests/test_resource_ownership.py`؛ تغییر `backend/orchestrator/runtime_paths.py`.

- [ ] تست دو کاربر با resource_id یکسان در نوع‌های متفاوت، path traversal، symlink، cache و concurrent access را قرمز کن.
- [ ] repository قرارداد بالا را با SQL پارامتری و مسیر UUID داخلی پیاده کند؛ root tenant فقط زیر volume باشد؛ resource بدون owner رد شود.
- [ ] `cd backend && python -m pytest tests/test_resource_ownership.py -v`؛ هیچ read/write متقاطع یا خروج از root رخ ندهد.

### T06 ـ facade مجاز و مدل‌های مشترک

فایل‌ها: ایجاد `backend/application/contracts.py`، `backend/application/authorized_spatial.py` و `backend/tests/test_authorized_spatial.py`.

- [ ] تست facade با دو principal و درخواست هم‌زمان و جعل user_context/metadata؛ تست mock بررسی کند engine فقط پس از مجوز صدا زده شده است.
- [ ] resolver با config صریح هر tenant و استفاده از OrchestratorService فعلی؛ قراردادهای چهار عملیات مقدماتی بالا و ورودی منع path/URL دلخواه را بساز.
- [ ] `cd backend && python -m pytest tests/test_authorized_spatial.py -v`؛ نتیجهٔ GIS برای مالک حفظ شود و هویت از body پذیرفته نشود.

### T07 ـ اتصال auth در مرز برنامه

فایل‌ها: تغییر `backend/api/main.py`، `backend/api/support.py`؛ ایجاد `backend/tests/test_api_auth_boundary.py`.

- [ ] جدول routeهای واقعی برنامه را پیمایش کن؛ مسیرهای دادهٔ قدیم و جدید بدون اعتبارنامه باید 401 شوند. health عمومی فقط liveness و Swagger در تولید مدیریتی باشد.
- [ ] resolver و middleware/dependency سیاست دسترسی را سیم‌کشی کن؛ health عمومی engine diagnostics برنگرداند. bypass فقط fixture تست تزریقی باشد، نه متغیر قابل فعال‌سازی تولید.
- [ ] `cd backend && python -m pytest tests/test_api_auth_boundary.py -v`؛ تمام routeهای واقعی inventory شده و حفاظت fail-closed باشد.

### T08 ـ پروژه و dataset

فایل‌ها: تغییر `backend/api/routers/projects.py`، `backend/api/routers/data_sources.py`؛ ایجاد `backend/tests/test_api_project_ownership.py`.

- [ ] create/list/get/attach کاربر مالک را تست کن؛ شناسهٔ خارجی و pagination نباید داده یا شمارش کاربر دیگر را نشان دهند.
- [ ] تمام عملیات این دو router به facade هویت‌دار متصل و ایجاد resource در registry تراکنشی شود.
- [ ] `cd backend && python -m pytest tests/test_api_project_ownership.py -v`؛ API قدیم و جدید با fixture دو کاربر سبز شوند.

### T09 ـ upload و connector

فایل‌ها: تغییر `backend/api/routers/uploads.py`، `backend/api/routers/data_source_connectors.py`؛ ایجاد `backend/tests/test_upload_access_policy.py`.

- [ ] تست حد 100 MiB، سهمیه 1 GiB، zip-slip، symlink، content غلط، SSRF و redirect به IP خصوصی بنویس.
- [ ] فایل در tenant staging ذخیره و پس از validation آماده شود؛ connector فقط تنظیم مجاز مدیر، upload list/download با مالکیت.
- [ ] `cd backend && python -m pytest tests/test_upload_access_policy.py -v`؛ فایل ردشده publish نشود و سهمیه پس از شکست آزاد شود.

### T10 ـ خروجی و مسیرهای حساس باقی‌مانده

این مرحله به سه task مستقل حداکثر سه‌فایلی اجرا شود:
- T10a: `backend/api/routers/requests_outputs.py`، `backend/api/routers/query_planner.py`، `backend/tests/test_request_output_ownership.py`.
- T10b: `backend/api/routers/plugins_settings.py`، `backend/api/routers/weights.py`، `backend/tests/test_admin_route_permissions.py`.
- T10c: `backend/api/routers/system.py`، `backend/application/authorized_spatial.py`، `backend/tests/test_diagnostics_redaction.py`.

- [ ] برای هر زیرtask ابتدا موارد foreign request/file/report/feedback و نقش عادی روی تنظیمات مدیریتی را شکست بده؛ تمام verbها و aliasها پوشش داده شوند.
- [ ] کنترل مالکیت خروجی و محدودیت path و sanitization را پیش از بازکردن فایل اجرا کن؛ feedback فقط متعلق به درخواست همان مالک باشد.
- [ ] اجرای جداگانهٔ هر فایل آزمون و سپس `cd backend && python -m pytest tests/test_api_auth_boundary.py tests/test_request_output_ownership.py tests/test_admin_route_permissions.py tests/test_diagnostics_redaction.py -v`؛ 401/403/404 و redaction مطابق spec.

### T11 ـ ذخیرهٔ اتمیک و migration دادهٔ قدیمی

فایل‌ها: تغییر `backend/orchestrator/project_store.py`؛ ایجاد `backend/scripts/migrate_resource_ownership.py` و `backend/tests/test_ownership_migration.py`.

- [ ] تست dry-run بدون mutation، نگاشت نامعتبر، بی‌مالک، قطع وسط migration، rerun و checksum را قرمز کن.
- [ ] CLI با manifest ورودی صریح و گزارش quarantine و staging/rename بساز؛ در maintenance اجرا شود؛ reconcile رجیستری/فایل orphan را خصوصی نگه دارد.
- [ ] `cd backend && python -m pytest tests/test_ownership_migration.py -v`؛ rerun داده را تکرار/حذف نکند و اولین کاربر مالک خودکار نشود.

### T12 ـ صف پایدار و idempotency

فایل‌ها: ایجاد `backend/jobs/repository.py`، `backend/jobs/service.py` و `backend/tests/test_analysis_job_queue.py`.

- [ ] PostgreSQL واقعی: دو submit هم‌زمان یک کلید، body متفاوت، سهمیه، دو claim و rollback را ابتدا failing کن.
- [ ] claim با تراکنش و row lock/`SKIP LOCKED`، lease و owner؛ سقف یک running و ده queued در transaction اعمال شود. `submit` فقط اعتبارسنجی/ثبت کند.
- [ ] `cd backend && python -m pytest tests/test_analysis_job_queue.py -v`؛ یک job و claim یکتا، conflict=409 و quota=429.

### T13 ـ worker و توقف واقعی

فایل‌ها: ایجاد `backend/jobs/worker.py`، `backend/jobs/executor.py` و `backend/tests/test_analysis_worker_recovery.py`.

- [ ] تست process واقعی: crash، lease expiry، deadline ۱۵ دقیقه با clock کوتاه‌شدهٔ تست، قطع client و shutdown را قرمز کن.
- [ ] execution در subprocess با runtime هویت‌دار و heartbeat؛ timeout فرزند را terminate/kill و join کند. lease منقضی fail شود و GIS خودکار دوباره اجرا نشود.
- [ ] `cd backend && python -m pytest tests/test_analysis_worker_recovery.py -v`؛ هیچ فرایند یتیم یا خروجی ناقص آماده باقی نماند.

### T14 ـ REST برای job و لینک نقشه

فایل‌ها: ایجاد `backend/api/routers/analysis_jobs.py` و `backend/tests/test_analysis_jobs_api.py`؛ تغییر `backend/api/main.py`.

- [ ] submit=202، status، result پیش از آمادگی، failure، foreign id و لینک دانلود احراز‌شده را تست کن؛ restart برنامه persistence را حفظ کند.
- [ ] سه endpoint spec و لینک workspace احراز‌شده با شناسهٔ request معتبر، بدون token در URL؛ منابع خروجی فقط پس از تطبیق مالک ثبت شوند.
- [ ] `cd backend && python -m pytest tests/test_analysis_jobs_api.py -v`؛ هیچ درخواست HTTP تا پایان GIS بلوکه نشود.

### T15 ـ هفت ابزار MCP

فایل‌ها: ایجاد `backend/mcp_server/tools.py`، `backend/mcp_server/app.py` و `backend/tests/test_mcp_tools.py`.

- [ ] discovery و فراخوانی واقعی از client SDK با transport HTTP در subprocess؛ ابزارها، schema، scope و هویت دو کاربر را قرمز کن.
- [ ] ابزارها به facade/JobService متصل شوند؛ error استاندارد، pagination و سقف 256 KiB و بدون path/secret؛ مسیر job با REST یکسان باشد.
- [ ] `cd backend && python -m pytest tests/test_mcp_tools.py -v`؛ تمام ابزارها با دادهٔ آزمایشی و موارد منفی سبز.

### T16 ـ mount، metadata و proxy

فایل‌ها: تغییر `backend/api/main.py` و `deploy/nginx.conf`؛ ایجاد `backend/tests/integration/test_mcp_http_routing.py`.

- [ ] درخواست ناشناس MCP، metadata path متناسب resource، Origin مجاز/نامجاز، بدون Origin و مسیر با slash متفاوت را تست کن؛ fallback HTML نباید رخ دهد.
- [ ] mount و lifecycle SDK انتخاب‌شده و issuer واقعی T01؛ Nginx مسیرهای auth/metadata/MCP را قبل SPA route کند، buffering/cache خاموش و پراکسی مورد اعتماد محدود باشد.
- [ ] `cd backend && python -m pytest tests/integration/test_mcp_http_routing.py -v`؛ HTTP واقعی پشت Nginx، OAuth و نسخهٔ پروتکل ثبت‌شده عبور کنند.

### T17 ـ کلید شخصی و نشست‌های حساب

فایل‌ها: ایجاد `backend/auth/personal_tokens.py`، `backend/api/routers/account.py` و `backend/tests/test_account_credentials.py`.

- [ ] نمایش یک‌باره، digest، پیش‌فرض ۳۰/حداکثر۹۰ روز، scope فراتر از مالک، revoke فوری و لیست فقط نشست‌های مالک را قرمز کن.
- [ ] key validation به قرارداد T03 متصل شود، مسیرهای token/session با CSRF و audit محافظت شوند؛ revoke دیگران 404.
- [ ] `cd backend && python -m pytest tests/test_account_credentials.py -v`؛ plaintext در DB و list/log ظاهر نشود.

T17b فایل‌ها: تغییر `backend/auth/validation.py` و `backend/api/routers/account.py`؛ ایجاد `backend/tests/test_account_revocation.py`.

- [ ] کلید شخصی در مسیر bearer مشترک REST/MCP resolve شود؛ تست نشان دهد پس از ابطال در درخواست بعدی هر دو transport رد می‌شود. کلید را با پیشوند مشخص از JWT جدا کن و هیچ fallback روی JWT نامعتبر نداشته باش.
- [ ] ابطال نشست محلی و revoke توکن refresh در issuer و پنجرهٔ حداکثر پنج‌دقیقه‌ای access token را تست کن؛ قطع issuer نباید نشست محلی ابطال‌شده را فعال نگه دارد، retry revoke در صف مدیریتی ثبت شود.
- [ ] `cd backend && python -m pytest tests/test_account_revocation.py -v`؛ دسترسی مالک و غیرمالک و رفتار پس از revoke پوشش داده شوند.

### T18 ـ audit و وابستگی‌های قابل تکرار

T18a فایل‌ها: ایجاد `backend/auth/audit.py` و `backend/tests/test_audit_privacy.py`؛ تغییر `backend/application/authorized_spatial.py`.

- [ ] تست audit مالک، نتیجهٔ مجوز، correlation id و حذف credential/query حساس را قرمز و سپس سبز کن.
- [ ] `cd backend && python -m pytest tests/test_audit_privacy.py -v`؛ کاربر فقط رویدادهای خودش را دریافت کند.

T18c فایل‌ها: تغییر `backend/api/routers/account.py`؛ ایجاد `backend/application/account_service.py` و `backend/tests/test_account_usage_activity.py`.

- [ ] endpointهای usage/activity با pagination و محدودیت مالک را ابتدا تست کن؛ جمع اندازه و تعداد job فقط دادهٔ همان مالک و بدون محتوای query حساس باشد.
- [ ] `cd backend && python -m pytest tests/test_account_usage_activity.py -v`؛ شمارش و جزئیات کاربران دیگر دیده نشود.

T18b فایل‌ها: تغییر `backend/pyproject.toml`؛ ایجاد `backend/requirements.lock` و `backend/tests/test_production_configuration.py`.

- [ ] dependencyهای تثبیت‌شدهٔ T01 و SQL/OIDC انتخاب‌شده را lock کن؛ config فاقد issuer/key/DB و secret پیش‌فرض در تولید باید fail-closed باشد.
- [ ] `cd backend && python -m pytest tests/test_production_configuration.py -v`؛ build تمیز با lock تکرارپذیر باشد.

### T19 ـ طراحی UI و اتصال به سامانهٔ فعلی

قبل از کد، تکمیل `.planning/design/screens/s3geo-mcp/design.md` و prototype و بازبینی designer/design-critic طبق workflow پروژه؛ صفحهٔ معرفی و login/account و expired session شامل mobile و RTL باشد.

T19a فایل‌ها: ایجاد `frontend/src/lib/auth.ts` و `frontend/src/lib/auth.test.ts`؛ تغییر `frontend/src/lib/api.ts`.

- [ ] تست failing: cookie session، CSRF، 401 و retry محدود؛ token در storage ذخیره نشود. client API را با BFF همسو کن.

T19b فایل‌ها: ایجاد `frontend/src/components/auth/AuthBoundary.tsx` و `frontend/src/components/auth/AuthBoundary.test.tsx`؛ تغییر `frontend/src/App.tsx`.

- [ ] ورود و بازگشت به workspace، حفظ draft غیرحساس پس از انقضا و عدم نمایش دادهٔ حساب قبلی بعد از logout را ابتدا تست کن و پیاده کن.

T19c فایل‌ها: ایجاد `frontend/src/pages/McpLanding.tsx`، `frontend/src/pages/McpDocs.tsx` و `frontend/src/pages/McpLanding.test.tsx`.

- [ ] معرفی عمومی، URL copy، مثال و راهنمای اتصال آزموده‌شده، keyboard و حالت خطای clipboard؛ بدون ادعای پشتیبانی آزمایش‌نشده.

T19d فایل‌ها: ایجاد `frontend/src/pages/Account.tsx`، `frontend/src/pages/Account.test.tsx`؛ تغییر `frontend/src/App.tsx`.

- [ ] لیست/ایجاد/ابطال key و نشست، نمایش یک‌باره، مصرف و خطاها را تست و اجرا کن؛ `/docs` معرفی MCP با Swagger اشتباه نشود.

T19e فایل‌ها: تغییر `frontend/package.json`؛ ایجاد `frontend/vitest.config.ts` و `frontend/src/test/setup.ts`.

- [ ] پیش از T19a ابزار Vitest/Testing Library و jsdom تثبیت و فعال شود؛ فایل lock وابستگی نیز در task مجزای تک‌فایلی ثبت شود.
- [ ] `cd frontend && npm test -- --run`، `npm run lint` و `npm run build`؛ سپس browser QA در 360/768/1440 و جریان واقعی ورود/خروج. script `test` در همین task تعریف شود.

### T20 ـ بستهٔ استقرار و آزمون نهایی

T20a فایل‌ها: تغییر `docker-compose.yaml` و `.env.example`؛ ایجاد `deploy/worker.Dockerfile`.

- [ ] سرویس‌های PostgreSQL/Keycloak/worker و healthcheck و volume و secretهای placeholder؛ همسانی envها با config و شبکهٔ داخلی. اتصال compose هویت T01 صریح باشد؛ هیچ DB host port عمومی.
- [ ] `docker compose --env-file .env.example config --quiet` با placeholderهای غیرمحرمانه باید موفق شود؛ build و health واقعی در staging جداگانه بررسی شوند.

T20b فایل‌ها: ایجاد `docs/mcp/coolify-runbook.md`، `docs/mcp/client-guide.fa.md` و `backend/tests/integration/test_mcp_end_to_end.py`.

- [ ] runbook DNS، TLS، trusted proxy، backup/restore، migration dry-run/maintenance، quarantine، smoke و rollback خصوصی را با فرمان و معیار خروج ثبت کند.
- [ ] راهنمای کاربر از افزودن URL و consent تا upload وب، انتخاب dataset، تحلیل و لینک نقشهٔ احراز‌شده؛ کلاینت و نسخهٔ آزموده‌شده ثبت شود.
- [ ] end-to-end دو کاربر: ورود، upload، ابزار MCP، job، نتیجه، map و دانلود؛ foreign id و revoked key رد شوند. DB/worker/proxy واقعی استفاده شوند.
- [ ] `cd backend && python -m pytest tests/integration/test_mcp_end_to_end.py -v`؛ سپس مجموعهٔ تست مرتبط و regression API/engine فعلی. `npm run build` و browser QA نهایی فقط بعد از آخرین تغییر مربوط تکرار شوند.
- [ ] پیش از commit بازبینی security-engineer و قبل از انتشار بازبینی معماری/امنیت و Design Gate لازم است. backup restore باید تمرین شده باشد؛ انتشار عمومی فقط پس از عبور معیارهای spec.

## ترتیب و نقاط توقف

### اصلاحات الزامی حاصل بازبینی مستقل

این موارد بخشی از وظایف و ترتیب اجرا هستند، نه backlog اختیاری:

- T01 نگاشت grant/session کلاینت MCP به owner و ابطال سمت Keycloak را با credential مدیریتی حداقلی اثبات کند. T02 جدول `oauth_connections` و `storage_reservations` را نیز بسازد؛ T17b تست revoke واقعی اتصال MCP و پنجرهٔ access token را اضافه کند.
- T10a علاوه بر مالکیت، تمام `/query`های قدیم/جدید را به JobService وصل کند؛ چون T12 تا T14 پیش‌نیاز است، بخش execution آن پس از T14 اجرا شود. تست سهمیهٔ اشباع از مسیر قدیمی و پاسخ 202 پس از انتظار ۲۰ثانیه‌ای لازم است. در T19a client API هم نتیجهٔ فوری و هم job receipt را پشتیبانی کند.
- T09 رزرو تراکنشی سهمیه برای دو upload هم‌زمان را با PostgreSQL واقعی تست کند؛ T13 نوشتن خروجی را با reservation و سقف 250 MiB و بودجهٔ باقی‌مانده محدود کند و T11 staging رهاشده را reconcile کند. jobی که بودجهٔ خروجی را پر کند fail و خروجی ناقص آن خصوصی بماند.
- T18b فقط تثبیت dependency و lock باشد. بلافاصله پس از آن T18d اجرا شود: ایجاد `backend/config/settings.py`، تغییر `backend/api/main.py` و ایجاد `backend/tests/test_production_configuration.py`؛ تست ابتدا startup با issuer/DB/secret مفقود را failing و سپس fail-closed کند. مالکیت فایل تست config از T18b به T18d منتقل می‌شود.
- پس از T14، T14b اجرا شود: ایجاد `backend/application/resource_lifecycle.py`، `backend/api/routers/resource_lifecycle.py` و `backend/tests/test_resource_deletion.py`؛ soft-delete مالک، 404 فایل، 409 job فعال و رفتار پروژهٔ دارای فرزند را تست و پیاده کند.
- سپس T14c: ایجاد `backend/scripts/purge_deleted_resources.py` و `backend/tests/test_resource_purge.py`؛ تغییر `backend/infrastructure/resource_repository.py`؛ purge پس از ۳۰ روز، عدم حذف دادهٔ فعال/مالک دیگر، resume پس از crash، آزادسازی سهمیه فقط بعد از پاک‌شدن فیزیکی و rerun را تست کند. ثبت router در `backend/api/main.py` در یک task تک‌فایلی جدا انجام شود.

T01 → T18b → T02 → T03/T04/T05 → T06 → T07 → T08/T09/T10 → T11 → T12 → T13 → T14 → T15 → T16 → T17 → T18a/T18c → طراحی T19 → T19e → T19a/T19b/T19c/T19d → T20.
T19e قبل از T19a اجرا شود؛ lock frontend بلافاصله پس از نصب تثبیت شود. T18b قبل از نصب dependency محصول اجرا شود و با نسخهٔ حاصل T01 همسو بماند. slash در نمودار یعنی قابلیت اجرای مستقل پس از وابستگی، نه مجوز اجرای هم‌زمان mutationهای shared state. روش پیش‌فرض فعلاً اجرای ترتیبی در همین chat است؛ worker اجرای GIS جزء محصول است، نه عامل کدنویسی.

## بازبینی Gate 2 و محدودیت‌ها

- R1: T01/T03/T04/T17؛ R2: T05 تا T11؛ R3: T15/T16؛ R4: T09/T11 تا T14؛ R5: T19؛ R6: T20.
- هر task فایل، خروجی، آزمون و وابستگی دارد؛ وضعیت همه unchecked است. Gate 2 در حد کامل بودن برنامه بررسی شده و تست اجرایی هنوز انجام نشده است.
- UI Design Gate هنوز انجام نشده و مانع شروع کدنویسی UI است؛ مانع آماده‌سازی این plan نیست.
- منابع سرور، DNS موجود، SMTP و دادهٔ واقعی مهاجرت هنوز مشاهده نشده‌اند. هنگام اجرای مربوط بررسی می‌شوند؛ مقدار محرمانه داخل سند یا git قرار نگیرد.
- نیاز به Keycloak و PostgreSQL تصمیم فنی پیشنهادی جدید است؛ سازگاری واقعی OAuth و ظرفیت اجرای تحلیل شرط شروع rollout است، نه فرض قطعی.
