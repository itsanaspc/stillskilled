FROM node:22.22.0-bookworm-slim AS frontend
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.ts tsconfig.json ./
COPY src/ ./src/
RUN npm run build:release

FROM python:3.12.16-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=config.settings.production
WORKDIR /app/backend
RUN apt-get update && apt-get install --no-install-recommends -y ca-certificates && rm -rf /var/lib/apt/lists/* \
    && groupadd --system stillskilled && useradd --system --gid stillskilled --no-create-home stillskilled
COPY backend/requirements-production.txt ./
RUN pip install --no-cache-dir -r requirements-production.txt && pip check
COPY backend/ ./
COPY --from=frontend /src/dist-release /app/dist-release
COPY --chmod=755 deploy/start.sh /app/start.sh
RUN DJANGO_SETTINGS_MODULE=config.settings.collectstatic python manage.py collectstatic --noinput
USER stillskilled
EXPOSE 10000
CMD ["/app/start.sh"]
