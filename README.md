# IBTCM Node Monitor

Portfolio proof of concept for **independent, institution-operated Bitcoin monitoring** using mainframe-style messaging, evidence, and operations patterns.

> **Status:** public proof of concept under active development. The name remains provisional. This project is independent and is not affiliated with, endorsed by, or a product of IBM. It does not copy IBM branding. Concept and direction are by John Waldron; implementation has been developed with ChatGPT/Codex assistance and reviewed through tests and live runs.

## Why this project exists

IBTCM serves three connected purposes:

1. **Portfolio and skills:** practise Bitcoin, Python, testing, REST, IBM MQ patterns, enterprise integration and later Java/COBOL interoperability in one coherent system.
2. **Product hypothesis:** test whether institutions with Bitcoin exposure would pay for independent node evidence, familiar operational integration and audit-ready reporting.
3. **Public experiment:** build something unusual and useful enough to provoke informed discussion, even if customer discovery ultimately disproves the commercial idea.

AI-assisted development is part of the engineering workflow and will be documented honestly. AI output inside the product remains non-authoritative: deterministic code verifies evidence; AI may only explain or propose actions.

## Honest scope

This project does:

- read block data from Bitcoin Core regtest through JSON-RPC;
- deterministically recompute transaction Merkle roots and verify chain linkage;
- create structured evidence and operator-style console messages;
- optionally publish evidence to a real IBM MQ developer queue manager;
- produce a deterministic daily report, with a separate interface for future AI-assisted narrative;
- run bounded GnuCOBOL controls over evidence, lifecycle, treasury-policy and watch-only descriptor-policy records.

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
               `-> fixed-width GnuCOBOL controls (evidence, lifecycle + treasury policy)
```

See [docs/architecture.md](docs/architecture.md), [docs/technical-scope.md](docs/technical-scope.md), the preserved [hosted demo and product-direction analysis](docs/hosted-demo-and-product-direction.md), and [ROADMAP.md](ROADMAP.md).

## Run without containers

Requires Python 3.11+ and has no runtime dependencies for the core demo.

```bash
make test
make demo
make serve
make lab
```

Open `http://127.0.0.1:8080` after `make serve`. The local dashboard reads the generated evidence through `/api/v1/summary`. The demo uses a deterministic fixture and does not claim a live node was queried.

For the live demonstration, use `make lab`. It starts a private Bitcoin Core regtest daemon on port `18444`, prepares the two lab wallets and serves the dashboard in a **ready** state. It does not run the transaction job automatically. Open the dashboard, choose one of four allowlisted scenarios and press **Run IBTCM01 locally**. Press `Ctrl-C` to stop the web server and private regtest node.

Each run also constructs and signs a real raw regtest transaction from `ibtcm-treasury` to `ibtcm-beneficiary`, observes `CREATED → BROADCAST → MEMPOOL → MINED → CONFIRMED`, writes every transition to the simulated MQ contract, runs a strict GnuCOBOL sequence control and generates a treasury report. See [the transaction lifecycle specification](docs/transaction-lifecycle-spec.md).

The current scenarios demonstrate four enterprise outcomes over real regtest facts:

- **Standard treasury payment:** lifecycle and evidence controls pass with `RC=0`.
- **Fee policy warning:** Bitcoin accepts and confirms the payment, while `IBTCMPOL` returns the expected treasury warning `RC=4`.
- **Lifecycle negative control:** the real transaction remains valid, while an altered fixed-width copy is deliberately rejected by `IBTCMTXL` with `RC=8`.
- **Watch-only Miniscript policy:** Bitcoin Core validates a solvable `wsh()` descriptor, the transaction funds its derived regtest address, IBTCM records the policy hash and detected UTXO, and `IBTCMDPL` reconciles that the monitor is watch-only and holds no policy private keys.

The live lab requires the existing `bitcoind` and `cobc` executables but installs no packages when it runs. Its data stays under ignored `build/lab/` and can be removed with `make clean`.

The COBOL control uses GnuCOBOL 3.2 (`cobc`) on macOS. GnuCOBOL is an open-source COBOL compiler; it is not IBM Enterprise COBOL and local compilation is not presented as z/OS validation. See [the COBOL component specification](docs/cobol-component-spec.md).

## Browser demonstration

The orange-on-jet-black dashboard has two explicitly different execution modes:

- **Connected live mode:** the Run button calls a bounded local or hosted endpoint. A short-lived signed capability, exact-origin check and scenario allowlist protect submission. The browser cannot submit arbitrary commands, RPC methods, file paths, JCL or amounts.
- **Fallback Pages mode:** if no backend is configured, the Run button animates a scripted, clearly labelled showcase. It exists to explain the architecture, not fabricate a live backend.

The **z/OS-style view** is an interactive 24×80 panel model with a command field, keyboard/clickable PF3–PF8 and PF12 AID mappings, Clear, primary-menu options, SDSF `ST`, `S IBTCM01` job drill-down, spool-member selections, JCL, COBOL, MQ, policy and transaction panels. It renders the same live facts as the modern interface. It is explicitly a browser simulation—not TN3270, an emulator connection or evidence of z/OS execution.

GitHub Pages can call a real remote runner without this Mac remaining online. The safe-off runner is deployed at `https://ibtcm-demo-jdw.fly.dev` using one London Fly Machine and an encrypted 1 GB persistent volume. See [the hosted runner design](docs/hosted-runner.md) and [the API security boundary](docs/api-security.md).

The repository includes Fly packaging for a bounded public demonstration:

```bash
make deployment-check
make container-build  # requires a Docker-compatible runtime
```

`fly.toml` enables only the fixed public scenario runner while `site/config.js` points the Pages frontend at the deployed backend. Admission remains restricted by exact origin, short-lived signed capability, scenario allowlist, per-client cooldown, single-job execution, deadline and artifact limits. The Docker image verifies the official Bitcoin Core 30.2 archive checksum, supports AMD64/ARM64 builds, runs application code as a non-root user and requires an environment-backed session secret. The Fly workflow remains manual-only.

The first hosted verification ran the standard treasury scenario end to end: a real regtest transaction progressed through `CREATED -> BROADCAST -> MEMPOOL -> MINED -> CONFIRMED`, both deterministic and GnuCOBOL lifecycle controls passed with `RC=0`, and the runner produced 12 bounded evidence/report artifacts. No real bitcoin or mainframe was involved.

The hosted `descriptor-policy-monitor` scenario has also been verified end to end from the GitHub Pages origin. Bitcoin Core checked a real watch-only descriptor; its funded transaction completed all five lifecycle states; fixed-width evidence passed the descriptor COBOL control with `RC=0`; and the runner produced policy-registration and UTXO-detection records using the MQ-compatible contract. No signing keys are placed in the monitoring policy or exposed to the browser.

Public showcase: <https://johndtwaldron.github.io/ibtcm-node-monitor/>

REST endpoints:

- `GET /api/v1/health`
- `GET /api/v1/summary`
- `GET /api/v1/evidence`
- `GET /api/v1/lab`
- `GET /api/v1/events`
- `GET /api/v1/artifacts`
- `GET /api/v1/transaction`
- `GET /api/v1/job`
- `GET /api/v1/session` (short-lived job capability and scenario allowlist)
- `POST /api/v1/jobs` (accepts only one allowlisted `scenario_id`)

The machine-readable contract is in [api/openapi.yaml](api/openapi.yaml).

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
5. Reconcile block evidence and transaction lifecycle records with bounded GnuCOBOL batch controls.

## Development discipline

Every project commit should update both this README when user-facing behaviour or scope changes and [DEVLOG.md](DEVLOG.md) with the decision, change and verification performed. Roadmap items belong in [ROADMAP.md](ROADMAP.md); speculative ideas should not silently become MVP commitments.

## Simulated mainframe boundary

The lab generates an MQ-compatible event contract, a JES/SDSF-style spool file and a design-only JCL deck. They demonstrate interfaces and operational language; they are not represented as output from IBM MQ or z/OS. The GnuCOBOL program is real and returns a genuine batch control code over the Bitcoin evidence, but has not been ported to IBM Enterprise COBOL. Real MQ and real z/OS validation remain later milestones.

## Commercial honesty

The engineering proof is not proof of a market. IBTCM becomes a product only if customer discovery shows that banks, custodians or treasury teams value this evidence enough to fund deployment, support and integration. Until then, it is a portfolio-grade technical experiment with explicit seams for mainframe technologies.
