# CampusHire — one image serving both the Vue frontend and the Flask API.

# ── 1. Build the Vue app ─────────────────────────────────────────────────────
FROM node:20.19-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Same origin as the API, so a relative base works for every page.
ENV VITE_API_BASE_URL=/api
RUN npm run build

# ── 2. Python runtime ────────────────────────────────────────────────────────
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
# Pango/HarfBuzz are the system libraries WeasyPrint needs at import time.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt gunicorn psycopg2-binary
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
ENV FRONTEND_DIST=/app/frontend/dist PORT=10000
EXPOSE 10000
# bootstrap_db is idempotent; without it the roles table is empty and login fails.
CMD python -m scripts.bootstrap_db && exec gunicorn app:app --bind 0.0.0.0:$PORT \
    --workers 2 --threads 4 --timeout 60 --access-logfile - --error-logfile -
