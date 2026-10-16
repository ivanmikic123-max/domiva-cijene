FROM python:3.13.13-alpine3.23 AS builder

ENV PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.11.8

RUN apk add --no-cache \
    gcc \
    musl-dev \
    libxml2-dev \
    libxslt-dev

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY crawler/ ./crawler/
# Shared code imported by the crawler (e.g. common/barcodes.py from output.py).
COPY common/ ./common/
# cities.csv (city-name map) is loaded at runtime by crawler/store/cities.py.
COPY enrichment/ ./enrichment/
# Domiva wrapper: runs the crawler, writes NDJSON for the Domiva importer.
COPY domiva_export.py ./domiva_export.py
RUN uv sync --frozen --no-dev

FROM python:3.13.13-alpine3.23 AS crawler

ENV PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN addgroup -S app && adduser -S app -G app

RUN apk add --no-cache \
    libxml2 \
    libxslt \
    tzdata

WORKDIR /app

COPY --from=builder /app /app
# /podaci is the shared object store (Domiva reads it as RAW_STORAGE_DIR).
RUN mkdir -p /podaci && chown -R app:app /app /podaci

USER app

# Domiva wrapper by default; run `crawler.cli.crawl` directly for the raw CSVs.
ENTRYPOINT ["python", "-m", "domiva_export"]
CMD ["--out", "/podaci"]