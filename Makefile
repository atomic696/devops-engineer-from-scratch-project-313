run:
	uv run --frozen uvicorn main:app --host 0.0.0.0 --port $${PORT:-8080}

ui:
	npx start-hexlet-devops-deploy-crud-frontend

dev:
	npx concurrently -n backend,ui -c auto "make run" "make ui"

test:
	uv run pytest

lint:
	uv run ruff check .