.PHONY: up down logs test test-backend build seed openapi clean

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f backend worker frontend

test: test-backend

test-backend:
	cd backend && pytest --cov=app --cov-report=term-missing

build:
	docker compose build

seed:
	cd backend && python -m app.seed

openapi:
	cd backend && python ../scripts/export_openapi.py

clean:
	docker compose down -v --remove-orphans
