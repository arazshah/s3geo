# S3Geo

محصول عمومی S3Geo: سایت، حساب کاربری، مالکیت داده، MCP و بستهٔ استقرار اختصاصی Coolify.
هستهٔ تحلیل در [smart_spatial_system](https://github.com/arazshah/smart_spatial_system) مستقل است و commit مصرفی در `core.lock.json` تثبیت می‌شود.

- پکیج محصول: `services/public_api/s3geo_public`
- رابط عمومی: `frontend/src/public`
- استقرار: `compose.coolify.yaml`
- [راهنمای Coolify](docs/mcp/coolify-runbook.md)
- [راهنمای کاربر و MCP](docs/mcp/client-guide.fa.md)
- [وضعیت و محدودیت‌های اجرا](docs/mcp/implementation-progress.md)

این نسخه برای staging و ارزیابی آماده شده است؛ ساخت هر دو image و تست‌های محلی موفق‌اند؛ نصب تولیدی و OAuth واقعی روی دامنه هنوز تأیید نشده‌اند. نسخهٔ نخست یک لایهٔ GeoJSON و چهار عملیات مشخص را عرضه می‌کند؛ تمام قابلیت‌های هسته به محصول عمومی متصل نیستند.

## آزمون

در virtualenv مستقل، dependencyهای `services/public_api/requirements.lock` و هسته از commit قفل‌شده نصب شوند. `S3GEO_TEST_DATABASE_URL` باید به PostgreSQL آزمایشی اشاره کند؛ هر تست schema اختصاصی ایجاد و حذف می‌کند.

```bash
PYTHONPATH=services/public_api python -m pytest services/public_api/tests backend/tests/test_coolify_compose_isolation.py -q
cd frontend
npm ci
npm test -- --run
npm run lint
npm run build
```

پوشهٔ قدیمی `backend` و compose توسعه برای مقایسه و سازگاری باقی مانده‌اند؛ Compose عمومی API قدیمی را اجرا نمی‌کند. تغییرات جاری الگوریتم‌های آن از این کار جدا هستند. هیچ فرمان `down -v` یا prune برای استقرار لازم نیست.
