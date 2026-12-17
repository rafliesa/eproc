# Build every application image from the repository root.
FROM ghcr.io/astral-sh/uv:0.11.21 AS uv

FROM node:24-slim AS web-build
WORKDIR /src
RUN npm install --global pnpm@11.27.0
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

FROM nginx:1.29-alpine AS web
COPY infrastructure/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY infrastructure/nginx/headers.conf /etc/nginx/headers.conf
COPY --from=web-build /src/dist /usr/share/nginx/html

FROM python:3.13-slim AS python-packages
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /srv/eproc/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.13-slim AS runtime
RUN useradd --uid 10001 --create-home app
ENV PATH=/srv/eproc/backend/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/eproc/backend
COPY --from=python-packages /srv/eproc/backend/.venv .venv

# Browser layers come before the code so a release does not download them again.
FROM runtime AS browser
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
# The Node.js runtime inside Playwright needs libatomic, which the slim image omits.
RUN apt-get update && apt-get install --yes --no-install-recommends libatomic1 && \
    playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*

FROM browser AS worker
COPY backend/ ./
COPY Data/Data.xlsx /srv/eproc/Data/Data.xlsx
USER app
CMD ["python", "-m", "app.worker"]

FROM runtime AS api
COPY backend/ ./
COPY Data/Data.xlsx /srv/eproc/Data/Data.xlsx
USER app
# Only Nginx reaches this port, and it always replaces X-Forwarded-For.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--proxy-headers", "--forwarded-allow-ips", "*"]

FROM postgres:17 AS backup
RUN apt-get update && apt-get install --yes --no-install-recommends age && rm -rf /var/lib/apt/lists/*
