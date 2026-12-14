# ماتریس پذیرش رابط هسته 0.8.0

تمام ۴۵ عملیات، ۴۳ تابع client و ۲۷ مؤلفه در JSON همراه ثبت شده‌اند. وجود مسیر هم‌شکل، سازگاری schema یا policy را اثبات نمی‌کند؛ gateway کامل هنوز پیاده نشده است.

| Method | مسیر هسته | مسیر هم‌شکل فعلی S3Geo | پذیرش قرارداد میزبان |
|---|---|---|---|
| GET | `/` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/health` | `/api/v1/health` | اجرا نشده |
| GET | `/projects` | `/api/v1/projects` | اجرا نشده |
| POST | `/projects` | `/api/v1/projects` | اجرا نشده |
| GET | `/projects/{project_id}` | `/api/v1/projects/{id}` | اجرا نشده |
| GET | `/projects/{project_id}/data-sources` | `/api/v1/projects/{id}/data-sources` | اجرا نشده |
| POST | `/uploads/raster` | `/api/v1/uploads/raster` | اجرا نشده |
| POST | `/uploads/vector` | `/api/v1/uploads/vector` | اجرا نشده |
| GET | `/uploads` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/uploads/{upload_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/uploads/{upload_id}/file` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/data-sources/{upload_id}` | `/api/v1/data-sources/{id}` | اجرا نشده |
| DELETE | `/data-sources/{upload_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| PATCH | `/data-sources/{upload_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/data-sources/{upload_id}/preview` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/csv-table` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/wms` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/connectors` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/connectors/preview` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/connect` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/postgis` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/wfs` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/data-sources/url` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/plugins` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/plugins/{plugin_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| PATCH | `/plugins/{plugin_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/plugins/{plugin_id}/config` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| PUT | `/plugins/{plugin_id}/config` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/settings/runtime` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/settings/llm/smoke-test` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}/map-layers` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}/outputs` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/requests/{request_id}/outputs/save` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}/outputs/files` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}/outputs/files/{filename}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/requests/{request_id}/documents/{filename}` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| GET | `/weights` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/weights/save` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/weights/reload` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/weights/proposals/apply` | نیاز به mapping یا مسیر جدید | اجرا نشده |
| POST | `/planner/intent` | `/api/v1/planner/intent` | اجرا نشده |
| POST | `/query` | `/api/v1/query` | اجرا نشده |
| POST | `/feedback` | نیاز به mapping یا مسیر جدید | اجرا نشده |

## مؤلفه‌ها

اجرای archive فقط پنج ابزار اصلی را در دو اندازه کنترل کرد؛ به معنای آزمون تمام فرم‌ها نیست. مؤلفه‌های mountنشده در baseline اصلی هم mount نبودند؛ این وضعیت حذف توسط S3Geo محسوب نمی‌شود.

| مؤلفه | وضعیت upstream | پذیرش در S3Geo |
|---|---|---|
| ArtifactLink | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| DataSourcePreviewMap | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| FeedbackPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| InspectorPanel | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| Layout | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| MapStage | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| MapViewer | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| Modal | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| OutputFilesPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| PluginConfigModal | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| PluginManagerPanel | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| ProjectPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| ProjectSummary | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| QueryPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| QueryProgressStepper | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| RealtimeProgressModal | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| RequestsPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| ResponsePanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| SettingsPanel | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| Sidebar | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| TopQueryBar | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| UploadBrowser | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| UploadPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| WeightsPanel | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
| WorkbenchDrawer | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| WorkbenchSidebar | فعال در App یا وابستگی آن | در انتظار adapter و آزمون واقعی |
| WorkspaceTabs | موجود، mountنشده | در انتظار adapter و آزمون واقعی |
