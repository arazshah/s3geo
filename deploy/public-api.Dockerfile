FROM python:3.12-slim-bookworm AS workbench
WORKDIR /build
COPY deploy/frontend.lock.json deploy/fetch-workbench.py /build/
RUN python /build/fetch-workbench.py /opt/s3geo/workbench

FROM python:3.12-slim-bookworm AS core
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY core.lock.json deploy/fetch-core.py /build/
RUN python /build/fetch-core.py

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY services/public_api/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
COPY --from=core /wheels /wheels
RUN pip install --no-deps /wheels/*.whl && rm -rf /wheels
RUN python -c "import numpy, shapely, geopandas; from shapely.geometry import Point; assert Point(0,0).buffer(1).area > 3"
COPY --from=workbench /opt/s3geo/workbench /opt/s3geo/workbench
COPY services/public_api /app
RUN pip install --no-deps . && useradd --uid 10001 --create-home app && mkdir -p /app/var && chown app:app /app/var
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["uvicorn", "s3geo_public.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--limit-concurrency", "32"]
