.PHONY: verify format hooks rulebook-text data reference demo train demo-check experiments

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

# Trains the surrogate on the simulated dataset; scores it against the Monte Carlo
# reference set too when one has been generated.
TRAIN_DATA := data/raw/encounters.parquet
REFERENCE_DATA := data/reference/reference.parquet

train:
	uv run python scripts/train_model.py --data $(TRAIN_DATA) \
		$(if $(wildcard $(REFERENCE_DATA)),--reference $(REFERENCE_DATA)) \
		--out models --reports reports

# Pre-flight before a demo (RF04.a): imports, catalog, model + one prediction, a small
# Monte Carlo and the presentation script, in under 60 s; prints OK/FALHA per item.
demo-check:
	uv run python scripts/demo_check.py

# Experiment log (docs/requisitos.md RF17): learning curve, ablation and seed stability on
# the dataset above. Writes reports/experiments/summary.md and summary.json.
experiments:
	uv run python scripts/run_experiments.py --data $(TRAIN_DATA) --reference $(REFERENCE_DATA) \
		--out reports/experiments
