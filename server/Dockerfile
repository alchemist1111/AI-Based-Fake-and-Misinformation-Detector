FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Use requirements/dev.txt in development and requirements/prod.txt in production
ARG REQUIREMENTS=prod
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/${REQUIREMENTS}.txt

COPY . .

# The API. The worker and the scheduler use the same image with another command.
# Render supplies $PORT; locally it defaults to 8000.
CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2"]