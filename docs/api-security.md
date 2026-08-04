# Bounded job API security

The browser does not receive a shell, JCL submission service, Bitcoin RPC proxy, file path, wallet amount, or generic job definition. It can request only a named scenario compiled into the server.

## Request flow

1. `GET /api/v1/session` returns a short-lived HMAC-signed capability and the server's scenario allowlist.
2. The browser submits `POST /api/v1/jobs` with JSON containing only `scenario_id` and the capability in `X-IBTCM-Control`.
3. The server checks the exact browser origin, signature, expiry, content type, body size, shape, and scenario allowlist.
4. The controller's global lock permits only one job at a time.
5. A per-client admission gate enforces a configurable cooldown and returns `429` with `Retry-After`.
6. The controller enforces a hard deadline, clears prior generated outputs and caps public artifact size.
7. Public failures receive a reference rather than raw paths or subprocess diagnostics; full details remain in server logs.
8. Bitcoin RPC credentials and subprocess arguments are server-owned constants and are never returned to the browser.

The capability is not an end-user account or a claim of production authentication. It is a short-lived anti-CSRF/job-control boundary for a public, valueless, bounded regtest demonstration. A production service would additionally require identity, authorization, quotas, durable audit, isolated per-run workers, network policy and abuse protection.

## Allowed request

```http
POST /api/v1/jobs HTTP/1.1
Origin: https://johndtwaldron.github.io
Content-Type: application/json
X-IBTCM-Control: <short-lived signed capability>

{"scenario_id":"standard-payment"}
```

Anything beyond that single field is rejected.

## Hosted configuration

Set `IBTCM_ALLOWED_ORIGINS` to a comma-separated exact allowlist. For the public Pages site:

```text
IBTCM_ALLOWED_ORIGINS=https://johndtwaldron.github.io
```

Never use `*` for the job-control API.

For Fly, `IBTCM_SESSION_SECRET` must be at least 32 bytes and is injected as a secret. `IBTCM_PUBLIC_DEMO_ENABLED=false` is committed in `fly.toml`, so an initial deployment remains safe-off until direct health, origin and rejection tests pass.
