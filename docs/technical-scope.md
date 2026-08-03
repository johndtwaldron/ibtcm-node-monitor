# Technical scope and pushback

## Product hypothesis

An institution that owns Bitcoin exposure may value evidence generated from its own independently operated Bitcoin Core nodes, routed through familiar enterprise controls and messaging. That is plausible; it is not yet proven customer demand.

## The vertical slice

The first slice is **block observation → deterministic check → evidence → report**. It proves that modern Bitcoin data can be translated into enterprise-style operational records without changing Bitcoin consensus.

## Claims we will not make

- **No mainframe mining:** SHA-256 ASICs are the appropriate mining hardware.
- **No stronger consensus:** more institutional nodes do not add hash power and cannot force miners to include transactions.
- **No censorship verdict from omission:** mempools differ and transaction selection has many causes. Future work may expose exclusion indicators with confidence and caveats, not declare intent.
- **No z/OS performance/security claims:** those require access, measurement, and platform specialists.
- **No autonomous AI control:** AI output is advisory and derived from deterministic evidence.

## Why Python first

Python makes the RPC, evidence, testing, and reporting slice quick to inspect. Ports isolate Bitcoin RPC, evidence publication, and narrative generation so a Java/Spring implementation can later implement the same schemas. Java parity is a roadmap item, not duplicate code in the MVP.

## Real IBM MQ, practically

The Compose profile references IBM MQ Advanced for Developers from IBM Container Registry. The core has an optional `pymqi` adapter. Because this Apple Silicon Mac currently has no container runtime or MQ client libraries—and IBM's prebuilt image does not list ARM64—the Compose service requests `linux/amd64` emulation and MQ is documented but not falsely marked as locally verified.

## COBOL boundary

COBOL will consume a fixed-width block-evidence record or an MQ message and print an operations report. It will not parse raw Bitcoin blocks, implement consensus, manage keys, or call an LLM. This is credible integration evidence without making COBOL the wrong tool for cryptographic protocol handling.

## Security boundary

Regtest only, no real keys or funds, credentials through environment variables, AI off by default, and operator approval before any future remediation action. The proof of concept is not production software.
