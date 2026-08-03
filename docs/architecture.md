# Architecture

## Ports and adapters

- **Input port:** Bitcoin Core JSON-RPC (`BitcoinRpc`).
- **Domain core:** Merkle-root recomputation and previous-hash linkage (`validation.py`).
- **Evidence port:** append-only JSONL today; Db2/SMF-style adapters later.
- **Messaging port:** stdout for the portable demo; optional real IBM MQ queue publisher.
- **Presentation port:** deterministic Markdown report.
- **Observability port:** read-only REST resources and a static browser dashboard.
- **AI port:** optional narrative provider, explicitly non-authoritative.

The domain core imports none of the RPC, MQ, database, or AI implementations. This makes Java parity and future platform adapters testable against the same evidence schema.

## Evidence schema v1

Each record includes the observed and computed Merkle roots, chain-link result, transaction count, source, height, hash, and schema version. `valid` is derived only from deterministic checks.

## Future mainframe mapping (unverified design)

| PoC component | Potential enterprise mapping |
|---|---|
| JSONL evidence | Db2 table and/or SMF user records |
| optional MQ publisher | IBM MQ on distributed/LinuxONE/z/OS |
| environment identity | RACF-authorized service identity |
| software signature | ICSF/HSM-backed attestation signature |
| stdout operator record | started-task/SDSF messages and batch report |

These are architectural seams, not claims that this repository currently runs on z/OS.

## Browser boundary

The GitHub Pages deployment is a static portfolio demonstration and uses a synthetic regtest snapshot. It cannot run Python, reach Bitcoin Core, or consume MQ. Locally, the same static files are served beside a read-only REST API and reflect JSONL evidence. A production UI would authenticate users and consume an institution-controlled API; it would never connect directly to a Bitcoin node from a browser.

## Node decentralization

IBTCM observes a bank's own standard Bitcoin Core node. It neither supplies consensus data nor creates a privileged network node. Home users, companies, and institutions continue operating independent nodes. More diverse operators can reduce reliance on third-party data providers, although reachable node count alone is not a complete decentralization metric.
