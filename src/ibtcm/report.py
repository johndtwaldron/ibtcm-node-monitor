import argparse
import json
from pathlib import Path


def build_report(records: list[dict]) -> str:
    if not records:
        return "# IBTCM Integrity Report\n\nNo evidence records were supplied.\n"
    invalid = [record for record in records if not record["valid"]]
    return "\n".join(
        [
            "# IBTCM Integrity Report",
            "",
            "> Deterministic report. No AI model participated in validation.",
            "",
            f"- Evidence records: {len(records)}",
            f"- Height range: {min(r['height'] for r in records)}–{max(r['height'] for r in records)}",
            f"- Records requiring review: {len(invalid)}",
            f"- Total transactions observed: {sum(r['transaction_count'] for r in records)}",
            "",
            "## Operator assessment",
            "",
            "All supplied evidence passed deterministic checks." if not invalid else "One or more records failed deterministic checks; do not issue an attestation.",
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a deterministic evidence report")
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    records = [json.loads(line) for line in args.evidence.read_text().splitlines() if line.strip()]
    print(build_report(records))


if __name__ == "__main__":
    main()
