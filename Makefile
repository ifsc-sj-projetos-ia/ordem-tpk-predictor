.PHONY: verify format hooks rulebook-text data reference demo

# Dataset sizes; override on the command line, e.g. `make data N=10000`.
N ?= 50000
REFERENCE_K ?= 300
REFERENCE_M ?= 500

# The project standard: hooks and CI run exactly this.
verify:
	uv run ruff format --check
	uv run ruff check
	uv run mypy
	uv run pytest

format:
	uv run ruff format
	uv run ruff check --fix

hooks:
	git config core.hooksPath .githooks

# Local-only: extracts the rulebook PDF in livro/ to per-page text for searching.
rulebook-text:
	uv run python scripts/extract_rulebook_text.py livro/*.pdf livro/text

# Simulated training set. Uses livro/creatures.yaml when present, else the generic threats.
data:
	uv run python scripts/generate_dataset.py --n $(N) --seed 0 --out data/raw/encounters.parquet

# Monte Carlo reference set: new encounters (another seed), M simulations each.
reference:
	uv run python scripts/generate_dataset.py --reference --encounters-count $(REFERENCE_K) \
		--simulations $(REFERENCE_M) --seed 1 --out data/reference/reference.parquet

# Game-master demo in the browser (http://localhost:8501).
demo:
	uv run streamlit run app/streamlit_app.py
