ENV_FILE ?= $(or $(wildcard .env),.env.example)
.DEFAULT_GOAL := setup
local_env_file = $(abspath $(ENV_FILE))

ifneq ($(wildcard /etc/NIXOS),)
export LD_LIBRARY_PATH := $(dir $(shell gcc -print-file-name=libstdc++.so.6))$(if $(LD_LIBRARY_PATH),:$(LD_LIBRARY_PATH))
export PLAYWRIGHT_NODEJS_PATH ?= $(shell command -v node)
endif

.PHONY: autofetch coverage
autofetch:
	docker compose --env-file "$(local_env_file)" up -d --wait postgres
	cd backend && uv run --locked --env-file "$(local_env_file)" alembic upgrade head
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.autofetch

coverage:
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.status --sources

.PHONY: acceptance password portal-key demo worker scheduler setup dev lint test build e2e

setup:
	cd backend && uv sync --locked
	cd frontend && pnpm install --frozen-lockfile
	docker compose --env-file "$(local_env_file)" up -d --wait postgres
	cd backend && uv run --locked --env-file "$(local_env_file)" alembic upgrade head

dev:
	bash scripts/local.sh dev "$(local_env_file)"

lint:
	cd backend && uv run --locked ruff check . ../tests && uv run --locked ruff format --check . ../tests
	cd frontend && pnpm lint && pnpm format:check

test:
	bash scripts/local.sh test
	cd frontend && pnpm test

build:
	cd frontend && pnpm build

e2e: build
	bash scripts/local.sh e2e

demo:
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.demo

worker:
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.worker

scheduler:
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.scheduler

password:
	cd backend && uv run --locked --env-file "$(local_env_file)" python -m app.set_password

portal-key:
	@cd backend && uv run --locked python -c "from cryptography.fernet import Fernet; print('PORTAL_SESSION_KEY=' + Fernet.generate_key().decode())"

acceptance:
	bash scripts/acceptance.sh
