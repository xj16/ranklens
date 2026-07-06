# Convenience targets for local development. All free, all offline.

.PHONY: help install backend api frontend test migrate seed docker clean

help:
	@echo "RankLens make targets:"
	@echo "  make install    Install backend (dev) + frontend deps"
	@echo "  make api        Run the FastAPI service on :8000"
	@echo "  make backend    Run the Django dev server on :8001"
	@echo "  make frontend   Run the Vite dev server on :5173"
	@echo "  make test       Run the backend test suite"
	@echo "  make migrate    Apply Django migrations"
	@echo "  make seed       Load demo data"
	@echo "  make docker     Bring up the full stack via docker-compose"

install:
	cd backend && python -m pip install -r requirements-dev.txt
	cd frontend && npm install

api:
	cd backend && uvicorn api.main:app --reload --port 8000

backend:
	cd backend && python manage.py runserver 0.0.0.0:8001

frontend:
	cd frontend && npm run dev

test:
	cd backend && python -m pytest -q

migrate:
	cd backend && python manage.py migrate

seed:
	cd backend && python manage.py migrate && python manage.py seed_demo

docker:
	docker compose up --build

clean:
	rm -rf backend/.venv backend/db.sqlite3 frontend/node_modules frontend/dist
