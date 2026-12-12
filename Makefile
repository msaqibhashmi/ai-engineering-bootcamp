IMAGE     ?= ask-api
CONTAINER ?= ask-api
PORT      ?= 8000

.DEFAULT_GOAL := help
.PHONY: help build up down restart logs status shell tunnel clean

help: ## Show available commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

build: ## Build the Docker image
	docker build -t $(IMAGE) .

up: build ## Build and start the API in the background (reads .env)
	@test -f .env || { echo "Missing .env with GEMINI_API_KEY=..."; exit 1; }
	-@docker rm -f $(CONTAINER) >/dev/null 2>&1
	docker run -d --name $(CONTAINER) --env-file .env -p $(PORT):8000 $(IMAGE)
	@echo "Running at http://localhost:$(PORT)  (docs: /docs)"

down: ## Stop and remove the container
	-docker rm -f $(CONTAINER)

restart: down up ## Rebuild and restart

logs: ## Follow container logs
	docker logs -f $(CONTAINER)

status: ## Show container status and health
	@docker ps -a --filter name=^$(CONTAINER)$$ --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

shell: ## Open a shell in the running container
	docker exec -it $(CONTAINER) sh

tunnel: ## Expose the API publicly with ngrok
	ngrok http $(PORT) --log=stdout > ngrok.log

clean: down ## Remove container and image
	-docker rmi $(IMAGE)
