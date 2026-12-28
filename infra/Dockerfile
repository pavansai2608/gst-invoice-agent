FROM ghcr.io/astral-sh/uv:0.12.0 AS uv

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
COPY review_app ./review_app
COPY infra/render_start.py ./infra/render_start.py
RUN useradd --create-home --uid 10001 app
USER app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
# For the backend. Compose gives the review screen its own check.
HEALTHCHECK --interval=10s --timeout=8s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ['BACKEND_PORT']}/health\", timeout=5)"]
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn backend.api.main:create_app --factory --host 0.0.0.0 --port \"$BACKEND_PORT\""]
