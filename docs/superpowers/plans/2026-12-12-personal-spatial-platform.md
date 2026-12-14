# برنامه پیاده‌سازی دستیار مکانی شخصی S3Geo

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** ارائه سایت معرفی، حساب و داده شخصی، live مبتنی بر فرانت‌اند اصلی، MCP و سوپرادمین با S3 خصوصی و سهمیه مدل مرکزی.

**Architecture:** هویت، مجوز، اشتراک، metadata، سهمیه و ذخیره‌سازی در s3geo قرار دارند. پکیج و فرانت‌اند اصلی با نسخه و checksum مشخص از انتشار مستقل هسته دریافت می‌شوند؛ اجرای محاسبات در worker ایزوله و دسترسی فایل از gateway محصول انجام می‌شود.

**Tech Stack:** React/Vite بالادستی برای live؛ React/TypeScript فعلی برای سایت و پنل؛ FastAPI، PostgreSQL، OIDC/Keycloak، worker فرایندی، ParsPack S3 و Docker/Coolify موجود.

**Spec:** `docs/platform-personal-assistant-spec.fa.md`

## Global Constraints

- فقط فضای شخصی؛ اشتراک خصوصی با کاربران مشخص؛ مدل مرکزی با سهمیه هر کاربر.
- تمام رابط‌ها انگلیسی؛ هسته در این سیشن تغییر نمی‌کند.
- live همان فرانت‌اند کامل بالادستی است؛ رابط محدود موجود معیار پذیرش نیست.
- داده مکانی ماندگار در S3؛ metadata و مجوز در PostgreSQL؛ فایل موقت ایزوله و پاک‌شونده.
- API خام با کلید مشترک و کلید S3 به مرورگر عرضه نمی‌شود.
- تأیید مالک برای این برنامه لازم است؛ اکنون فقط اسناد نوشته می‌شوند. SMTP طبق درخواست مالک به تعویق افتاده است.
- تغییرات قبلی کاربر در `backend/plugins/spatial_query_filter.py` و `backend/tests/test_spatial_query_filter.py` حفظ می‌شوند.

## Review Focus

۱. اشتراک پروژه نباید منابع اشتراکی دیگران را مجدداً واگذار کند؛ آزمون Task 4.
۲. لغو اشتراک هنگام صف/اجرا/دانلود و دورزدن آن با MCP؛ آزمون Task 4 و 7.
۳. اتصال مستقیم config/download در UI و نشست منقضی؛ آزمون Task 2 و 6.
۴. مصرف مدل در preview/retry/شکست و crash حسابداری؛ آزمون Task 5.
۵. جابه‌جایی نسخه هسته و artifact UI ناسازگار، یا restore ناقص DB/S3؛ آزمون Task 1 و 9.

## ترتیب و دروازه‌ها

Task 0 پس از تأیید برای تثبیت وضعیت انجام می‌شود. توسعه وابسته به قرارداد در Task 2 و جایگزینی live در Task 6 تا تحویل و پذیرش نسخه جدید هسته در Task 1 متوقف می‌مانند. طراحی داده/مجوز و محتوای سایت می‌توانند مستقل آماده شوند؛ اجرای کد نیازمند تأیید این برنامه است.

### Task 0: تثبیت وضعیت موجود و ثبت خط مبنا

**Files:** بررسی `docs/platform-deployment-state.md`، `core.lock.json`، `.github/workflows/public-platform.yml`؛ ایجاد `docs/verification/platform-baseline.md`.

**Interfaces:** ورودی: Git/Coolify فعلی؛ خروجی: SHA فعال، PRهای باز، تغییرات محلی متعلق به هر کار و نقشه rollback.

- [x] نسخه فعال و وضعیت PR #24 را تازه بررسی کن؛ بازبودن PR یا سبزبودن CI به معنی استقرار نیست.
- [x] تغییر نیمه‌تمام navigation test را به کار صحیح منتسب کن؛ پیش از شروع پیاده‌سازی، خط مبنای آزمون تمیز با حفظ ویرایش‌های کاربر بساز.
- [x] خروجی آزمون یک‌باره S3 و bootstrap مالک را ثبت و پس از تأیید اجرای موفق، فرمان موقت post-deploy متعلق به همین کار را حذف کن؛ فرمان دیگری جایگزین نشود.
- [x] baseline، وضعیت SMTP و rollback برنامه/داده را مستند کن. به هسته یا سرویس‌های دیگر دست نزن.

شواهد تکمیل Task 0: `docs/verification/platform-baseline.md`؛ وضعیت ادامه: `docs/verification/personal-platform-progress.md`.

### Task 1: دروازه پذیرش انتشار مستقل هسته

**Files:** Modify `core.lock.json`, `deploy/fetch-core.py`, `deploy/core_contract.py`; Create `deploy/frontend.lock.json`, `docs/core-ui-contract.json`; Test `tests/test_core_release_contract.py`.

**Interfaces:** مصرف خروجی `docs/core-next-release-request.fa.md`؛ تولید lock شامل `package_version`, `core_commit`, `frontend_artifact`, `frontend_sha256`, `contract_version` و ماتریس `panel/operation → route/policy/test`.

- [ ] آزمون رد version mismatch، artifact دست‌کاری‌شده و نبود پنل در ماتریس را بنویس و شکست آن را مشاهده کن.
- [ ] wheel و فرانت‌اند انتشار جدید را در محیط تمیز نصب/ساخت و قراردادهای تحویلی را اجرا کن؛ هیچ نسخه آینده‌ای را حدس نزن.
- [ ] fetch artifact را با allowlist منبع، checksum و استخراج امن پیاده کن؛ الگوریتم و فایل سورس هسته تغییر نکند.
- [ ] `pytest tests/test_core_release_contract.py -q` باید پاس شود؛ شواهد پنل‌به‌پنل ثبت شوند. تحویل ناقص به سیشن هسته بازگردد.
- [ ] بازبینی و commit محدود پس از موفقیت آزمون‌ها؛ هیچ fallback به رابط ساده به‌عنوان موفقیت پذیرفته نیست.

### Task 2: قرارداد gateway برای فرانت‌اند اصلی

**Files:** Create `services/public_api/s3geo_public/workbench_gateway.py`, `execution_context.py`; Modify `app.py`, `core_adapter.py`, `planning.py`; Create `services/public_api/tests/test_workbench_gateway.py`, `test_execution_context.py`.

**Interfaces:** `resolve_execution_context(actor, project_id, dataset_ids) -> ExecutionContext` شامل `actor_id`, `job_id`, `input_versions`, `runtime_root`, `effective_policy`؛ registry adapter مسیرهای دقیق Task 1 را به عملیات محصول وصل می‌کند. UI هرگز مسیر فایل/tenant معتبر را تعیین نمی‌کند.

- [ ] آزمون قرارداد هر endpoint ماتریس و جداسازی دو کاربر، دانلود باینری و config مجاز را ابتدا قرمز کن.
- [ ] مسیرهای کامل UI را با منابع محصول و worker هسته تطبیق بده؛ progress/outputs/errors قابل فهم برای همان UI باشند.
- [ ] برای هر اجرا runtime و settings snapshot مستقل بساز؛ global environment بین درخواست‌ها تغییر نکند. APIهای سراسری افزونه/وزن برای عضو مسدود و در مدیریت مرکزی اعمال شوند.
- [ ] `pytest services/public_api/tests/test_workbench_gateway.py services/public_api/tests/test_execution_context.py -q` با DB موقت و نسخه نصب‌شده هسته پاس شود؛ تست واقعی تحلیل برداری، رستری و اتصال‌های مصوب ماتریس نیز لازم است.
- [ ] تطبیق کامل UI و آزمون خروجی، سپس بازبینی امنیتی/کد و commit؛ هر شکاف باقی‌مانده صریح ثبت شود.

### Task 3: کتابخانه داده شخصی روی S3

**Files:** Modify `schema.sql`, `resources.py`, `storage.py`, `maintenance.py`; Create `dataset_versions.py`; Tests `test_dataset_versions.py`, `test_storage_lifecycle.py`.

**Interfaces:** `DatasetVersion(id, dataset_id, owner_id, storage_profile, object_key, sha256, size_bytes, format, crs)`؛ `resolve_dataset_version(actor, version_id, action)` در این مرحله فقط مالک را مجاز می‌داند؛ Task 4 همین نقطه را به مجوز مشترک گسترش می‌دهد.

- [ ] آزمون نسخه ثابت، تغییر منبع حین تحلیل، مالکیت و شکست upload/delete را بنویس و شکست مورد جدید را ببین.
- [ ] داده اصلی، نسخه، preview و artifact را به S3 خصوصی وصل کن؛ موجودیت legacy محلی فقط با copy/verify و نگاشت مالک منتقل شود.
- [ ] فهرست، جست‌وجو، مشخصات، وضعیت preview/analyzable، مصرف سهمیه، حذف نرم و بازیابی را به API محصول اضافه کن.
- [ ] `pytest services/public_api/tests/test_dataset_versions.py services/public_api/tests/test_storage_lifecycle.py -q` و put/get/delete واقعی روی prefix آزمایشی باید موفق باشند؛ آزمون ناشناس و مالک دیگر رد شود.
- [ ] بازبینی و commit؛ هیچ حذف منبع قدیمی پیش از verification مجاز نیست.

### Task 4: مجوز و اشتراک خصوصی مشترک live/MCP

**Files:** Create `permissions.py`, `sharing.py`; Modify `schema.sql`, `resources.py`, `store.py`, `worker.py`, `dataset_versions.py`; Tests `test_private_sharing.py`, `test_shared_output_access.py`.

**Interfaces:** `authorize_resource(actor, resource_id, action) -> AccessDecision`; `grant_access(owner, resource_id, recipient_id, permissions)`؛ `revoke_access(owner, grant_id)`؛ permissions از `view/analyze/download` و ویرایش فقط مالک.

- [ ] آزمون A مالک، B گیرنده و C بدون مجوز، اشتراک پروژه حاوی منبع متعلق به C، و جلوگیری از بازاشتراک را قرمز کن.
- [ ] grants، وابستگی خروجی به نسخه‌های ورودی و کنترل مرکزی مجوز را پیاده کن؛ raw S3 key و ID حدس‌زده‌شده مجوز محسوب نشوند.
- [ ] مجوز در ثبت/آغاز کار و تحویل artifact بررسی شود؛ لغو دسترسی job وابسته را متوقف و دسترسی‌های بعدی را ببندد.
- [ ] `pytest services/public_api/tests/test_private_sharing.py services/public_api/tests/test_shared_output_access.py -q` باید صف/اجرا/دانلود هم‌زمان با revoke را پوشش دهد.
- [ ] بازبینی و commit؛ endpoint وب و MCP از همین تصمیم مجوز استفاده کنند.

### Task 5: سهمیه سرویس مدل مرکزی

**Files:** Create `usage.py`, `model_gateway.py`; Modify `schema.sql`, `admin_settings.py`, `plan_preview.py`, `worker.py`; Test `test_model_quotas.py`.

**Interfaces:** `reserve_model_usage(actor, request_id, max_tokens) -> reservation`; `settle_model_usage(reservation_id, usage, outcome)`؛ `get_user_usage(actor, period)`؛ gateway داخلی سازگار با قرارداد model client هسته، با مجوز کوتاه‌عمر مختص job.

- [ ] آزمون preview + retry، سقف هم‌زمان، reset دوره، provider timeout و usage ناموجود را قرمز کن.
- [ ] تمام فراخوانی‌های مدل را از gateway مرکزی عبور بده؛ base URL مدل هسته به همین gateway محدود و هویت job سمت سرور صادر شود. کلید واقعی provider فقط نزد gateway بماند، نه مرورگر یا worker. محدودیت هر درخواست و سهمیه دوره‌ای پیش از فعال‌سازی توسط مدیر اجباری باشند.
- [ ] رزرو/تسویه idempotent، ثبت مصرف واقعی و reconciliation شکست/کرش را پیاده کن؛ هزینه تخمینی از usage واقعی متمایز باشد.
- [ ] `pytest services/public_api/tests/test_model_quotas.py -q` با provider آزمایشی و DB موقت پاس شود؛ سپس یک فراخوانی واقعی محدود با کلید امن سمت سرور آزموده شود.
- [ ] بازبینی امنیتی/کد و commit؛ بدون تنظیم سقف، فقط مسیر مدل غیرفعال بماند، نه داده و رابط کاربری.

### Task 6: انتشار فرانت‌اند اصلی در live و ورود مشترک

**Files:** Create `deploy/live-frontend.Dockerfile`, `deploy/live-nginx.conf`, `frontend-live/README.md` و پوشه artifact نسخه‌گذاری‌شده بدون دست‌کاری سورس بالادستی؛ Modify Composeها، `web.py`, `PublicApp.tsx`, `ProductPages.tsx`؛ Tests `tests/test_live_release.py`, `services/public_api/tests/test_web_auth.py`, `frontend/e2e/live.spec.ts`.

**Interfaces:** artifact قفل‌شده Task 1، gateway Task 2، نشست host-only و base path مشترک همان host؛ live build از public-site build جدا است.

- [ ] آزمون شناسایی build اصلی، هدایت CTA به live، auth/upload/download و نبود کلید سرویس در bundle را قرمز کن.
- [ ] همان UI اصلی را به adapter مصوب وصل کن؛ wrapper فقط ورود، مجوز و اتصال میزبان را انجام دهد و پنل‌ها را جایگزین نکند.
- [ ] سیاست دقیق callback، CSRF، refresh/logout و ورود تازه ادمین را اعمال کن؛ رفتار صحیح پس از انقضای نشست بررسی شود.
- [ ] build/lint/test رسمی فرانت‌اند هسته، آزمون قرارداد، و مرورگر دسکتاپ/موبایل با دو حساب اجرا شوند؛ ماتریس تمام پنل‌ها تأیید شود.
- [ ] SMTP پیش‌نیاز تکمیل ورود دارای تأیید ایمیل است؛ تا مالک تنظیمش نکرده، این بخش پذیرش نهایی ورود مسدود می‌ماند و تأیید ایمیل دور زده نمی‌شود.
- [ ] بازبینی و commit؛ پس از پذیرش UI اصلی، workspace ساده از مسیر اصلی محصول کنار گذاشته شود.

### Task 7: پنل کاربر و MCP بر یک مدل داده

**Files:** Modify `PrivateViews.tsx`, `api.ts`, `mcp_server.py`, `tools.py`, `product.py`; Create `frontend/src/public/DataLibrary.tsx`, `SharingPanel.tsx`; Tests `test_mcp_permissions.py`, `frontend/e2e/account.spec.ts`.

**Interfaces:** Task 3/4 برای My Data / Shared with me، Task 5 برای مصرف؛ PAT نام‌دار، scopeدار، قابل انقضا و لغو؛ همان dataset/version/job IDs در live و MCP.

- [ ] آزمون یک منبع مشترک در مرورگر و MCP، رد scope نامرتبط و لغو فوری PAT را قرمز کن.
- [ ] مدیریت پروژه/داده/توکن/اشتراک/مصرف و لینک live را به حساب کاربر وصل کن؛ secret فقط هنگام صدور نشان داده شود.
- [ ] دو کلاینت واقعی MCP را با حساب‌های جدا، اشتراک و revoke آزمون کن؛ کلید سراسری هسته یا S3 به کاربر داده نشود.
- [ ] آزمون‌های فوق و regression فرانت‌اند/بک‌اند پاس شوند؛ بازبینی و commit.

### Task 8: سایت اصلی و سوپرادمین کامل محصول

**Files:** Modify `ProductPages.tsx`, `Admin.tsx`, `admin.py`, `admin_settings.py`, `admin_store.py`; Create `frontend/src/public/CreatorPage.tsx`, `AdminContent.tsx`; Tests `test_admin_policy.py`, `frontend/e2e/admin.spec.ts`.

**Interfaces:** metadata نسخه/پدیدآورنده از منبع تأییدشده، کنترل مرکزی capability/model/quota/storage/content و audit با actor/reason/revision.

- [ ] آزمون نقش‌های عضو/اپراتور/مدیر/مالک، MFA و تفکیک global/user settings را قرمز کن.
- [ ] معرفی کامل هسته، پدیدآورنده، نصب PyPI، نمونه‌ها و راهنمای واقعی MCP را با محتوای انگلیسی و لینک معتبر منتشرپذیر کن.
- [ ] مدیریت کاربران و اشتراک‌ها، مدل/سهمیه، storage، قابلیت‌ها، صف، تاریخچه، محتوا و وضعیت نسخه را تکمیل کن؛ وضعیت مشاهده‌شده با صرف پیکربندی اشتباه نشود.
- [ ] مشاهده محتوای خصوصی توسط مدیر و تغییر policy audit شود؛ secret نمایش داده نشود و زیرساخت حساس همچنان rollout معتبر داشته باشد.
- [ ] آزمون‌های نقش و مرورگر مدیر پاس شوند؛ بازبینی امنیتی/کد و commit.

### Task 9: مهاجرت، پذیرش و انتشار نهایی

**Files:** Modify `.github/workflows/public-platform.yml`, Composeها، `docs/platform-release.md`; Create `docs/verification/personal-platform-acceptance.md`, `docs/restore-runbook.md`.

**Interfaces:** imageهای immutable، DB migration سازگار، منابع S3 با profile/version، rollback برنامه و restore هماهنگ داده.

- [ ] آزمون شکست artifact ناسازگار، مهاجرت افزایشی و restore آزمایشی DB+S3 را ابتدا طراحی/اجرا کن.
- [ ] در staging با کاربر A/B و مدیر، همه پنل‌های اصلی، داده خصوصی/مشترک، revoke، مدل/سهمیه، خطا، cancel و MCP واقعی را تأیید کن.
- [ ] پیش از برش ترافیک backup و restore جداگانه، سلامت و ظرفیت همین پروژه را ثبت کن؛ proxy یا سرویس‌های دیگر تغییر نکنند.
- [ ] CI کامل، image build و مرورگر باید موفق شوند؛ سپس فقط همین resource S3Geo منتشر و HTTPS/ورود/S3/job واقعی بررسی شوند.
- [ ] فرمان‌های یک‌باره پاک، SHAها و نتایج واقعی ثبت و محدودیت‌های باقی‌مانده اعلام شوند. هیچ معیار ناقص با برچسب «کامل» بسته نشود.

## اجرای پیشنهادی پس از تأیید

ابتدا پرامپت انتشار به سیشن مستقل هسته داده شود. اینجا فقط Task 0 و آماده‌سازی مستقلِ تأییدشده جلو بروند؛ سپس Task 1 دروازه شروع تطبیق live است. اجرای فازها در همین سیشن به‌صورت مرحله‌ای با بازبینی مستقل هر مرز امنیتی پیشنهاد می‌شود. الان هیچ task اجرایی شروع نشده است.
