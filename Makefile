# ============================================================
# Crop Health Platform — Makefile
# ============================================================

.PHONY: help setup install-backend install-frontend db-up db-migrate \
        db-rollback redis-up workers-up beat-up run-backend run-frontend \
        test test-backend test-frontend lint lint-backend lint-frontend \
        train pipeline clean docker-build docker-up docker-down docs

# ---------- Default ----------
help:
	@echo ""
	@echo "  Crop Health Platform — Available Commands"
	@echo "  ==========================================="
	@echo ""
	@echo "  Setup"
	@echo "    make setup              Full dev setup (backend + frontend + db)"
	@echo "    make install-backend    Install Python dependencies"
	@echo "    make install-frontend   Install Node dependencies"
	@echo ""
	@echo "  Services"
	@echo "    make db-up              Start PostgreSQL + PostGIS"
	@echo "    make redis-up           Start Redis"
	@echo "    make workers-up         Start Celery workers"
	@echo "    make beat-up            Start Celery Beat (scheduled analysis)"
	@echo "    make run-backend        Start FastAPI dev server"
	@echo "    make run-frontend       Start Next.js dev server"
	@echo ""
	@echo "  Database"
	@echo "    make db-migrate         Run Alembic migrations"
	@echo "    make db-rollback        Rollback last migration"
	@echo "    make db-seed-demo       Seed demo data"
	@echo ""
	@echo "  Quality"
	@echo "    make test               Run all tests"
	@echo "    make test-backend       Run Python tests"
	@echo "    make test-frontend      Run Next.js tests"
	@echo "    make lint               Lint all code"
	@echo ""
	@echo "  ML"
	@echo "    make train              Train stress detection model"
	@echo "    make pipeline           Run full data pipeline (demo)"
	@echo "    make evaluate           Evaluate current model"
	@echo ""
	@echo "  Docker"
	@echo "    make docker-build       Build all Docker images"
	@echo "    make docker-up          Start all services with Docker Compose"
	@echo "    make docker-down        Stop all Docker services"
	@echo ""
	@echo "  Other"
	@echo "    make clean              Remove build artifacts"
	@echo "    make docs               Generate API docs"
	@echo ""

# ---------- Setup ----------
setup: install-backend install-frontend
	@echo "Copying .env.example to .env (if not exists)..."
	@if not exist .env (copy .env.example .env) else (echo ".env already exists — skipping")
	@echo "Setup complete. Edit .env with your configuration."

install-backend:
	@echo "Installing backend dependencies..."
	backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt

install-frontend:
	@echo "Installing frontend dependencies..."
	cd frontend && npm install

# ---------- Services ----------
db-up:
	docker-compose up -d postgres

redis-up:
	docker-compose up -d redis

workers-up:
	@REM Must run with project root on PYTHONPATH (not `cd backend`) — the
	@REM worker imports ml/geospatial/recommendation, which live at the repo
	@REM root, not under backend/. Uses the project venv explicitly so this
	@REM doesn't silently fall back to a different global Python.
	set PYTHONPATH=backend&& backend\venv\Scripts\python.exe -m celery -A app.workers.celery_app worker --loglevel=info --pool=solo --queues=default,satellite,ml,reports

beat-up:
	@REM Fires app.workers.celery_app's beat_schedule (daily field
	@REM re-analysis at 2 AM UTC, weekly baseline update) by enqueuing tasks
	@REM for workers-up to pick up. Celery's embedded `worker -B` scheduler
	@REM isn't supported on Windows, so this must run as its own process
	@REM alongside workers-up, not merged into it.
	set PYTHONPATH=backend&& backend\venv\Scripts\python.exe -m celery -A app.workers.celery_app beat --loglevel=info

run-backend:
	@REM --app-dir backend (not `cd backend`) keeps the project root on
	@REM sys.path too, for the same ml/geospatial/recommendation imports.
	backend\venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --app-dir backend

run-frontend:
	npm --prefix frontend run dev

# ---------- Database ----------
db-migrate:
	cd backend && venv\Scripts\python.exe -m alembic -c alembic/alembic.ini upgrade head

db-rollback:
	cd backend && venv\Scripts\python.exe -m alembic -c alembic/alembic.ini downgrade -1

db-seed-demo:
	cd backend && venv\Scripts\python.exe scripts/seed_demo_data.py

# ---------- Testing ----------
test: test-backend test-frontend

test-backend:
	@REM Run from the project root (not `cd backend`) so ml/geospatial/
	@REM recommendation imports in the test files resolve.
	backend\venv\Scripts\python.exe -m pytest backend/tests/unit/ --tb=short -q

test-frontend:
	cd frontend && npm run test -- --run

# ---------- Linting ----------
lint: lint-backend lint-frontend

lint-backend:
	backend\venv\Scripts\python.exe -m ruff check backend/app && backend\venv\Scripts\python.exe -m mypy backend/app

lint-frontend:
	cd frontend && npm run lint

# ---------- ML ----------
train:
	cd ml && python training/train_stress_model.py

pipeline:
	cd backend && python -m app.workers.tasks.pipeline --demo

evaluate:
	cd ml && python evaluation/evaluate_model.py

# ---------- Docker ----------
docker-build:
	docker-compose build

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

# ---------- Utilities ----------
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; \
	find . -name "*.pyc" -delete 2>/dev/null; \
	find . -name "*.pyo" -delete 2>/dev/null; \
	find . -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null; \
	find . -name "*.egg-info" -exec rm -rf {} + 2>/dev/null; \
	rm -rf backend/.ruff_cache backend/.mypy_cache; \
	rm -rf frontend/.next frontend/node_modules/.cache

docs:
	@echo "API docs available at http://localhost:8000/docs when backend is running."
