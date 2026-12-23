up:
	docker compose up --build

down:
	docker compose down

migrate:
	docker compose exec api python manage.py migrate

makemigrations:
	docker compose exec api python manage.py makemigrations

superuser:
	docker compose exec api python manage.py createsuperuser

test:
	docker compose exec api pytest

lint:
	docker compose exec api ruff check .