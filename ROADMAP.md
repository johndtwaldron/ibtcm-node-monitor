# Roadmap

## M0 — repository review (now)

- [x] Grounded scope and explicit non-claims
- [x] Deterministic Python core and fixture demo
- [x] Evidence schema, operator messages, and report
- [x] Optional IBM MQ adapter boundary
- [x] AI boundary with disabled-by-default provider
- [x] Read-only REST API and browser dashboard
- [x] Local orange-on-black browser dashboard
- [x] Public repository with Pages deliberately disabled
- [ ] Validate repository/product name before formal branding

## M1 — live local lab

- [x] Audit storage and avoid container dependencies with only 12 GiB free
- [x] Run a dedicated Bitcoin Core regtest and bootstrap a wallet safely
- [x] Generate evidence, simulated MQ events, SDSF-style spool and integrity report
- [x] Visualize subsystem handoffs and inspect artifacts in the browser
- [x] Compile and run a GnuCOBOL fixed-record control over Bitcoin evidence
- [x] Expose the COBOL input, report and return code in the browser lab
- [x] Create, sign, broadcast, mine and confirm a two-wallet regtest transaction
- [x] Publish all five lifecycle states through the simulated MQ contract
- [x] Reconcile the lifecycle order and txid with GnuCOBOL
- [x] Generate a deterministic treasury transaction report
- [x] Separate local lab startup from operator-triggered job execution
- [x] Stream job progress into glowing subsystem and transaction views
- [x] Add a clearly simulated z/OS-style operator presentation
- [x] Upgrade the presentation to an interactive 24×80 3270-style panel set
- [x] Add command-field, AID/PF-key mappings and SDSF-style job/spool drill-down
- [x] Publish the static scripted showcase through GitHub Pages
- [x] Protect job submission with expiring capabilities, exact origins and scenario allowlists
- [x] Add fee-policy and lifecycle-negative GnuCOBOL scenarios
- [x] Add a watch-only Miniscript descriptor/UTXO monitor with GnuCOBOL reconciliation
- [ ] Install or select a container runtime only if storage headroom improves
- [ ] Run IBM MQ Advanced for Developers and define queues/channels securely
- [ ] Verify end-to-end RPC → validator → JSONL → MQ
- [x] Switch the local dashboard from fixture evidence to live regtest evidence
- [ ] Reconsider Pages only after the live regtest → evidence → MQ story is demonstrable
- [x] Add secured API integration tests
- [ ] Add Playwright browser suites and updated screenshots

## M2 — portfolio depth

- [ ] Versioned JSON Schema for evidence and MQ messages
- [ ] Hash-chained daily evidence manifest and local signature
- [ ] AI narrative provider using aggregates only, with citations to evidence IDs
- [ ] Read-only ops suggestions with allowlisted recommendation types
- [x] Fixed-width exporter plus GnuCOBOL batch consumer
- [x] Provision an isolated hosted regtest runner after provider/cost review
- [x] Add checksum-pinned Docker/Fly packaging with safe-off defaults
- [x] Add public cooldown, deadline, artifact limit, persistent signing and sanitised errors
- [x] Add a manual-only Fly deployment workflow and configuration QA
- [x] Build the image through Fly's remote builder
- [x] Create the Fly app/volume and perform direct safe-off health tests
- [x] Enable bounded public jobs and connect Pages after hosted QA

## M3 — parity and platform validation

- [ ] Java implementation against the same contract tests
- [ ] Seek legitimate z/OS/LinuxONE sandbox or design partner
- [ ] Validate Db2, MQ, SMF, RACF, and ICSF assumptions on real systems
- [ ] Interview prospective users before expanding policy/governance scope

## Backlog candidates, not MVP promises

- Multi-node divergence observation
- Reorg evidence and alerting
- Fee/mempool telemetry
- Carefully qualified transaction-exclusion indicators
- Signed attestations and SIEM integration
