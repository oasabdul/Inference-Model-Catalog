# Roadmap

This roadmap describes near-term work as of December 2026. It is a statement of intent,
not a release schedule or a promise. Priorities can change when evidence, review capacity,
or correctness requirements demand it.

The ordering principle is simple: correctness and honesty before coverage, and coverage
before convenience. The catalogue does not need more recipes as much as it needs recipes
that are accurate and clearly labelled.

## Guiding constraints

- YAML records remain the reviewed source of truth; the SQLite index remains disposable.
- No fabricated compatibility, evidence, or performance values. `null` and `untested` are
  acceptable outcomes.
- Unit tests stay offline: no GPU, network, model download, or external service.
- The API stays read-only in the near term. Writes belong in the Git review workflow.
- Schema or interface breaks require a SemVer major bump and a migration note.
- New catalogue records should be real, specific, and reviewable, not volume for its own
  sake.

## Near term

### 1. Validation and error-path coverage

- Close remaining uncovered error paths in schema formatting, index version checks, and
  API request handling.
- Keep negative tests alongside every validation rule, especially evidence and measured
  performance conditions.
- Document error codes and their stable meanings in one place so API consumers can rely on
  them.

### 2. Evidence workflow

- Publish a small evidence template for `confirmed_tested` runs so contributors know what
  a reviewer needs (model revision, runtime/container, hardware, command, startup, request,
  archived output).
- Add a review checklist that distinguishes measured, derived, and estimated values.
- Keep the seed free of `confirmed_tested` and measured claims until there are real,
  reproducible runs to support them.

### 3. Search and API usability

- Add pagination for model, recipe, and search listings before the catalogue grows enough
  for unbounded responses to matter.
- Keep result ordering deterministic across in-memory and indexed search, and keep the
  equivalence test authoritative.
- Document deployment patterns for placing the read-only service behind an authenticating
  gateway; authentication is a deployment concern, not a built-in feature.

### 4. Developer experience

- Keep pre-commit, Dependabot, and CI aligned with the documented commands.
- Add a release checklist covering version consistency, tag creation, changelog, and
  package contents.
- Make local failures actionable: validation messages should name the file, path, and
  corrective action.

### 5. Catalogue maintenance

- Correct stale model revisions, runtime versions, or container tags as they are found.
- Add recipes only when the model, hardware, and runtime combination is specific enough
  to be useful.
- Review limitations and warnings periodically; a warning that no longer applies should be
  resolved, not ignored.

## Later, if justified

These are exploratory and may never ship:

- Optional response pagination metadata and ETag support for API clients.
- Additional export shapes for runtime managers, only if a real consumer needs them.
- CI checks for documentation links and generated-file drift, if they stay fast and
  reliable.
- Additional catalogue statistics that help reviewers spot unverified claims.

## Non-goals

- A writable or multi-user API.
- Downloading weights, running models, or executing recipe commands.
- A public leaderboard or automatic performance rankings.
- Automatic promotion of compatibility statuses.
- Chasing catalogue size or vendor feature parity.

## Getting involved

Open an issue with the use case, constraints, and what would make the change verifiable.
For catalogue data, follow [CONTRIBUTING.md](../CONTRIBUTING.md) and
[contributing-recipes.md](contributing-recipes.md). For defects, use the issue form and the
[troubleshooting guide](troubleshooting.md).
