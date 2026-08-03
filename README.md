# IBTCM Node Monitor (working name)

Portfolio proof of concept for **independent, institution-operated Bitcoin monitoring** using mainframe-style messaging, evidence, and operations patterns.

> **Status:** local design-and-demo repository. The name is provisional. This project is independent and is not affiliated with, endorsed by, or a product of IBM. It does not copy IBM branding.

## Honest scope

This project does:

- read block data from Bitcoin Core regtest through JSON-RPC;
- deterministically recompute transaction Merkle roots and verify chain linkage;
- create structured evidence and operator-style console messages;
- optionally publish evidence to a real IBM MQ developer queue manager;
- produce a deterministic daily report, with a separate interface for future AI-assisted narrative;
- define a bounded fixed-record interface that a COBOL demo can consume later.

This project does **not**:

- mine Bitcoin on a mainframe;
- claim to be a Bitcoin consensus implementation or replace Bitcoin Core;
- require or pretend to run on z/OS;
- prove censorship from a transaction merely being absent from a block;
- let an LLM decide whether a block is valid or autonomously operate infrastructure.

## Why this slice

The demonstrable value is not extra hash power. It is an institution keeping its own evidence about what its own Bitcoin Core node observed, distributing that evidence through enterprise messaging, and producing auditable operational reports. A later deployment could map the same ports to MQ, Db2, SMF, RACF, and ICSF on IBM Z/LinuxONE, but those integrations remain hypotheses until tested on those platforms.

## Architecture

```text
Bitcoin Core regtest
       |
    JSON-RPC
       v
Python collector -> deterministic verifier -> JSONL evidence
                                           |-> operator console lines
                                           `-> IBM MQ queue (optional)

JSONL evidence -> deterministic report -> AI narrative adapter (optional, non-authoritative)
               |-> read-only REST API + browser dashboard
               `-> fixed-width COBOL record export (roadmap)
```

See [docs/architecture.md](docs/architecture.md), [docs/technical-scope.md](docs/technical-scope.md), and [ROADMAP.md](ROADMAP.md).

## Run without containers

Requires Python 3.11+ and has no runtime dependencies for the core demo.

```bash
make test
make demo
make serve
```

Open `http://127.0.0.1:8080` after `make serve`. The local dashboard reads the generated evidence through `/api/v1/summary`. The demo uses a deterministic fixture and does not claim a live node was queried.

## Public demonstration page

The GitHub Pages dashboard is a static, public portfolio surface backed by an explicitly synthetic regtest snapshot. GitHub Pages does not run the Python verifier, connect to Bitcoin Core, or consume MQ. Live evidence is available only when the same UI is served by the local read-only API.

REST endpoints:

- `GET /api/v1/health`
- `GET /api/v1/summary`
- `GET /api/v1/evidence`

## Live regtest and IBM MQ

Container definitions are provided in `compose.yaml`. They are not verified on this Mac because no Docker-compatible runtime is currently installed. The IBM MQ service uses IBM MQ Advanced for Developers and requires acceptance of its developer license; it must not be redistributed as part of this repository. IBM's prebuilt image does not list ARM64 support, so this Apple Silicon Mac will also need `linux/amd64` emulation; that constraint is explicit in the Compose file.

Once a container runtime is installed:

```bash
docker compose up -d bitcoin mq
python3 -m ibtcm.collect --start-height 0 --end-height 10 --output build/evidence.jsonl
```

MQ publication is deliberately an adapter. Install the optional client dependency and set `IBTCM_MQ_ENABLED=true` only when the local MQ client prerequisites are available.

## Portfolio story

1. Start Bitcoin Core in regtest and generate blocks.
2. Collect blocks through RPC and independently recompute their Merkle roots.
3. Persist immutable-style JSONL evidence and publish the same event to IBM MQ.
4. Generate a readable daily integrity report from deterministic facts.
5. Later, demonstrate Java parity and a small COBOL consumer of fixed records.

## Repository status

Git is initialized locally, but no GitHub repository or remote is created. Review the project name and initial scope before publishing under `johndtwaldron`.
