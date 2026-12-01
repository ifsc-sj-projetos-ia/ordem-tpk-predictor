.PHONY: deploy verify format hooks rulebook-text data reference train demo-check demo-model experiments \
	reproduce-small high-vd evaluation generalization mlflow-ui policy-sensitivity notebooks \
	data-generic reference-generic train-generic serve \
	web-install web-dev web-build web-verify

# scikit-learn's OpenMP threads oversubscribe the CPU when several test suites run at once
# (a pytest stalled for 25+ minutes on 2026-11-29); two threads each keeps them moving.
export OMP_NUM_THREADS ?= 2

# Dataset sizes; override on the command line, e.g. `make data N=10000`. N encounters, each
# fought SIMS times (docs/adr/0021): drawing an encounter costs more than fighting it, so 20
# combats each take about the time one combat of 2.3x as many encounters took.
N ?= 20000
SIMS ?= 20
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
	uv run python scripts/generate_dataset.py --n $(N) --simulations $(SIMS) --seed 0 \
		--out data/raw/encounters.parquet

# Monte Carlo reference set: new encounters (another seed), M simulations each.
reference:
	uv run python scripts/generate_dataset.py --reference --encounters-count $(REFERENCE_K) \
		--simulations $(REFERENCE_M) --seed 1 --out data/reference/reference.parquet

# High-VD Monte Carlo sets (docs/adr/0011): encounters around one approximated threat (VD
# 180-400), as drawn (200) and kept near the boundary (1000), 1000 simulations each.
high-vd:
	uv run python scripts/generate_dataset.py --reference --high-vd --no-boundary \
		--encounters-count 200 --simulations 1000 --seed 2 --out data/reference/high_vd.parquet
	uv run python scripts/generate_dataset.py --reference --high-vd \
		--encounters-count 1000 --simulations 1000 --seed 3 \
		--out data/reference/high_vd_boundary.parquet

# Trains the surrogate on the simulated dataset; scores it against the Monte Carlo
# reference set too when one has been generated.
TRAIN_DATA := data/raw/encounters.parquet
REFERENCE_DATA := data/reference/reference.parquet

# The catalog `make data` drew from, recorded with the training run.
DEFAULT_THREATS := $(if $(wildcard livro/creatures.yaml),livro/creatures.yaml,configs/generic_threats.yaml)

train:
	uv run python scripts/train_model.py --data $(TRAIN_DATA) \
		$(if $(wildcard $(REFERENCE_DATA)),--reference $(REFERENCE_DATA)) \
		--catalog-source $(DEFAULT_THREATS) --out models --reports reports

# The generic catalog's own model (ADR 0004): the demo loads the model of the active catalog,
# and a model trained on the real catalog is badly wrong on the generic threats. Always uses
# configs/generic_threats.yaml, even when livro/ exists, so both models live side by side.
GENERIC_THREATS := configs/generic_threats.yaml
GENERIC_DATA := data/raw/encounters_generic.parquet
GENERIC_REFERENCE := data/reference/reference_generic.parquet

data-generic:
	uv run python scripts/generate_dataset.py --threats $(GENERIC_THREATS) --n $(N) \
		--simulations $(SIMS) --seed 0 --out $(GENERIC_DATA)

reference-generic:
	uv run python scripts/generate_dataset.py --threats $(GENERIC_THREATS) --reference \
		--encounters-count $(REFERENCE_K) --simulations $(REFERENCE_M) --seed 1 \
		--out $(GENERIC_REFERENCE)

train-generic:
	uv run python scripts/train_model.py --data $(GENERIC_DATA) \
		$(if $(wildcard $(GENERIC_REFERENCE)),--reference $(GENERIC_REFERENCE)) \
		--catalog-source $(GENERIC_THREATS) --out models \
		--model-name tpk_predictor_generic.joblib --reports reports/generic

# The API and the built React interface (web/dist) on http://127.0.0.1:8000.
serve:
	uv run python -m ordem_tpk.api

# Public HTTPS through a Cloudflare named tunnel. One-time setup on the host machine:
# `cloudflared tunnel login`, `cloudflared tunnel create $(TUNNEL)` and
# `cloudflared tunnel route dns $(TUNNEL) <your hostname>`. Stopping make stops both.
TUNNEL ?= tpk
deploy:
	uv run python -m ordem_tpk.api & trap "kill $$!" EXIT; \
	cloudflared tunnel --no-autoupdate run --url http://localhost:8000 $(TUNNEL)

# Pre-flight before a demo (RF04.a): imports, catalog, model + one prediction, a small
# Monte Carlo and the trained model's reports, in under 60 s; prints OK/FALHA per item.
demo-check:
	uv run python scripts/demo_check.py

# Experiment log (docs/requisitos.md RF17): learning curve, ablation and seed stability on
# the dataset above. Writes reports/experiments/summary.md and summary.json.
experiments:
	uv run python scripts/run_experiments.py --data $(TRAIN_DATA) --reference $(REFERENCE_DATA) \
		--out reports/experiments

# Error against every Monte Carlo set by regime (saturated, mid-range, mid-band with bootstrap
# CI), noise floor and excess Brier; writes reports/experiments/evaluation.md and .json.
HIGH_VD_SETS := --set high_vd=data/reference/high_vd.parquet \
	--set high_vd_boundary=data/reference/high_vd_boundary.parquet

evaluation:
	uv run python scripts/evaluate_surrogate.py --model final=models/tpk_predictor.joblib \
		--data final=$(TRAIN_DATA) --set reference=$(REFERENCE_DATA) $(HIGH_VD_SETS) \
		--out reports/experiments/evaluation

# VD features dropped, unseen threats (E1) and simulation budget (E2); needs livro/.
generalization:
	uv run python scripts/run_generalization_experiments.py --data $(TRAIN_DATA) \
		--set reference=$(REFERENCE_DATA) $(HIGH_VD_SETS) --model models/tpk_predictor.joblib \
		--out reports/experiments/generalization

# Decision policy pilot (docs/adr/0013, 0019): P(TPK) of 20 fixed encounters over a grid of party
# λ x GM λ x GM mercy, 300 simulations per cell, generic threats; writes
# reports/policy_sensitivity.{json,png}.
policy-sensitivity:
	uv run python scripts/policy_sensitivity.py --out reports/policy_sensitivity

# The study notebooks (notebooks/), executed in place so their outputs are committed. They read
# the data, models, reports and mlflow.db above and never retrain the shipped model.
notebooks:
	MLFLOW_DISABLE_AGENT_HINT=1 uv run jupyter nbconvert --to notebook --execute --inplace \
		--ExecutePreprocessor.timeout=1200 notebooks/*.ipynb

# Whole pipeline at small scale with the versioned generic threats only (no rulebook needed):
# dataset, Monte Carlo reference, training and the metrics table, in a few minutes on a CPU.
# Outputs stay apart from the full run: data/*/small.parquet, models/small, reports/small.
SMALL_N ?= 5000
SMALL_THREATS := configs/generic_threats.yaml
SMALL_DATA := data/raw/small.parquet
SMALL_REFERENCE := data/reference/small.parquet

reproduce-small:
	uv run python scripts/generate_dataset.py --threats $(SMALL_THREATS) --n $(SMALL_N) \
		--simulations $(SIMS) --seed 0 --out $(SMALL_DATA)
	uv run python scripts/generate_dataset.py --threats $(SMALL_THREATS) --reference \
		--encounters-count 100 --simulations 200 --seed 1 --out $(SMALL_REFERENCE)
	uv run python -c "import hashlib, sys; [print(hashlib.sha256(open(p, 'rb').read()).hexdigest(), p) for p in sys.argv[1:]]" \
		$(SMALL_DATA) $(SMALL_REFERENCE)
	uv run python scripts/train_model.py --data $(SMALL_DATA) --reference $(SMALL_REFERENCE) \
		--catalog-source $(SMALL_THREATS) --out models/small --reports reports/small

# A generic-catalog model for the demo on a fresh clone, from the small run above (a few
# minutes). A file target, so it never overwrites the full model of `make train-generic`.
demo-model: models/tpk_predictor_generic.joblib

models/tpk_predictor_generic.joblib:
	$(MAKE) reproduce-small
	cp models/small/tpk_predictor.joblib $@

# Every dataset, training and experiment run the scripts above recorded (mlflow.db, mlruns/),
# on http://127.0.0.1:5000. MLFLOW_TRACKING_URI, when set, points the scripts elsewhere.
mlflow-ui:
	uv run mlflow ui --backend-store-uri sqlite:///mlflow.db --host 127.0.0.1 --port 5000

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
