.PHONY: help setup backend frontend dev migrate makemigrations seed test lint format typecheck pre-commit-install pre-commit

help:
	@echo "Available commands:"
	@echo "  make setup           - Install backend & frontend deps, create .env, migrate, seed demo data"
	@echo "  make dev             - Run Django backend (:8000) and Vite frontend (:5173) together"
	@echo "  make backend         - Run Django development server (:8000)"
	@echo "  make frontend        - Run Vite development server (:5173)"
	@echo "  make makemigrations  - Create Django migrations"
	@echo "  make migrate         - Apply Django migrations"
	@echo "  make seed            - Seed demo admin user (admin/admin123) and sample notes"
	@echo "  make test            - Run Django tests"
	@echo "  make lint            - Run Ruff linter on backend"
	@echo "  make format          - Format backend code with Ruff"
	@echo "  make typecheck       - Run ty type checker on backend"
	@echo "  make pre-commit-install - Install git pre-commit hooks"
	@echo "  make pre-commit      - Run all pre-commit hooks on all files"

setup:
	@test -f backend/.env || cp backend/.env.example backend/.env
	cd backend && uv sync
	cd backend && uv run python manage.py migrate
	cd backend && uv run python manage.py seed_demo
	cd frontend && npm install
	cd backend && uv run pre-commit install

backend:
	cd backend && uv run python manage.py runserver 127.0.0.1:8000

frontend:
	cd frontend && npm run dev

dev:
	@trap 'kill 0' INT TERM EXIT; \
	(cd backend && uv run python manage.py runserver 127.0.0.1:8000) & \
	(cd frontend && npm run dev) & \
	wait

makemigrations:
	cd backend && uv run python manage.py makemigrations

migrate:
	cd backend && uv run python manage.py migrate

seed:
	cd backend && uv run python manage.py seed_demo

test:
	cd backend && uv run python manage.py test

lint:
	cd backend && uv run ruff check .

format:
	cd backend && uv run ruff format .
	cd backend && uv run ruff check --fix .

typecheck:
	cd backend && uv run ty check

pre-commit-install:
	cd backend && uv run pre-commit install

pre-commit:
	cd backend && uv run pre-commit run --all-files
