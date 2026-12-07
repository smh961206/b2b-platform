.PHONY: install backend-install agent-install web-install dev-backend dev-admin test backend-test agent-test web-test migrate seed migrate-down compose-up compose-down

install: backend-install web-install

backend-install:
	cd services/backend && uv sync --all-extras

web-install:
	pnpm install --frozen-lockfile

agent-install:
	cd apps/desktop-agent && uv sync --all-extras

dev-backend:
	cd services/backend && uv run uvicorn app.main:app --reload --port 8000

dev-admin:
	pnpm dev:admin

test: backend-test agent-test web-test

backend-test:
	cd services/backend && uv run pytest

agent-test:
	cd apps/desktop-agent && uv run pytest

web-test:
	pnpm test

migrate:
	cd services/backend && uv run alembic upgrade head

seed:
	cd services/backend && uv run python -m app.seed

migrate-down:
	cd services/backend && uv run alembic downgrade base

compose-up:
	docker compose up --build

compose-down:
	docker compose down

