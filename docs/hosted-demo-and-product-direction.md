# Hosted demo and product direction

Yes, we can make the public demonstration feel considerably more “live,” but Vercel alone is not the right place to run the complete stack.

The strongest product direction is also becoming clearer:

> IBTCM should not primarily be “Bitcoin Core running on z/OS.”  
> It should be the enterprise control, messaging, reconciliation and evidence layer connecting existing banking applications to institution-operated Bitcoin and Lightning nodes.

That is more technically credible and more commercially useful.

## 1. Vercel versus a genuinely live backend

Vercel would work well for:

- The frontend and 3270-style interface.
- REST endpoints.
- Authentication and demo-session creation.
- Reading stored demonstration results.
- AI-assisted report generation.
- Streaming a bounded event sequence to the browser.

It is not a good home for:

- A persistent Bitcoin Core node.
- A persistent IBM MQ queue manager.
- Long-lived GnuCOBOL jobs.
- Durable regtest wallets and blockchain state.
- A continuously running Lightning node.
- A WebSocket server.

Vercel functions have time, memory, filesystem and deployment-size limits. Their filesystem is read-only except for temporary `/tmp` storage, and Vercel Functions cannot act as WebSocket servers. [[Vercel Functions limits](https://vercel.com/docs/functions/limitations)](https://vercel.com/docs/functions/limitations), [[Vercel runtimes](https://vercel.com/docs/functions/runtimes)](https://vercel.com/docs/functions/runtimes), [[Vercel platform limits](https://vercel.com/docs/limits)](https://vercel.com/docs/limits).

### Recommended hosted architecture

```text
GitHub Pages or Vercel
        │
        │ HTTPS
        ▼
Public demonstration API
        │
        │ authenticated job request
        ▼
Isolated x86 Linux demonstration runner
 ├── Bitcoin Core regtest
 ├── Python IBTCM controller
 ├── GnuCOBOL programs
 ├── temporary evidence store
 └── message-contract adapter
        │
        ▼
Event stream / report storage
        │
        ▼
Browser animation and 3270 screen
```

A small persistent Linux host or container service should run the actual lab. Vercel can remain the polished control plane.

Every public run should:

1. Get its own run ID.
2. Use a bounded predefined scenario.
3. Accept no arbitrary RPC commands, COBOL, JCL or shell input.
4. Have a strict timeout and resource ceiling.
5. Delete wallets and working files afterwards.
6. Rate-limit users.
7. Return only sanitized evidence.
8. Keep all Bitcoin valueless and on regtest.

### Important MQ limitation

Real IBM MQ should remain local initially.

IBM’s developer container is restricted to development use, cannot be redistributed, and IBM describes it as restricted to a developer machine. It is therefore not something we should casually place behind a public internet demonstration. [[IBM MQ developer-container terms](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=containers-mq-advanced-developers-container-image)](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=containers-mq-advanced-developers-container-image).

For the hosted public demo, we have three choices:

- Continue using the MQ-compatible event contract.
- Use an open message broker online while showing how the adapter maps to MQ.
- Pay for or obtain properly entitled hosted IBM MQ later.

For the portfolio, real MQ locally plus a compatible hosted adapter is honest and sufficient.

## 2. The 3270-style screen

This is an excellent next step.

We should create a proper 24×80 mock terminal, not merely turn the CSS green. It could have several panels.

### Primary option menu

```text
IBTCM PRIMARY OPTION MENU                         SYSTEM: IBTCMZ1

OPTION ===>

  1  NODE       Bitcoin Core node status
  2  TRANS      Transaction lifecycle monitor
  3  MQ         Message queue events
  4  COBOL      Reconciliation controls
  5  SDSF       Job and spool output
  6  REPORT     Treasury integrity report
  7  SOURCE     View demonstration JCL/COBOL

 F1=HELP  F3=EXIT  F7=UP  F8=DOWN  ENTER=SELECT
```

### JCL submission

```text
ISPF COMMAND ===> SUBMIT 'IBTCM.JCL(IBTCM01)'

JOB IBTCM01(JOB00321) SUBMITTED
```

### SDSF status

```text
NP  JOBNAME   JobID     Owner  Prty Queue      C  Pos
    IBTCM01   JOB00321  IBTCM  15   EXECUTION
```

The live job would then update:

```text
BITNODE   ACTIVE
TXCREATE  RC=0000
TXBCAST   RC=0000
MEMPOOL   RC=0000
MINEBLK   RC=0000
CONFIRM   RC=0000
COBRECON  RC=0000
MQPUB     SIMULATED
TREPRPT   RC=0000
```

The source view should display the actual JCL and COBOL committed in the repository. The output view should display the actual GnuCOBOL result locally and labelled fixtures on Pages.

The screen must permanently say:

> SIMULATED 3270/ISPF/SDSF PRESENTATION — NOT CONNECTED TO z/OS

That makes it impressive without overstating what it is.

## 3. Multiple transaction scenarios

One happy-path transaction is no longer enough. We should turn the lab into a scenario runner.

| Scenario | Bitcoin behavior | COBOL purpose | Expected result |
|---|---|---|---|
| Standard payment | Created through confirmed | Lifecycle reconciliation | `RC=00` |
| High-fee payment | Valid but exceeds policy threshold | Treasury policy control | `RC=04` warning |
| Missing lifecycle record | Omit `MEMPOOL` from COBOL input | Sequence/completeness control | `RC=08` |
| Altered transaction ID | One record contains another txid | Identity reconciliation | `RC=08` |
| Reorg demonstration | Mine, invalidate block, return to mempool, re-mine | Reversal/reinstatement control | Initial settlement reversed |
| RBF replacement | Original transaction replaced before confirmation | Replacement linkage | Original cancelled, replacement tracked |
| Batch treasury run | Several transactions together | Control totals and settlement report | Totals reconcile |

The crucial distinction:

- Python/Bitcoin Core determine blockchain facts.
- COBOL reconciles lifecycle, policy, control totals and accounting state.
- COBOL does not implement Bitcoin cryptography.

### Suggested COBOL components

- `IBTCMTXL` — lifecycle ordering and transaction identity.
- `IBTCMREC` — end-of-run debit/credit reconciliation.
- `IBTCMPOL` — amount, fee and approval policy.
- `IBTCMRVR` — reorg reversal and reinstatement records.
- `IBTCMRPT` — batch treasury/control report.

Each scenario should expose:

- Input fixed-width records.
- COBOL source.
- JCL used to represent the job.
- Console messages.
- Return code.
- Reconciliation report.
- MQ-contract messages.
- Plain-English explanation.

## 4. The practical COBOL-to-Bitcoin use case

There is a real use case—but COBOL should not create private keys, sign Bitcoin transactions or speak Bitcoin P2P directly.

The most credible flow is:

```text
Existing COBOL treasury/custody application
        │
        │ payment or settlement instruction
        ▼
IBM MQ or z/OS Connect
        │
        ▼
IBTCM Bitcoin adapter
        │
        ├── validates enterprise policy
        ├── requests custody/HSM approval
        ├── builds or receives a PSBT
        ├── broadcasts through Bitcoin Core
        └── publishes lifecycle evidence
        │
        ▼
COBOL reconciliation application
        │
        ├── updates internal ledger
        ├── posts fees
        ├── handles reversals/reorgs
        └── produces control totals
```

IBM officially supports COBOL through MQ’s procedural interface, including MQI structures and COBOL samples. IBM also ships COBOL publish/subscribe examples for z/OS. [[IBM MQ COBOL programming](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=mqi-cobol-programming)](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=mqi-cobol-programming), [[MQ publish/subscribe samples on z/OS](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=zos-publishsubscribe-sample)](https://www.ibm.com/docs/en/ibm-mq/9.3.x?topic=zos-publishsubscribe-sample).

IBM z/OS Connect can expose z/OS applications as REST APIs and let COBOL applications call external APIs using generated language copybooks. That is a credible future route between existing COBOL systems and an IBTCM Bitcoin adapter. [[IBM z/OS Connect](https://www.ibm.com/products/zos-connect)](https://www.ibm.com/products/zos-connect), [[z/OS Connect technical guidance](https://www.ibm.com/support/z-content-solutions/zos-connect/)](https://www.ibm.com/support/z-content-solutions/zos-connect/).

### Most practical current use cases

1. Bitcoin withdrawal reconciliation for a custodian.
2. Deposit-confirmation events into an internal ledger.
3. Treasury transaction approval and evidence.
4. Fee and settlement accounting.
5. Reorg reversal handling.
6. Proof that an internal ledger entry corresponds to a particular on-chain transaction.
7. MQ delivery of transaction-state changes to risk, treasury, audit and operations systems.

That is a stronger proposition than “turn spare mainframe capacity into Bitcoin nodes.”

## 5. Lightning may be an even better commercial fit

Lightning creates more operational state than ordinary on-chain monitoring:

- Invoices created, accepted, settled or expired.
- Payments initiated, in flight, succeeded or failed.
- Channels active, inactive, opening or closing.
- Liquidity changes.
- HTLC failures.
- Peer availability.
- Force-close and timelock exposure.
- Fee-policy changes.
- Channel-backup freshness.
- On-chain funding and closing transactions.

LND exposes streams for channel updates, including active, inactive, opening and closed channels. Core Lightning also supports event notifications. [[LND channel event API](https://lightning.engineering/api-docs/api/lnd/lightning/subscribe-channel-events/)](https://lightning.engineering/api-docs/api/lnd/lightning/subscribe-channel-events/), [[Core Lightning event notifications](https://docs.corelightning.org/docs/event-notifications)](https://docs.corelightning.org/docs/event-notifications).

That maps naturally to MQ:

```text
IBTCM.LN.INVOICE.CREATED
IBTCM.LN.INVOICE.SETTLED
IBTCM.LN.PAYMENT.IN_FLIGHT
IBTCM.LN.PAYMENT.SUCCEEDED
IBTCM.LN.PAYMENT.FAILED
IBTCM.LN.CHANNEL.ACTIVE
IBTCM.LN.CHANNEL.INACTIVE
IBTCM.LN.CHANNEL.CLOSING
IBTCM.LN.LIQUIDITY.WARNING
```

COBOL could then reconcile:

```text
INVOICE CREATED → PAYMENT ACCEPTED → SETTLED → LEDGER POSTED
```

This is genuinely useful. Banks and custodians cannot treat Lightning payment state as a vague dashboard concern; it must integrate with accounting, reconciliation, incident management and audit systems.

The honest claim would be:

> IBTCM does not secure the Lightning Network. It helps an institution securely operate, monitor, reconcile and audit its own Lightning infrastructure.

Security requirements would be strict:

- Read-only, narrowly scoped macaroons for monitoring.
- Separate credentials for payment actions.
- TLS everywhere.
- No Lightning credentials in the browser or AI prompt.
- No automatic channel or payment actions from an LLM.
- Private payment data stays on-premises by default.

A two-node Lightning regtest lab is a sensible later milestone, after the on-chain scenario runner is mature.

## 6. Much stronger QA

This should become one of the project’s portfolio strengths.

### Playwright

Test both local and Pages modes:

- Initial local state is genuinely empty.
- Run starts only after button activation.
- Button disables while running.
- Concurrent submission is rejected.
- Every transaction state appears in order.
- Only the currently active component glows strongly.
- Completed components remain visibly complete.
- Green-screen view opens and closes correctly.
- Actual source/JCL/COBOL files are viewable.
- RC00, RC04 and RC08 scenarios render correctly.
- Artifacts match the selected run.
- Static mode always says scripted.
- Mobile layout.
- Keyboard navigation and focus order.
- Reduced-motion behavior.
- Accessibility labels and colour contrast.
- API failure, COBOL failure and Bitcoin RPC failure.
- Report generation failure.
- Page reload during a running job.
- Two browser tabs watching the same run.

### API testing

I recommend making OpenAPI the contract and adding:

- Python integration tests for every endpoint.
- A Postman or Bruno collection committed to the repository.
- Newman or Bruno CLI execution in CI.
- JSON Schema validation for lifecycle and MQ messages.
- Negative tests for unsupported paths and methods.
- Concurrency tests.
- Payload-size and malformed-input tests.
- Origin and CSRF tests.
- A test proving the public Pages build has no live job endpoint.
- A test proving transaction amounts cannot be supplied by the browser.

### Security issue to address next

The local `POST /api/v1/jobs` endpoint currently has a narrow action, but a malicious webpage could potentially attempt a blind request to a localhost service.

Before expanding it, we should add:

- A random per-process control token.
- A custom request header.
- Strict `Origin` validation.
- No CORS permission for external origins.
- Rate limiting.
- Explicit method allowlisting.
- A one-job-at-a-time execution lock.

The custom header forces a browser preflight, and our server should refuse foreign origins. This should come before hosted execution.

## 7. Intelligent reporting

The best report architecture is three-layered:

```text
Deterministic evidence
        │
        ▼
Deterministic policy and calculations
        │
        ▼
Optional AI narrative
```

### Deterministic sections

- Run identity and environment.
- Node and chain state.
- Transaction lifecycle table.
- Amounts and fees.
- Confirmation evidence.
- COBOL control totals and return codes.
- MQ delivery counts.
- Exceptions and policy violations.
- Artifact hashes.
- Reorg or replacement history.

### AI-assisted sections

- Executive summary.
- Explanation of warnings.
- Treasury impact.
- Operational observations.
- Recommended human actions.
- Comparison with previous runs.

Every AI statement should cite evidence record IDs:

```text
Finding:
Transaction TX-003 exceeded the demonstration fee policy.

Evidence:
POL-003, TXL-003-02, COBOL-RC04

Suggested action:
Review fee-selection policy before approving similar treasury batches.
```

The report should disclose:

- Model/provider.
- Generation time.
- Prompt/version.
- Evidence hash.
- Whether any data left the local environment.
- That AI did not validate Bitcoin or determine COBOL return codes.

A deterministic HTML report should always exist. AI enhances it but must never be required to complete the run.

## Recommended order

I would not tackle Vercel or hosted MQ first.

1. Secure the local job endpoint.
2. Build the proper 3270/ISPF/SDSF mock interface.
3. Add the multi-scenario transaction runner.
4. Add the new COBOL reconciliation and policy programs.
5. Add OpenAPI, Playwright, API collections and CI.
6. Add deterministic HTML reporting and optional AI narration.
7. Install and demonstrate real IBM MQ locally.
8. Create an isolated hosted runner for public “live” runs.
9. Add a two-node Lightning regtest laboratory.

That sequence produces portfolio value at every stage and keeps the engineering claims defensible. The eventual paid proposition becomes:

> Enterprise Bitcoin and Lightning control, reconciliation and evidence—integrated with the systems banks already operate.

That is considerably stronger than a novelty mainframe node.
