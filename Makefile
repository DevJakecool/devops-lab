COMPOSE = docker compose

.PHONY: up down logs ps build shell debug diag test clean

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

ps:
	$(COMPOSE) ps

build:
	$(COMPOSE) build

shell:
	$(COMPOSE) exec api sh

debug:
	$(COMPOSE) --profile debug up -d tools
	$(COMPOSE) exec tools sh

diag:
	./scripts/diag.sh

test:
	curl -s http://localhost:8080/health; echo
	curl -s http://localhost:8080/status

clean:
	$(COMPOSE) down -v --remove-orphans