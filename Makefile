.PHONY: up down install init test ingest run
up:
	docker compose up -d db
down:
	docker compose down
install:
	pip install -e ".[dev]"
init:
	python -m app.cli init-db
test:
	pytest -q
ingest:
	python -m app.cli all
run:
	uvicorn app.main:app --reload
