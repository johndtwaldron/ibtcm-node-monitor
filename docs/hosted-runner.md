# Hosted live demonstration runner

The complete demonstration does not need John's Mac to remain online.

## Recommended shape

```text
GitHub Pages
  │ HTTPS + exact-origin CORS + short-lived capability
  ▼
Isolated Linux container service (Render first choice; Fly.io second)
  ├─ IBTCM Python controller/API
  ├─ Bitcoin Core regtest (private RPC only)
  ├─ GnuCOBOL compiler/runtime
  ├─ bounded scenario workspace
  └─ MQ contract adapter
```

Render can run Docker-based web services with a public HTTPS URL and attach a persistent disk. Fly.io can run Docker images as lightweight VMs with persistent volumes. Either is materially better suited than a short-lived serverless function for a daemon, wallets, blockchain state and compiled COBOL jobs.

- [Render web services](https://render.com/docs/web-services)
- [Render Docker deployments](https://render.com/docs/docker)
- [Render persistent disks](https://render.com/docs/disks)
- [Fly.io Docker deployment](https://fly.io/docs/blueprints/working-with-docker/)
- [Fly.io volumes](https://fly.io/docs/volumes/overview/)

## What is not yet being claimed

This repository is being made deployment-ready, but no paid hosted service is provisioned by this change. Creating one requires John's provider account, a cost/usage decision, secrets configuration and an abuse limit.

The public runner must be ephemeral or periodically reset, run only regtest, expose no Bitcoin RPC port, execute one scenario at a time, impose request and runtime limits, sanitize artifacts and retain no user-supplied executable content.

## IBM MQ boundary

The real IBM MQ Developer container remains appropriate for John's local developer environment. IBM's terms restrict that image to development use on a developer machine and prohibit casual redistribution, so it should not simply be placed behind a public demo. See [IBM MQ Advanced for Developers container image](https://www.ibm.com/docs/en/ibm-mq/9.4.x?topic=reference-mq-advanced-developers-container-image).

The hosted runner should initially use the same versioned message contract through a replaceable adapter or an open broker. A properly entitled IBM MQ deployment can replace it later without changing the deterministic validation core.

## Frontend switch

`site/config.js` leaves `window.IBTCM_API_BASE` blank for same-origin local mode. A Pages deployment can set it to the runner's HTTPS origin. If the backend is absent, the page continues to fall back to the clearly labelled scripted showcase.
