.PHONY: dev test lint clean down migrate seed evaluate

# Start full stack in development mode
dev:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up --build

# Start production stack
prod:
	docker-compose up --build -d

# Run all tests
test:
	docker-compose exec api pytest tests/ -v --cov=api --cov-report=html

# Run only unit tests
test-unit:
	docker-compose exec api pytest tests/unit/ -v

# Run integration tests
test-integration:
	docker-compose exec api pytest tests/integration/ -v

# Run RAG evaluation
evaluate:
	docker-compose exec api python scripts/evaluate_rag.py

# Run database migrations
migrate:
	docker-compose exec api alembic upgrade head

# Create new migration
migration:
	docker-compose exec api alembic revision --autogenerate -m "$(msg)"

# Seed database with sample data
seed:
	docker-compose exec api python scripts/seed_data.py

# Create admin user
create-admin:
	docker-compose exec api python scripts/create_admin.py

# Stop all containers
down:
	docker-compose down

# Clean everything (including volumes)  
clean:
	docker-compose down -v --rmi all

# View logs
logs:
	docker-compose logs -f

# View specific service logs
logs-api:
	docker-compose logs -f api

logs-worker:
	docker-compose logs -f worker

logs-frontend:
	docker-compose logs -f frontend

# Restart a service
restart:
	docker-compose restart $(service)
