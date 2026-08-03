# Development log

This log records meaningful repository changes, the reasoning behind them, and what was actually verified. It should be updated in every project commit.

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
