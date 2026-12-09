# Contributing to inference-model-catalog

Thank you for improving the catalogue. The most important rule is honesty: never claim
compatibility or performance that has not been measured or explicitly marked as
expected/untested.

## Ways to contribute

- Add a real model record.
- Add or correct a deployment recipe.
- Contribute measured performance evidence.
- Improve schemas, validation, search, the API, docs, or tests.
- Report a bug or an unsafe claim.

## Development setup

```bash
uv venv
uv pip install -e '.[dev]'
uv run ruff check .
uv run mypy src
uv run pytest -q
uv run model-catalog validate
uv run model-catalog demo
```

No GPU, network, model download, or external service is required for the default suite.

### Optional git hooks

The repository ships a [pre-commit](https://pre-commit.com/) configuration that runs
Ruff linting and formatting on staged Python files. Install the hook after setting up the
virtual environment:

```bash
uvx pre-commit install
uvx pre-commit run --all-files
```

The hook versions are pinned in `.pre-commit-config.yaml`; `uvx pre-commit autoupdate`
updates them. Pre-commit is a convenience, not a dependency of the package. CI remains
authoritative and runs the full lint, type check, test, validation, and build sequence.

## Recipe contribution workflow

The detailed workflow is in
[docs/contributing-recipes.md](docs/contributing-recipes.md). In short:

1. Fork and branch.
2. Add a `Model` record under `catalog/models/<publisher>/`.
3. Generate a recipe with `model-catalog new-recipe --model ... --output ...`.
4. Complete the TODOs and describe what is unverified in `limitations`.
5. Add a `PerformanceReference` only if you have a real measurement or a clearly labelled
   estimate with assumptions.
6. Run `model-catalog validate`, tests, and lint.
7. Open a PR with evidence and test results.

## Compatibility status and evidence

Every recipe requires `spec.validation.status`:

- `untested` — not evaluated; the default for generated templates.
- `expected_compatible` — reasoned from published support and sizing; not verified here.
- `confirmed_tested` — executed on the exact hardware/runtime with reproducible evidence.
- `known_incompatible` — documented failure.

`confirmed_tested` requires a non-empty `evidence` value (schema minimum 10 characters) and
maintainer review. Acceptable evidence includes:

- a run log with model/revision, runtime/container version, GPU model/count, quantization,
  command, startup success, and a request result;
- a reproducible procedure plus archived output;
- a measured benchmark record in this catalogue with a source and numeric metrics.

Not acceptable: "works", screenshots without context, private logs that reviewers cannot
reproduce or access, or claims copied from a vendor without marking them as expected.

Do not invent `confirmed_tested`. Do not add `measured` performance numbers you did not
measure. `null` is better than a fake number. Estimated records need explicit assumptions.

## Review policy

- CI must pass: lint, type check, unit tests, full catalogue validation, package build.
- A maintainer reviews schema validity, cross-references, and honesty.
- `confirmed_tested` and measured-performance changes require an additional evidence
  review before merge.
- Maintainers may downgrade a status rather than accept unsupported evidence.
- Breaking schema/interface changes require a SemVer major bump and CHANGELOG entry.
- Secrets, credentials, prompts, and private data must never be committed.

## Code contributions

- Python 3.11+, Ruff, mypy, pytest.
- Keep unit tests free of network/GPU/external services.
- Add positive and negative tests for validation changes.
- Keep JSON output clean and deterministic.
- Keep the API read-only and use the shared error envelope.
- Update README/docs when behavior changes.
- Update CHANGELOG for user-visible changes.

## Commit and pull request

- One focused change per commit.
- Do not commit `.venv`, `.env`, SQLite indexes, caches, or build output.
- Include the exact commands you ran and their results.
- Do not push to a remote or modify global Git config as part of automated contributions.

## Reporting problems

- Bugs and documentation fixes: open a GitHub issue with reproduction details.
- Security concerns: see [SECURITY.md](SECURITY.md); report privately.
- Unsafe/fabricated catalogue claims: open an issue and reference the file; do not amplify
  the claim.

## Licence

Contributions are accepted under the Apache License 2.0. See [LICENSE](LICENSE).