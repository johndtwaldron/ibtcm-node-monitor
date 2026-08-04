# Regtest transaction lifecycle specification

## Objective

Demonstrate one valueless Bitcoin transaction moving between two separate Bitcoin Core regtest wallets and through an institution-style control chain.

## Wallets

- `ibtcm-treasury`: owns mature regtest coinbase outputs and funds the transfer.
- `ibtcm-beneficiary`: owns the destination address and observes the confirmed receipt.

No mainnet or testnet connection is made. The private node starts with `listen=0` and uses RPC on localhost only.

## Lifecycle

| Sequence | State | Evidence |
|---:|---|---|
| 1 | `CREATED` | Raw transaction funded and signed; txid derived before broadcast |
| 2 | `BROADCAST` | `sendrawtransaction` accepts the exact txid |
| 3 | `MEMPOOL` | `getmempoolentry` finds the txid |
| 4 | `MINED` | Transaction has a block hash and one confirmation |
| 5 | `CONFIRMED` | A subsequent block raises confirmations to at least two |

## Amount

The demonstration transfers 1,000,000 regtest satoshis (0.01 regtest BTC). These units have no monetary value.

## MQ contract

Each transition is appended to `mq-events.jsonl` as `IBTCM.TX.LIFECYCLE` with `transport=SIMULATED_MQ_CONTRACT`. This proves the message contract, not delivery through a real queue manager.

## COBOL contract

`IBTCMTXL` reads five 192-character records from `cobol-tx-lifecycle.dat`. It requires:

- schema `001`;
- sequences 01 through 05 in strict order;
- one unchanged 64-character hexadecimal txid;
- the expected state for every sequence;
- a positive amount and valid status;
- exactly five records ending in `CONFIRMED`.

It writes `cobol-tx-control-report.txt` and returns `RC=8` on any failure.

## Treasury report

`treasury-report.md` records the txid, amount, miner fee, mined height, confirmation count, wallets, MQ simulation boundary, and both COBOL return codes. It is deterministic reporting; AI is not involved.
