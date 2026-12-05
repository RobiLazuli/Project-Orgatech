# ORGATECH: build frontend SvelteKit, lalu sajikan bersama API Flask dalam satu container.

FROM node:22-alpine AS frontend
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm install --no-audit --no-fund
COPY svelte.config.js vite.config.ts tsconfig.json ./
COPY src ./src
COPY static ./static
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FRONTEND_DIR=/app/frontend
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/orgatech ./orgatech
COPY backend/migrations ./migrations
COPY backend/wsgi.py ./
COPY --from=frontend /app/build ./frontend
RUN useradd --system --uid 10001 orgatech
USER orgatech
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"
# Migrasi dijalankan sebelum server. 1 worker: pembatas login disimpan di memori.
CMD ["sh", "-c", "python -m orgatech.migrate && exec gunicorn --bind 0.0.0.0:8000 --workers 1 --threads 8 --access-logfile - wsgi:app"]
