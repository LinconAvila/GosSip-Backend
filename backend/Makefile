.PHONY: up down build logs logs-all migrate makemigrations shell restart ps clean

COMPOSE := $(shell if docker compose version >/dev/null 2>&1; then printf 'docker compose'; elif command -v docker-compose >/dev/null 2>&1 && docker-compose version --short 2>/dev/null | grep -Eq '^(v)?2\.'; then printf 'docker-compose'; fi)

ifeq ($(strip $(COMPOSE)),)
$(error Docker Compose v2 is required. Install 'docker compose' (or a 'docker-compose' v2 plugin) and remove the legacy Compose v1 binary)
endif

# Subir
up:
	$(COMPOSE) up

build:
	$(COMPOSE) up --build

build-detach:
	$(COMPOSE) up --build -d

# Parar
down:
	$(COMPOSE) down

down-volumes:
	$(COMPOSE) down -v

restart:
	$(COMPOSE) restart

restart-primary:
	$(COMPOSE) restart primary

restart-replica:
	$(COMPOSE) restart replica

# Logs
logs:
	$(COMPOSE) logs -f primary

logs-replica:
	$(COMPOSE) logs -f replica

logs-nginx:
	$(COMPOSE) logs -f nginx

logs-db:
	$(COMPOSE) logs -f db

logs-all:
	$(COMPOSE) logs -f

# Migrations
migrate:
	$(COMPOSE) run --rm --entrypoint "" primary alembic upgrade head

makemigrations:
	$(COMPOSE) run --rm --entrypoint "" \
		-v $(PWD)/alembic:/app/alembic \
		primary alembic revision --autogenerate -m "$(msg)"

migrate-down:
	$(COMPOSE) run --rm --entrypoint "" primary alembic downgrade -1

migrate-history:
	$(COMPOSE) run --rm --entrypoint "" primary alembic history

migrate-current:
	$(COMPOSE) run --rm --entrypoint "" primary alembic current

# Shell
shell:
	$(COMPOSE) run --rm --entrypoint "" primary bash

shell-db:
	$(COMPOSE) exec db psql -U postgres -d chatdb

shell-redis:
	$(COMPOSE) exec redis redis-cli

# Status
ps:
	$(COMPOSE) ps

# Limpeza
clean:
	$(COMPOSE) down -v --remove-orphans
	docker system prune -f
