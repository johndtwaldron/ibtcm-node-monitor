# Development log

## 2026-08-05 — 3270 interaction model and watch-only Miniscript policy

### Changed

- Expanded the browser panel model with a command field, keyboard and clickable AID/PF keys, primary-menu routing, SDSF `ST`, job-data-set drill-down and JCL/COBOL/MQ/policy/report panels.
- Added the fixed `descriptor-policy-monitor` scenario. Bitcoin Core validates a solvable `wsh()` Miniscript descriptor, derives its regtest address and receives the monitored output.
- Added policy hash/descriptor evidence, `IBTCM.POLICY.REGISTERED` and `IBTCM.UTXO.DETECTED` MQ-contract events, bounded artifacts and the `IBTCMDPL` GnuCOBOL watch-only reconciliation program.

### Decision

The panel model maps familiar 3270 interactions but remains explicitly non-TN3270 and non-z/OS. The policy scenario is observation-only: IBTCM records a descriptor and UTXO but owns no descriptor private keys and does not spend from the policy. This connects the BitVault idea without turning the monitor into a custody product.

### Verification

- Bitcoin Core accepted the exact descriptor as solvable and free of private keys before implementation.
- Passed 42 automated Python/API/GnuCOBOL/frontend-contract tests plus JavaScript/Python syntax and deployment checks.
- Ran the new scenario locally: tx `ce11255126256ff718bda3aec2cd51e4ee41602851077246431b3351da4d68a1` funded the derived descriptor address and completed all five lifecycle states at tip 103.
- Verified policy `TREASURY-RECOVERY-01` as watch-only, solvable and free of private keys; `IBTCMDPL` returned `RC=0` with `WATCH=Y PRIVATE=N`.
- Verified 15 bounded artifacts plus `IBTCM.POLICY.REGISTERED` and `IBTCM.UTXO.DETECTED` MQ-contract records.
- Hosted verification passed on Fly.io from the exact GitHub Pages origin. Job status was `COMPLETE` with 19 events at regtest tip 105. Transaction `a7772341d70e672710194eaf8691551200fc5b18d9449e654e544d63eb157e4d` moved through `CREATED -> BROADCAST -> MEMPOOL -> MINED -> CONFIRMED`. Policy `TREASURY-RECOVERY-01` was reported as watch-only and solvable with no private keys; the descriptor COBOL control returned RC=0. All 15 artifacts were available, including the descriptor policy, fixed-width COBOL input, COBOL report, and both policy MQ-contract records.

## 2026-08-04 — Bounded public Fly runner activated

### Changed

- Enabled the hosted scenario runner with `IBTCM_PUBLIC_DEMO_ENABLED=true` after the safe-off health, origin and rejection-path checks passed.
- Kept the existing server-owned scenario allowlist, short-lived signed capabilities, exact Pages origin, 120-second per-client cooldown, single-job controller, 60-second deadline and bounded artifacts.

### Decision

Public activation permits only the demonstrator's three fixed regtest scenarios. It does not expose arbitrary Bitcoin RPC, commands, transaction fields, filesystem paths, COBOL input or shell execution. Deterministic validation remains separate from narrative reporting.

### Verification

- Passed all 38 automated Python/API/GnuCOBOL tests plus deployment configuration, JavaScript syntax, shell syntax and Git whitespace checks before activation.
- Fly updated the existing London Machine successfully and its health check remained passing.
- Submitted `standard-payment` from the exact GitHub Pages origin using a short-lived signed control token; run 1 completed in under four seconds with 17 job events.
- Observed real regtest txid `0b5f8233756d6776ecd5146b380aef459e8e29494ab38c4056c7f707f058fc5b` through `CREATED -> BROADCAST -> MEMPOOL -> MINED -> CONFIRMED`.
- Verified 1,000,000 sats, 141-sat fee, mined height 102, two confirmations, lifecycle COBOL `RC=0` and healthy deterministic evidence at tip 103.
- Retrieved 12 bounded artifacts and verified the treasury report, GnuCOBOL transaction-control report and MQ-contract/SDSF-style outputs.

## 2026-08-04 — Safe-off Fly deployment connected to Pages

### Changed

- Published the three reviewed local commits to the public GitHub repository.
- Created `ibtcm-demo-jdw` in Fly's London region with one encrypted 1 GB persistent volume and one shared-CPU 1 GB Machine.
- Generated and staged the session-signing secret in Fly without exposing it in source or command output.
- Completed the first remote container build and connected `site/config.js` to `https://ibtcm-demo-jdw.fly.dev`.

### Decision

The public frontend may discover the live backend, but public job execution remains independently disabled with `IBTCM_PUBLIC_DEMO_ENABLED=false`. Connecting the endpoint does not authorise transaction scenarios.

### Verification

- Fly remotely built the 129 MB image, verified the Bitcoin Core 30.2 archive checksum and installed GnuCOBOL successfully.
- The Fly Machine is started in `lhr` and its HTTP health check passes.
- `GET /api/v1/health` returns `UP` with `authoritative: false`.
- A correctly signed, allowed-origin job request returns HTTP `503` with `public demonstration is disabled`, proving the safety gate remains active.

## 2026-08-04 — Safe-off Fly runner package

### Changed

- Added environment-backed session signing, per-client cooldowns, bounded artifacts, hard job deadlines, output cleanup and sanitised public failures.
- Added a multi-architecture Docker image using checksum-verified official Bitcoin Core 30.2, Python 3.12, GnuCOBOL, `tini` and a non-root application user.
- Added a Fly entrypoint, single-Machine/single-volume London configuration and health check.
- Added a manual-only GitHub Actions workflow which tests before deploying through Fly's remote builder.
- Added dependency-free deployment configuration QA and documented the remaining account/deployment boundary.

### Decision

The package was intentionally committed safe-off. At that commit, `IBTCM_PUBLIC_DEMO_ENABLED=false` and the Pages API URL remained blank. A deployment therefore could not accept jobs until direct Fly health, secret, origin, rate-limit and failure-path tests passed and John explicitly approved enablement.

Real IBM MQ is not included in the hosted image. The hosted demonstration retains the labelled MQ-compatible contract until an appropriately licensed service is available.

### Verification

- Static Fly/Docker configuration validation passes and confirms safe-off state.
- Passed all 38 automated Python/API/GnuCOBOL tests, JavaScript and Python syntax checks, shell syntax validation, deployment configuration checks and Git whitespace checks.
- A container image build remains intentionally unverified because Docker/Podman is not installed on this Mac; Fly's remote builder is the planned first image build after account authentication.
- No Fly app, Machine, volume, IP address or billable resource was created by this change.

## 2026-08-04 — Fly deployment walkthrough preserved

### Changed

- Preserved the complete proposed GitHub Pages → Fly.io runner setup in [`docs/fly-deployment-walkthrough.md`](docs/fly-deployment-walkthrough.md).
- Recorded the boundary between repository work Codex can complete and account-owner actions John must perform before deployment.

### Decision

Deployment preparation remains separate from deployment itself. The next implementation can harden and package the runner without creating a Fly account, accepting charges, publishing credentials or exposing the backend. John retains control of those account and cost decisions.

## 2026-08-04 — Secured scenarios and live 3270 facts

### Changed

- Added short-lived HMAC-signed job capabilities, exact-origin CORS checks, request-size/content checks and a strict scenario allowlist.
- Added three server-owned real-regtest scenarios: standard payment, fee-policy warning and lifecycle negative control.
- Added `IBTCMPOL`, a GnuCOBOL treasury-policy program that distinguishes accepted controls (`RC=0`), policy warnings (`RC=4`) and invalid input (`RC=8`).
- Preserved the valid Bitcoin lifecycle while proving that `IBTCMTXL` rejects a deliberately altered copy with `RC=8`.
- Replaced the green recolour alone with an interactive 24×80 3270-style menu, SDSF, JCL, COBOL and transaction-facts display driven by the same API state as the modern view.
- Added an OpenAPI contract plus hosted-runner and API-security documentation.
- Preserved and linked the earlier hosted-demo/product-direction analysis.

### Decision

GitHub Pages may remain the public frontend while an isolated Render or Fly.io container runs Bitcoin Core regtest, Python and GnuCOBOL. The Mac does not need to stay online. Real IBM MQ Developer remains local because its licence is not appropriate for casual public hosting; the hosted runner will retain the replaceable MQ message contract until a properly entitled MQ service exists.

COBOL does not validate Bitcoin consensus. Bitcoin Core and deterministic Python establish the facts; COBOL performs lifecycle reconciliation and treasury-policy control over fixed-width enterprise records. The 3270 interface is a faithful display mode over those same facts, not a z/OS or terminal-emulator claim.

### Verification

- Added positive and warning-path integration tests for `IBTCMPOL`.
- Added secured API tests covering valid capabilities, missing capabilities, untrusted origins, unknown scenarios and arbitrary-field rejection.
- Added exact-length tests for the 160-character policy record and allowlist rejection at the controller.
- Passed all 31 automated Python/API/GnuCOBOL tests plus JavaScript syntax validation.
- Ran all three real-regtest scenarios through the secured API; standard completed, fee policy completed with expected `RC=4`, and the negative copy completed with expected `RC=8` while the original lifecycle stayed valid at `RC=0`.
- Submitted the negative scenario from the browser, observed 18 live events and 14 generated artifacts, and found no browser warnings or errors.
- Verified the 3270 display is exactly 24 lines, can switch among menu/SDSF/JCL/COBOL/transaction panels, and shows the same txid and return codes as the modern view.

This log records meaningful repository changes, the reasoning behind them, and what was actually verified. It should be updated in every project commit.

## 2026-08-04 — Hosted-demo and product-direction note

- Preserved the architecture discussion covering hosted execution, 3270 presentation, transaction scenarios, COBOL integration, Lightning, QA and reporting in [docs/hosted-demo-and-product-direction.md](docs/hosted-demo-and-product-direction.md).
- Recorded it as design input rather than silently expanding the implemented MVP.
- No runtime behavior changed in this documentation-only update.

## 2026-08-04 — Operator-triggered live job and Pages showcase

### Changed

- Changed `make lab` to prepare Bitcoin Core and wallets, then wait for an operator instead of automatically executing the transaction.
- Added a bounded `POST /api/v1/jobs` control and a read-only job-progress resource.
- Added staged orange glow, live event progression and transaction movement through the browser diagrams.
- Added a green-screen z/OS-inspired operator view with explicit simulation labels.
- Added a scripted static mode and GitHub Pages deployment workflow.
- Added visible credit for John Waldron's concept/direction and ChatGPT/Codex-assisted development.

### Decision

The browser can start exactly one predefined lab workflow and cannot send commands, RPC methods, paths, amounts or JCL to the host. GitHub Pages cannot execute the backend, so its animation is explicitly scripted. The green-screen view demonstrates an operator experience, not actual ISPF, SDSF or z/OS execution.

### Verified

- Confirmed the local dashboard starts in `READY` with zero evidence and no transaction lifecycle.
- Submitted from the browser and observed `CREATED` while the backend remained `RUNNING`, followed by all five transaction and six subsystem completion states.
- Completed a real 1,000,000-sat regtest transfer with two confirmations, COBOL controls passed and 12 generated artifacts.
- Confirmed concurrent submission rejection through an automated controller test.
- Ran the static showcase independently with `SCRIPTED SHOWCASE · NO LOCAL BACKEND` visible throughout.
- Exercised modern and green-screen views with no browser warnings or errors.
- Passed all 19 automated tests and JavaScript syntax validation.

## 2026-08-04 — Treasury transaction lifecycle

### Changed

- Added separate `ibtcm-treasury` and `ibtcm-beneficiary` regtest wallets.
- Constructed and signed a raw transaction before broadcast, then observed it through `CREATED → BROADCAST → MEMPOOL → MINED → CONFIRMED`.
- Added five simulated MQ lifecycle messages, a 192-character fixed-width export, a GnuCOBOL sequence/txid control and a deterministic treasury report.
- Added a transaction rail and new artifacts to the local browser lab.

### Decision

The transaction uses 1,000,000 valueless regtest satoshis. Bitcoin Core provides the lifecycle facts; Python records them; COBOL independently enforces their order and identity. MQ remains a labelled message-contract simulation.

### Verified

- Preserved one txid across creation, broadcast, mempool observation, mining and two confirmations.
- Transferred 1,000,000 regtest sats for a 141-sat fee; no real funds were involved.
- Published five `IBTCM.TX.LIFECYCLE` records through the simulated MQ contract.
- Accepted all five correct lifecycle records with COBOL `RC=0` and rejected an out-of-order lifecycle with `RC=8`.
- Passed all 17 automated tests.
- Displayed the five-stage transaction rail, COBOL status and treasury report in the local browser with no console errors.

## 2026-08-03 — GnuCOBOL evidence control

### Changed

- Installed GnuCOBOL 3.2 through Homebrew; the compiler and required libraries consume about 13 MB.
- Specified a 160-character fixed-width Bitcoin evidence record.
- Added `IBTCMCTL`, a real COBOL batch control that validates record structure and evidence status, writes a reconciliation report and returns `RC=8` on failure.
- Added VS Code build/lab tasks and exposed COBOL artifacts and status in the browser.

### Decision

COBOL is used for what it is good at: sequential records, control totals, condition codes and batch reporting. Python and Bitcoin Core remain responsible for RPC and cryptographic validation. GnuCOBOL success does not imply IBM Enterprise COBOL or z/OS compatibility.

### Verified

- Compiled with `cobc -x -free -Wall` without warnings.
- Accepted all 102 valid live-regtest evidence records with `RC=0`.
- Rejected a copied record whose overall status was deliberately changed to `N`, returning `RC=8` and identifying the rejected height/hash.
- Added automated positive and negative GnuCOBOL integration tests.
- Displayed `COBOL control — PASSED` and opened the reconciliation report in the local browser with no browser errors.

## 2026-08-03 — Live regtest subsystem theatre

### Changed

- Added `make lab` as the one-command local demonstration.
- Used the already-installed Bitcoin Core 30.0 binary and a private project-owned regtest data directory.
- Added an interactive subsystem map, event stream and generated-artifact workbench.
- Added live evidence, simulated MQ-contract events, simulated JES/SDSF spool, an integrity report and a design-only JCL deck.

### Decision

The Mac currently has about 12 GiB free. The repository is under 1 MB and existing regtest data is about 16 MB, so the lab uses dependency-free Python and native Bitcoin Core rather than installing a container VM and multi-gigabyte IBM MQ image. Every non-live enterprise component is labelled simulated.

### Verified

- Started and stopped the dedicated regtest node cleanly on port `18444`.
- Observed and deterministically validated 102 blocks through height 101 with zero review failures.
- Produced six allowlisted artifacts; the lab consumed about 4.3 MB of actual filesystem space.
- Served live REST summaries, state, events and artifact content.
- Rendered the subsystem map, event stream and artifact viewer without browser errors.
- Selected and inspected the simulated SDSF spool from the browser.

## 2026-08-03 — Public experiment, local dashboard

### Changed

- Consolidated the project around one repository: `johndtwaldron/ibtcm-node-monitor`.
- Kept GitHub Pages disabled until the demonstration is ready for deliberate publication.
- Retained the orange-on-jet-black dashboard as a local read-only interface served by `make serve`.
- Documented the project's portfolio, learning, product-hypothesis, and public-experiment purposes.

### Decision

The project will not present spare mainframe capacity as economically credible Bitcoin mining. The product hypothesis is an enterprise control and evidence layer around institution-operated Bitcoin Core nodes. That hypothesis remains unproven until prospective users validate it.

### Verified

- Eight deterministic Python tests pass.
- The local REST API returns health and evidence summary resources.
- The local dashboard renders generated fixture evidence without browser errors.

## 2026-08-03 — Browser dashboard and read-only API

- Added a dependency-free local REST API.
- Added a responsive portfolio dashboard using Bitcoin orange and a near-black interface.
- Separated synthetic static presentation from live local evidence.
- Added API summary tests and browser visual QA.

## 2026-08-03 — Initial proof of concept

- Created the deterministic Python validation core.
- Added Bitcoin Core RPC, JSONL evidence, IBM MQ adapter boundaries, reporting, tests, architecture notes, and a bounded COBOL integration plan.
- Explicitly excluded mainframe mining, autonomous AI validation, and untested z/OS claims.
