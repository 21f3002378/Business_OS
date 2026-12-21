# One image for all three processes. Each uses its own start command
# (see infra/deploy.md):
#   web:    gunicorn --config gunicorn.conf.py wsgi:app   (the default below)
#   worker: celery --app wsgi.celery_app worker --loglevel INFO --queues interactive,background --concurrency 2
#   beat:   celery --app wsgi.celery_app beat --loglevel INFO --schedule /tmp/celerybeat-schedule
# The web process serves the API and the built Vue app on one domain (decision D5).

# Stage 1: build the Vue app.
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: the Python runtime.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production

# The app finds migrations/, its catalog folders and ../frontend/dist next to its own
# source, so it is installed in place (editable) and the layout matches the repo.
WORKDIR /app/backend
# pg_dump and pg_restore for the copy of the database (flask backup-db)
RUN apt-get update \
    && apt-get install --no-install-recommends -y postgresql-client \
    && rm -rf /var/lib/apt/lists/*
COPY backend/ ./
RUN pip install --editable . \
    && useradd --create-home --uid 10001 businessos
COPY --from=frontend /app/frontend/dist /app/frontend/dist

USER businessos
EXPOSE 8000
CMD ["gunicorn", "--config", "gunicorn.conf.py", "wsgi:app"]
