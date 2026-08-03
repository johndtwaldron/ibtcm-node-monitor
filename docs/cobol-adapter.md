# Bounded COBOL adapter (planned)

The COBOL portfolio demo will read a versioned fixed-width record exported from validated evidence and print a mainframe-style report.

Proposed v1 fields:

| Field | Width | Notes |
|---|---:|---|
| schema version | 3 | `001` |
| block height | 10 | zero-padded decimal |
| block hash | 64 | lowercase hex |
| transaction count | 10 | zero-padded decimal |
| Merkle status | 1 | `Y` or `N` |
| chain-link status | 1 | `Y` or `N` |

The exporter will own JSON parsing. COBOL will demonstrate stable contracts, batch input, validation of record shape, return codes, and report formatting. GnuCOBOL may be used locally; z/OS compilation will not be claimed without access.
