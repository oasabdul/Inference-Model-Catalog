# Security

## Scope

This repository publishes catalogue metadata and serves it read-only. It does not download
models, run model servers, execute recipe commands, authenticate users, or store usage
data. Its security boundary is the integrity of the YAML catalogue and the availability of
the read-only API.

## Defaults

- API binds to `127.0.0.1` by default.
- No write endpoints exist.
- No authentication is implemented in 0.1.0. The API is intended to sit behind the private
  inference gateway, a reverse proxy with authentication/TLS, or strict network policy.
- Request bodies larger than `CATALOG_MAX_BODY_BYTES` (default 1 MiB) are rejected.
- Uvicorn keep-alive and graceful-shutdown timeouts are configurable.
- JSON error envelopes include a generated/validated request id but no stack traces.
- API docs/OpenAPI are read-only GETs.

## Catalogue integrity

- JSON Schemas reject unknown keys and invalid enumerations.
- Cross-file validation rejects broken references and condition mismatches.
- Duplicate ids are rejected.
- `confirmed_tested` requires evidence; measured performance requires a source and numeric
  metric.
- The API validates the entire catalogue before serving and refuses invalid state.
- SQLite is opened in read-only mode for searches.

## Secrets

- Never commit tokens, API keys, passwords, private keys, or credentials in YAML, commands,
  tests, examples, logs, or container env.
- Recipe env values that look like credentials must use `${VAR}` placeholders.
- The catalogue does not interpolate or store those secrets; the deployment layer supplies
  them.
- `.env` is ignored; `.env.example` contains placeholders only.
- Logs must not contain prompts, completions, authorization headers, or raw secrets.
- `CATALOG_DATABASE` and catalogue paths are not secrets but may reveal deployment layout;
  treat logs/API responses accordingly.

## Request handling

- Accept only request ids matching `^req_[0-9a-f]{32}$` from clients; otherwise generate
  one.
- Reject malformed or oversized `Content-Length` before routing.
- No outbound HTTP requests are made by the API or CLI.
- Do not expose the service publicly without an authentication layer.
- Use TLS at the proxy; uvicorn itself is not configured for TLS here.
- Graceful shutdown drains on SIGTERM/SIGINT.

## Supply chain

- Dependencies are resolved into `.venv` via uv during development; CI installs from the
  declared constraints. A lock file is not committed in 0.1.0; add one if reproducibility
  policy requires it.
- CI runs lint, type check, tests, full catalogue validation, and package build.
- Keep FastAPI, uvicorn, jsonschema, PyYAML, and the test stack patched.
- The package has no runtime network client and does not execute catalogue commands.

## Threats and non-goals

- **Not** a multi-user writable catalogue; contributions are Git/PR only.
- **Not** a model artifact store or licence enforcement mechanism.
- **Not** a sandbox for container images or commands; recipes are metadata, not executed.
- **Not** physical isolation. Software/network isolation is not equivalent to physical
  isolation.
- Compatibility and performance metadata may be wrong despite review; never treat a
  catalogue entry as a production guarantee.

## Hardening checklist

- [ ] Keep `CATALOG_HOST` on loopback unless proxied.
- [ ] Require authentication and TLS at the gateway/proxy for non-local access.
- [ ] Restrict the service port with firewall/network policy.
- [ ] Mount the catalogue/index read-only where possible.
- [ ] Run as a non-root user in a container.
- [ ] Scan dependencies and images in CI/deployment.
- [ ] Review `confirmed_tested` evidence before merge.
- [ ] Never commit generated SQLite indexes or `.env`.

## Reporting

See [SECURITY.md](../SECURITY.md). Do not open a public issue for a vulnerability that
could expose secrets or allow unauthorized access. Report privately to the maintainer and
allow time for a fix before disclosure.