# Validation status definitions

Compatibility and performance claims are the most dangerous part of a deployment
catalogue. This repository uses a deliberately small, explicit vocabulary and refuses to
upgrade claims without evidence.

## Recipe compatibility statuses

`spec.validation.status` is required for every recipe. There is no default and no inferred
status.

### `confirmed_tested`

The exact recipe was executed on the exact hardware class and runtime version, and
reproducible evidence exists.

Evidence must include at least one of:

- a committed or linked run log showing model, revision, runtime version, container image,
  GPU model, GPU count, quantization, command, start time, and successful health check;
- a reproducible benchmark record in this catalogue with `measurement_type: measured`,
  a source, and numeric metrics;
- a reproducible procedure with expected outputs and an archived result.

The schema requires non-null `evidence` (at least 10 characters). A maintainer reviews the
evidence before merge. `confirmed_tested` without evidence fails validation; invented
evidence is a review rejection.

### `expected_compatible`

The catalogue has not executed the recipe. The expectation is reasoned from published
runtime support, model architecture, GPU memory sizing, and known operator practice. It is
not a measurement or a guarantee. Evidence may be `null`, and the limitation text should
say why the expectation exists.

### `untested`

The recipe is a documented starting point that has not been evaluated here. This is the
default for `new-recipe` templates. Do not describe an untested recipe as compatible,
validated, working, or benchmarked.

### `known_incompatible`

A specific documented incompatibility exists. The limitations and/or evidence should
explain it. This status does not mean "not tried"; use `untested` for that.

## Status transitions

- `untested` → `expected_compatible`: allowed with a written rationale and sizing review.
- `untested`/`expected_compatible` → `confirmed_tested`: requires evidence and maintainer
  review.
- `confirmed_tested` → `known_incompatible`: may happen if a runtime or driver change
  invalidates the result; update evidence and notes.
- Never move to `confirmed_tested` because a model "should" work.

## Performance references

`spec.measurement_type` is required.

### `measured`

The record must have:

- `source` non-null (URL, repository path, or archived evidence reference);
- at least one numeric metric in `spec.metrics`;
- conditions that match the referenced recipe (revision, runtime version, GPU model/count,
  quantization; context may be lower than the recipe maximum, never higher).

A measured record with all `null` metrics is rejected. There is no place to put a guessed
number and call it measured.

### `estimated`

The record must have non-empty, unique `assumptions`. Metrics may be numeric or `null`. If
the record contains no numeric values, it is a shape/placeholder record and is not counted
as estimated performance by search results. Any numeric estimate must document its
methodology, workload, tokenizer, precision, warm-up, and tooling in the assumptions or
notes.

### No fabricated values

`null` is preferable to a fabricated number. The seed catalogue's only performance
reference is `estimated` with every metric `null`, explicit assumptions, and a note saying
it is not a performance claim. It exists to exercise the schema and API; it is not a
benchmark of any GPU.

## What search/API booleans mean

- `measured_performance: true` — at least one measured reference with numeric values
  exists for this recipe.
- `estimated_performance: true` — at least one estimated reference with numeric values
  exists.
- `performance_reference_count` — number of references, including placeholders with no
  values.

These flags do not change `validation.status`. A recipe can have measured performance for a
different hardware class and still be `untested`; cross-file conditions reduce that risk,
but reviewers must read the record.

## Evidence hygiene

- Do not commit API keys, tokens, prompts, or private data in logs.
- Redact hostnames or tenant identifiers if they are sensitive.
- Link evidence that reviewers can access; do not claim a private log without a reproducible
  procedure.
- State the exact model revision. `main` moves; use a commit hash when the claim depends on
  an immutable artifact.
- State the exact runtime/container version and GPU model/count.
- Distinguish measured, derived, and estimated values.