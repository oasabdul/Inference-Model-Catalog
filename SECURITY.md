# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes, security fixes |
| < 0.1 | No |

This is an early 0.1.0 catalogue. It does not execute models, download weights, or accept
writes. Its main security concerns are catalogue integrity, dependency vulnerabilities,
and accidental secret exposure.

## Reporting a vulnerability

Do not open a public issue for a vulnerability that could expose secrets, allow
unauthorized access, or enable code execution.

- Prefer a private GitHub security advisory on the future repository
  `oasabdul/Inference-Model-Catalog` once it is published.
- If advisories are unavailable, contact the maintainer via GitHub `@oasabdul` and request
  a private channel.

Include:

- affected version/commit;
- reproduction steps or proof of concept;
- impact assessment;
- whether secrets or personal data are involved;
- any suggested fix.

Do not include real credentials in a report. Use redacted examples.

## Response

The maintainer will acknowledge receipt when possible, triage severity, and coordinate a
fix and disclosure. This is a small project without a paid on-call rotation; no response
SLA is promised.

## Scope

In scope:

- validation bypasses that allow false `confirmed_tested`/measured claims or broken
  cross-references;
- API request handling issues (body limits, error information disclosure, method exposure);
- dependency or packaging issues;
- committed secrets or unsafe log output.

Out of scope / documented limitations:

- No authentication in 0.1.0; exposing the API publicly without a proxy is a deployment
  error, not a hidden vulnerability.
- Catalogue compatibility/performance claims are not security guarantees; report
  fabricated claims as data-integrity issues.
- The catalogue does not sandbox or execute container images or recipe commands.
- Software isolation is not physical isolation.

## Security practices

- Secrets must come from environment variables, restricted files, or a secrets manager;
  never from committed YAML, tests, examples, or logs.
- Recipe env placeholders such as `${HF_TOKEN}` are allowed; literal credential-like
  values fail validation.
- CI runs lint, type checks, unit tests, catalogue validation, and package build.
- The API is read-only, binds to loopback by default, rejects oversized bodies, and uses
  request ids without stack traces.
- Keep dependencies updated and scan images/dependencies in deployment.

See [docs/security.md](docs/security.md) for the full threat model and hardening checklist.