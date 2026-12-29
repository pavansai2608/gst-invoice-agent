FROM ghcr.io/astral-sh/uv:0.12.0 AS uv

# The web app. Only its built server and the Node program go into the final image.
FROM node:24-trixie-slim AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.11-slim
COPY --from=uv /uv /usr/local/bin/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV UV_PROJECT_ENVIRONMENT=/app/.venv UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY alembic.ini ./
COPY backend ./backend
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=web /web/.next/standalone ./web
COPY --from=web /web/.next/static ./web/.next/static
COPY --from=web /web/public ./web/public
COPY infra/render_start.py ./infra/render_start.py
RUN useradd --create-home --uid 10001 app
USER app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
# For the backend. Compose gives the web app its own check.
HEALTHCHECK --interval=10s --timeout=8s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ['BACKEND_PORT']}/health\", timeout=5)"]
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn backend.api.main:create_app --factory --host 0.0.0.0 --port \"$BACKEND_PORT\""]
