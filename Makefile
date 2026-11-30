.PHONY: verify format hooks rulebook-text data reference demo train demo-check experiments reproduce-small \
	data-generic reference-generic train-generic serve \
	web-install web-dev web-build web-verify

# scikit-learn's OpenMP threads oversubscribe the CPU when several test suites run at once
# (a pytest stalled for 25+ minutes on 2026-11-29); two threads each keeps them moving.
export OMP_NUM_THREADS ?= 2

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

# The generic catalog's own model (ADR 0004): the demo loads the model of the active catalog,
# and a model trained on the real catalog is badly wrong on the generic threats. Always uses
# configs/generic_threats.yaml, even when livro/ exists, so both models live side by side.
GENERIC_THREATS := configs/generic_threats.yaml
GENERIC_DATA := data/raw/encounters_generic.parquet
GENERIC_REFERENCE := data/reference/reference_generic.parquet

data-generic:
	uv run python scripts/generate_dataset.py --threats $(GENERIC_THREATS) --n $(N) --seed 0 \
		--out $(GENERIC_DATA)

reference-generic:
	uv run python scripts/generate_dataset.py --threats $(GENERIC_THREATS) --reference \
		--encounters-count $(REFERENCE_K) --simulations $(REFERENCE_M) --seed 1 \
		--out $(GENERIC_REFERENCE)

train-generic:
	uv run python scripts/train_model.py --data $(GENERIC_DATA) \
		$(if $(wildcard $(GENERIC_REFERENCE)),--reference $(GENERIC_REFERENCE)) \
		--out models --model-name tpk_predictor_generic.joblib --reports reports/generic

# The API and the built React interface (web/dist) on http://127.0.0.1:8000.
serve:
	uv run python -m ordem_tpk.api

# Pre-flight before a demo (RF04.a): imports, catalog, model + one prediction, a small
# Monte Carlo and the presentation script, in under 60 s; prints OK/FALHA per item.
demo-check:
	uv run python scripts/demo_check.py

# Experiment log (docs/requisitos.md RF17): learning curve, ablation and seed stability on
# the dataset above. Writes reports/experiments/summary.md and summary.json.
experiments:
	uv run python scripts/run_experiments.py --data $(TRAIN_DATA) --reference $(REFERENCE_DATA) \
		--out reports/experiments

# Whole pipeline at small scale with the versioned generic threats only (no rulebook needed):
# dataset, Monte Carlo reference, training and the metrics table, in a few minutes on a CPU.
# Outputs stay apart from the full run: data/*/small.parquet, models/small, reports/small.
SMALL_N ?= 5000
SMALL_THREATS := configs/generic_threats.yaml
SMALL_DATA := data/raw/small.parquet
SMALL_REFERENCE := data/reference/small.parquet

reproduce-small:
	uv run python scripts/generate_dataset.py --threats $(SMALL_THREATS) --n $(SMALL_N) \
		--seed 0 --out $(SMALL_DATA)
	uv run python scripts/generate_dataset.py --threats $(SMALL_THREATS) --reference \
		--encounters-count 100 --simulations 200 --seed 1 --out $(SMALL_REFERENCE)
	uv run python -c "import hashlib, sys; [print(hashlib.sha256(open(p, 'rb').read()).hexdigest(), p) for p in sys.argv[1:]]" \
		$(SMALL_DATA) $(SMALL_REFERENCE)
	uv run python scripts/train_model.py --data $(SMALL_DATA) --reference $(SMALL_REFERENCE) \
		--out models/small --reports reports/small

# React interface (web/). Needs Node; kept out of `make verify` because the Python CI job and
# a machine that only serves the demo may have none. The built web/dist is committed, so
# serving it needs only uv.
web-install:
	cd web && npm ci

# Dev server on http://localhost:5173 with /api proxied to the backend on 127.0.0.1:8000.
web-dev:
	cd web && npm run dev

web-build:
	cd web && npm run build

web-verify:
	cd web && npm run verify
