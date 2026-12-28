IMAGE ?= syren
TAG ?= latest
YTDLP_VERSION ?=

.PHONY: sync run lint typecheck check build up down logs

sync:
	uv sync

run:
	uv run syren

lint:
	uv run ruff check src/

typecheck:
	uv run mypy src/

check: lint typecheck

build:
	docker build $(if $(YTDLP_VERSION),--build-arg YTDLP_VERSION=$(YTDLP_VERSION),) -t $(IMAGE):$(TAG) .

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f
