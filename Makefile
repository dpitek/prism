.PHONY: setup up down restart logs shell reset frontend

# First-time setup — generates secrets and optionally starts the stack
setup:
	@bash setup.sh

# Start all services (detached)
up:
	docker compose up -d

# Start with rebuild
build:
	docker compose up --build -d

# Stop all services
down:
	docker compose down

# Restart API only (picks up code changes without full rebuild)
restart:
	docker compose restart api

# Tail API logs
logs:
	docker compose logs -f api

# Open a shell in the API container
shell:
	docker compose exec api bash

# Start the frontend dev server
frontend:
	cd frontend && npm install && npm run dev

# Run backend tests
test:
	cd backend && python3 -m pytest

# Full reset — remove containers, volumes, and .env files
reset:
	docker compose down -v
	rm -f backend/.env frontend/.env
	@echo "Run 'make setup' to reinitialize."
