# Server

Django REST API, Celery worker and scheduler for the fake news detection system.
The classifier, embeddings and OCR run in the separate `model` service, called over HTTP.

## Run in development
1. `cp .env.example .env` and set `SECRET_KEY` and `MODEL_SERVICE_KEY`.
2. `docker compose up --build`
3. `docker compose exec api python manage.py makemigrations accounts`
4. `docker compose exec api python manage.py migrate`
5. Check http://localhost:8000/api/health/

## Deploy on Render
Create the API, worker and scheduler as three services from this folder's Dockerfile
(root directory `server`), with Render Postgres (pgvector enabled) and Render Redis.
Set `DJANGO_SETTINGS_MODULE=config.settings.prod` and the variables in `.env.example`.