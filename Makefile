COMPOSE := $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "docker-compose")

export API_PORT ?= 8000
export WEB_PORT ?= 3000
# Reverse proxies in front of the web app (use 1 when exposing it through ngrok).
export TRUSTED_PROXY_HOPS ?= 0
# Shared secret between the web server and the API; generated once into .api_token (git-ignored).
export API_ACCESS_TOKEN ?= $(shell test -s .api_token || openssl rand -hex 24 > .api_token; cat .api_token)

.DEFAULT_GOAL := help
.PHONY: help build up down restart logs status shell test web-dev tunnel clean

help: ## Show available commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

build: ## Build the api and web images
	$(COMPOSE) build

up: ## Build and start api + web in the background (reads .env)
	@test -f .env || { echo "Missing .env with at least one of GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY"; exit 1; }
	$(COMPOSE) up -d --build
	@echo "Web: http://localhost:$(WEB_PORT)   API docs: http://localhost:$(API_PORT)/docs"

down: ## Stop and remove the containers
	$(COMPOSE) down

restart: down up ## Rebuild and restart

logs: ## Follow logs from both services
	$(COMPOSE) logs -f

status: ## Show service status
	$(COMPOSE) ps

shell: ## Open a shell in the api container
	$(COMPOSE) exec api sh

test: ## Run the API test suite in a container
	docker build -q -t sagewing-test .
	docker run --rm --user root -e GEMINI_API_KEY=test -v "$(CURDIR)":/src -w /src sagewing-test \
		sh -c "pip install -q -r requirements-dev.txt && pytest -q"

web-dev: ## Run the Next.js dev server with hot reload against the running api
	cd web && API_URL=http://localhost:$(API_PORT) npm run dev -- --port $(WEB_PORT)

tunnel: ## Expose the web app with ngrok (run `TRUSTED_PROXY_HOPS=1 make up` first)
	ngrok http $(WEB_PORT) --log=stdout > ngrok.log

clean: ## Remove containers and locally built images
	$(COMPOSE) down --rmi local
