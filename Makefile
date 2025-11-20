.PHONY: up down logs fmt lint test migrate seed

up:
	docker compose -f ops/docker-compose.yml up -d --build

down:
	docker compose -f ops/docker-compose.yml down

logs:
	docker compose -f ops/docker-compose.yml logs -f api worker

migrate:
	docker compose -f ops/docker-compose.yml exec api alembic upgrade head

seed:
	docker compose -f ops/docker-compose.yml exec api python -m app.db.seed_loader

fmt:
	ruff check --fix backend && black backend && isort backend

lint:
	ruff check backend

test:
	pytest backend/tests -v
