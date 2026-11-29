.PHONY: verify format hooks rulebook-text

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
