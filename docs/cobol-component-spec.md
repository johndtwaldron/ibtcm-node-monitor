# COBOL component specification

## Purpose

`IBTCMCTL` is a batch-style control program that independently reconciles the fixed-width evidence exported by the Python Bitcoin verifier. Its purpose is to demonstrate a credible boundary between modern Bitcoin processing and traditional record-oriented bank operations.

It does **not** parse raw Bitcoin blocks, implement consensus rules, manage wallets or keys, call Bitcoin RPC, or claim z/OS compatibility merely because it compiles with GnuCOBOL.

## Why GnuCOBOL

COBOL is the language. GnuCOBOL is the open-source compiler implementation used on the Mac. `cobc` translates COBOL to C and uses the native C toolchain to create an executable. IBM Enterprise COBOL is a separate commercial implementation used on z/OS; a later port must be compiled and tested there.

VS Code is the editor and task runner, not the compiler. The repository provides tasks that invoke `cobc` and the resulting executable.

## Input contract: `cobol-evidence.dat`

Each line is exactly 160 data characters followed by the platform newline.

| Position | Length | Field | Rule |
|---:|---:|---|---|
| 1 | 3 | Schema version | Must equal `001` |
| 4 | 10 | Block height | Zero-padded numeric |
| 14 | 64 | Block hash | Lowercase hexadecimal |
| 78 | 10 | Transaction count | Zero-padded numeric |
| 88 | 1 | Merkle status | `Y` or `N` |
| 89 | 1 | Chain-link status | `Y` or `N` |
| 90 | 1 | Overall validation status | `Y` or `N` |
| 91 | 20 | Evidence source | Space-padded text |
| 111 | 50 | Reserved | Spaces in v1 |

## Processing

1. Open the fixed-width evidence file.
2. Read sequentially until end-of-file.
3. Validate schema, numeric fields, hash characters, and status flags.
4. Count total, accepted and rejected records.
5. Capture first and last block heights.
6. Write `cobol-control-report.txt`.
7. Emit a mainframe-style control message to standard output.

## Return codes

| Return code | Meaning |
|---:|---|
| 0 | All evidence records passed the COBOL control |
| 8 | File error, malformed record, failed Bitcoin evidence status, or no input records |

## z/OS porting path

- Replace local filenames with DD names and catalogued datasets/GDG generations.
- Compile using IBM Enterprise COBOL and resolve dialect warnings explicitly.
- Use JCL condition-code handling to prevent MQ publication after a failed control.
- Replace the simulated spool with real JES output and verify it in SDSF.
- Keep Bitcoin RPC and cryptographic validation outside COBOL unless a measured requirement justifies otherwise.

Until those steps are performed on z/OS, the repository describes this as a GnuCOBOL batch analogue.
