# ordem-tpk-predictor

TPK probability predictor for Ordem Paranormal RPG (1st ed.) encounters. Python. A Monte Carlo
rules simulator generates the dataset; a **surrogate** model trained on it is the product.
IFSC AI course project.

## What the tools enforce, and this file no longer repeats

`make verify` is the standard: lint, types, tests, coverage. Git hooks run it (`pre-commit`
on the index, `pre-push` on everything, `commit-msg` on the message), and CI runs the same
command. Function size, file size, formatting, test coverage, commit format and tool credit
are all checked there — read the error, not this file.

**A rule a tool can check does not get written here.** It goes in the tool and stays out of
this file, so there is only one copy of every limit. What follows is only what no tool can
verify.

## Language

- Code is English: identifiers, comments, docstrings, exception messages, config keys,
  dataset columns, tests, commit messages.
- Documentation is Portuguese: README, report, ADRs, `plans/`, notebook markdown, demo text.
- Each game term has one English name, recorded in `CONTEXT.md` (PV → `hit_points`). A new
  term lands there in the same commit that first uses it.

## Rulebook

- The rulebook lives in `livro/` and stays local. The repo receives only rule numbers, in
  config files, each citing its page (`# rulebook p. 87`).
- Every number is checked against the PDF page; the OCR text is for search only.

## Code style

- One thing per function, one responsibility per module (SRP).
- Names: specific and unique. Avoid `data`, `handler`, `Manager`.
  Prefer names that return <5 grep hits in the codebase.
- No code duplication. Extract shared logic into a function/module.
- Early returns over nested ifs. Max 2 levels of indentation. The complexity ceiling in
  `pyproject.toml` only approximates this one — it still accepts three levels.
- Exception messages must include the offending value and expected shape.

## Comments

- Keep your own comments. Don't strip them on refactor — they carry
  intent and provenance.
- Write WHY, not WHAT. Skip `# increment counter` above `i += 1`.
- Docstrings on public functions: intent + one usage example.
- Reference issue numbers / commit SHAs / rulebook pages when a line exists because
  of a specific bug or upstream constraint.

## Tests

- pytest, headless. The I/O adapters left unverified are listed in the coverage config in
  `pyproject.toml`; everything else is at 100% and has to stay there. Adding a file to that
  list means turning it into an adapter, and a test audits the list — it is not a way to skip
  a test.
- Bug fixes get a regression test.
- Mock external I/O (API, DB, filesystem) with named fake classes,
  not inline stubs.
- Tests must be F.I.R.S.T: fast, independent, repeatable,
  self-validating, timely. Test order is shuffled, so order dependence fails on its own.

## Dependencies

- Reuse first: a maintained library, a framework feature or code already in the repo beats new
  code; write only the gap none of them covers.
- Inject dependencies through constructor/parameter, not global/import.
- Wrap third-party libs behind a thin interface owned by this project.
  `ordem_tpk.rules` importing numpy, pandas or sklearn is a test failure, not a review note.

## Structure

- Predictable paths: `src/ordem_tpk/rules` is the pure domain (rules and simulation),
  `src/ordem_tpk/dataset` the encounter sampling, `src/ordem_tpk/model` the features,
  training and evaluation, adapters at the edge. Rule numbers live in `configs/`.

## Logging

- Structured JSON when logging for debugging / observability.
- Plain text only for user-facing CLI output.

## Branch flow

Commits go straight to `main`. No branches, no PRs.

## Git Conventions

Planning and specification documents live in `plans/`, which is gitignored — never commit one
from anywhere else. ADRs are decisions, not plans: those belong in `docs/adr/`.

Commit format is `type: description`; the `commit-msg` hook is the specification, and its
error message spells out the types.

**Atomic, frequent commits.** One logical change per commit — if the message needs "and",
split it. Refactor, feature, and fix go in separate commits even when touching the same
file. When a change needs config plus cleanup, land the cleanup first so every commit is
green on its own.

**Never take credit, in any artifact.** An agent is a tool the human uses; the human is the
author. The hook and CI reject it in commit messages; the rule is broader than what they can
see — never list a model or tool as author, reviewer, decider or owner in an ADR, a docstring
or a changelog either. If a template field expects an author, leave it for the human.

## Agent skills

### Domain docs

Single context: `CONTEXT.md` at the root and `docs/adr/`.
