import argparse
import json
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


def load_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(records: list[dict]) -> dict:
    if not records:
        return {
            "mode": "live-local",
            "status": "NO_DATA",
            "records": 0,
            "tip": None,
            "transactions": 0,
            "requiring_review": 0,
        }
    requiring_review = sum(not record.get("valid", False) for record in records)
    return {
        "mode": "live-local",
        "status": "REVIEW" if requiring_review else "HEALTHY",
        "records": len(records),
        "tip": max(record["height"] for record in records),
        "transactions": sum(record["transaction_count"] for record in records),
        "requiring_review": requiring_review,
    }


def handler_factory(site_dir: Path, evidence_path: Path, lab_dir: Path | None = None, job_controller=None):
    artifacts = {
        "evidence": ("evidence.jsonl", "application/x-ndjson"),
        "events": ("events.jsonl", "application/x-ndjson"),
        "mq-events": ("mq-events.jsonl", "application/x-ndjson"),
        "sdsf-spool": ("sdsf-spool.log", "text/plain"),
        "integrity-report": ("integrity-report.md", "text/markdown"),
        "lab-state": ("lab-state.json", "application/json"),
        "cobol-evidence": ("cobol-evidence.dat", "text/plain"),
        "cobol-control-report": ("cobol-control-report.txt", "text/plain"),
        "transaction-lifecycle": ("transaction-lifecycle.json", "application/json"),
        "cobol-tx-lifecycle": ("cobol-tx-lifecycle.dat", "text/plain"),
        "cobol-tx-control-report": ("cobol-tx-control-report.txt", "text/plain"),
        "treasury-report": ("treasury-report.md", "text/markdown"),
    }

    class ApiHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(site_dir), **kwargs)

        def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, indent=2).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_artifact(self, key: str) -> None:
            if lab_dir is None or key not in artifacts:
                self.send_json({"error": "artifact not found"}, HTTPStatus.NOT_FOUND)
                return
            filename, content_type = artifacts[key]
            path = lab_dir / filename
            if not path.exists():
                self.send_json({"error": "artifact not generated"}, HTTPStatus.NOT_FOUND)
                return
            body = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            records = load_records(evidence_path)
            if path == "/api/v1/health":
                self.send_json({"service": "ibtcm-monitor", "status": "UP", "authoritative": False})
                return
            if path == "/api/v1/summary":
                self.send_json(summarize(records))
                return
            if path == "/api/v1/evidence":
                self.send_json({"items": records, "count": len(records)})
                return
            if path == "/api/v1/lab":
                state_path = lab_dir / "lab-state.json" if lab_dir else None
                state = json.loads(state_path.read_text()) if state_path and state_path.exists() else {"mode": "FIXTURE"}
                self.send_json(state)
                return
            if path == "/api/v1/events":
                events_path = lab_dir / "events.jsonl" if lab_dir else None
                events = load_records(events_path) if events_path else []
                self.send_json({"items": events, "count": len(events)})
                return
            if path == "/api/v1/transaction":
                transaction_path = lab_dir / "transaction-lifecycle.json" if lab_dir else None
                transaction = json.loads(transaction_path.read_text()) if transaction_path and transaction_path.exists() else {"lifecycle": []}
                self.send_json(transaction)
                return
            if path == "/api/v1/job":
                if job_controller is None:
                    self.send_json({"status": "UNAVAILABLE", "events": []}, HTTPStatus.NOT_FOUND)
                else:
                    self.send_json(job_controller.snapshot())
                return
            if path == "/api/v1/artifacts":
                available = [
                    {"id": key, "filename": filename, "url": f"/api/v1/artifacts/{key}"}
                    for key, (filename, _) in artifacts.items()
                    if lab_dir and (lab_dir / filename).exists()
                ]
                self.send_json({"items": available, "count": len(available)})
                return
            if path.startswith("/api/v1/artifacts/"):
                self.send_artifact(path.rsplit("/", 1)[-1])
                return
            super().do_GET()

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path != "/api/v1/jobs" or job_controller is None:
                self.send_json({"error": "job control unavailable"}, HTTPStatus.NOT_FOUND)
                return
            started, snapshot = job_controller.start()
            self.send_json(snapshot, HTTPStatus.ACCEPTED if started else HTTPStatus.CONFLICT)

    return ApiHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the IBTCM read-only API and dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--site", type=Path, default=Path("site"))
    parser.add_argument("--evidence", type=Path, default=Path("build/evidence.jsonl"))
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), handler_factory(args.site, args.evidence))
    print(f"IBTCM0400I DASHBOARD=http://{args.host}:{args.port} API=/api/v1/summary")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
