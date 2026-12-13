.PHONY: run ui dev test lint build

run:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8080

ui:
	npx start-hexlet-devops-deploy-crud-frontend

dev:
	npx concurrently -k -n backend,ui -c auto "make run" "make ui"

test:
	uv run pytest

lint:
	uv run ruff check .

build:
	uv sync
	npm ci
	mkdir -p public
	cp -r ./node_modules/@hexlet/project-devops-deploy-crud-frontend/dist/. public/
