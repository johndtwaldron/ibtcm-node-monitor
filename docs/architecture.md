# Architecture

## Ports and adapters

- **Input port:** Bitcoin Core JSON-RPC (`BitcoinRpc`).
- **Domain core:** Merkle-root recomputation and previous-hash linkage (`validation.py`).
- **Evidence port:** append-only JSONL today; Db2/SMF-style adapters later.
- **Messaging port:** stdout for the portable demo; optional real IBM MQ queue publisher.
- **Presentation port:** deterministic Markdown report.
- **Operator port:** read-only evidence resources plus one capability-protected, scenario-allowlisted job action; the browser cannot submit commands or job parameters.
- **Policy-observation port:** Bitcoin Core-validated watch-only descriptors and policy hashes; no custody keys or signing authority.
- **AI port:** optional narrative provider, explicitly non-authoritative.

The domain core imports none of the RPC, MQ, database, or AI implementations. This makes Java parity and future platform adapters testable against the same evidence schema.

The browser 3270 model implements panels, fields and AID/PF-key navigation over REST facts. It does not implement TN3270 data-stream negotiation. That separation permits a future real-host adapter without misrepresenting the current demonstration.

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

## Browser and hosted-runner boundary

GitHub Pages is always static, but it can call the same API on an isolated HTTPS container runner. The runner—not Pages—can host Python, private Bitcoin Core regtest and GnuCOBOL. If no runner is configured, Pages uses a clearly labelled scripted showcase. Locally, the same files are served beside the live API. The API accepts no commands, paths, RPC methods, transaction amounts or JCL from the browser. See [api-security.md](api-security.md) and [hosted-runner.md](hosted-runner.md).

The Fly package uses one Machine and one volume in `lhr`. The process starts Bitcoin Core as a private subprocess and exposes only the Python HTTP port through Fly's proxy. A checksum-pinned official Bitcoin Core binary and GnuCOBOL are installed in the image. The entrypoint prepares the mounted volume as root, then drops to the unprivileged `ibtcm` user before starting application code.

## Node decentralization

IBTCM observes a bank's own standard Bitcoin Core node. It neither supplies consensus data nor creates a privileged network node. Home users, companies, and institutions continue operating independent nodes. More diverse operators can reduce reliance on third-party data providers, although reachable node count alone is not a complete decentralization metric.
