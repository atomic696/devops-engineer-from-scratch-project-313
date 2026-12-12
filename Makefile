run:
	uv run --frozen uvicorn main:app --host 0.0.0.0 --port $${PORT:-8080}

test:
	uv run pytest

lint:
	uv run ruff check .