.PHONY: setup ingest pipeline render test lint clean

setup:
	uv sync --all-extras
	cd video && npm install

ingest:
	python -m src.orchestrator --phase ingest

pipeline:
	python -m src.orchestrator --phase 1

render:
	python -m src.orchestrator --phase 2 --story-id $(STORY_ID)

full:
	python -m src.orchestrator --all

test:
	pytest --cov=src --cov-report=term-missing -v

lint:
	ruff check src/ tests/
	ruff format --check src/ tests/

format:
	ruff format src/ tests/

clean:
	rm -rf data/raw/* data/ranked/* data/selected/* data/published/*
	find . -type d -name __pycache__ -exec rm -rf {} +
