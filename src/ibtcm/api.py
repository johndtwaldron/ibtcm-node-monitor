import argparse
import json
import os
import ipaddress
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .security import JobAdmissionGate, SessionAuthority


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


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


def handler_factory(
    site_dir: Path,
    evidence_path: Path,
    lab_dir: Path | None = None,
    job_controller=None,
    *,
    allowed_origins: set[str] | None = None,
    session_authority: SessionAuthority | None = None,
    admission_gate: JobAdmissionGate | None = None,
    public_demo_enabled: bool = True,
    trust_proxy: bool = False,
    max_artifact_bytes: int = 1_000_000,
):
    authority = session_authority or SessionAuthority.from_environment()
    gate = admission_gate or JobAdmissionGate()
    allowed = allowed_origins or {"http://127.0.0.1:8080", "http://localhost:8080"}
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
        "cobol-policy": ("cobol-policy.dat", "text/plain"),
        "cobol-policy-report": ("cobol-policy-report.txt", "text/plain"),
        "cobol-tx-negative": ("cobol-tx-negative.dat", "text/plain"),
        "cobol-tx-negative-report": ("cobol-tx-negative-report.txt", "text/plain"),
        "descriptor-policy": ("descriptor-policy.json", "application/json"),
        "cobol-descriptor-policy": ("cobol-descriptor-policy.dat", "text/plain"),
        "cobol-descriptor-policy-report": ("cobol-descriptor-policy-report.txt", "text/plain"),
    }

    class ApiHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(site_dir), **kwargs)

        def request_origin(self) -> str | None:
            return self.headers.get("Origin")

        def origin_allowed(self) -> bool:
            origin = self.request_origin()
            return origin is None or origin in allowed

        def add_cors_headers(self) -> None:
            origin = self.request_origin()
            if origin and origin in allowed:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def send_json(self, payload: object, status: HTTPStatus = HTTPStatus.OK, headers: dict[str, str] | None = None) -> None:
            body = json.dumps(payload, indent=2).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.add_cors_headers()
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
            if path.stat().st_size > max_artifact_bytes:
                self.send_json({"error": "artifact exceeds public size limit"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            body = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.add_cors_headers()
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path.startswith("/api/") and not self.origin_allowed():
                self.send_json({"error": "origin not allowed"}, HTTPStatus.FORBIDDEN)
                return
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
            if path == "/api/v1/session":
                payload = authority.issue()
                payload["scenarios"] = job_controller.scenarios() if job_controller else []
                payload["control"] = "bounded-demo-capability"
                self.send_json(payload)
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

        def do_OPTIONS(self) -> None:
            if not self.origin_allowed():
                self.send_json({"error": "origin not allowed"}, HTTPStatus.FORBIDDEN)
                return
            self.send_response(HTTPStatus.NO_CONTENT)
            self.add_cors_headers()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-IBTCM-Control")
            self.send_header("Access-Control-Max-Age", "600")
            self.end_headers()

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path != "/api/v1/jobs" or job_controller is None:
                self.send_json({"error": "job control unavailable"}, HTTPStatus.NOT_FOUND)
                return
            if not public_demo_enabled:
                self.send_json({"error": "public demonstration is disabled"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            if not self.origin_allowed():
                self.send_json({"error": "origin not allowed"}, HTTPStatus.FORBIDDEN)
                return
            if not authority.verify(self.headers.get("X-IBTCM-Control")):
                self.send_json({"error": "missing or invalid control capability"}, HTTPStatus.UNAUTHORIZED)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json({"error": "content type must be application/json"}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length < 2 or length > 1024:
                self.send_json({"error": "request body must be between 2 and 1024 bytes"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            try:
                body = json.loads(self.rfile.read(length))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self.send_json({"error": "invalid JSON"}, HTTPStatus.BAD_REQUEST)
                return
            if not isinstance(body, dict) or set(body) != {"scenario_id"} or not isinstance(body["scenario_id"], str):
                self.send_json({"error": "only scenario_id is accepted"}, HTTPStatus.BAD_REQUEST)
                return
            if body["scenario_id"] not in {item["id"] for item in job_controller.scenarios()}:
                self.send_json({"error": "unknown scenario_id"}, HTTPStatus.BAD_REQUEST)
                return
            client_id = self.client_identifier()
            retry_after = gate.retry_after(client_id)
            if retry_after:
                self.send_json(
                    {"error": "demo cooldown active", "retry_after_seconds": retry_after},
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {"Retry-After": str(retry_after)},
                )
                return
            started, snapshot = job_controller.start(body["scenario_id"])
            if started:
                gate.record(client_id)
            self.send_json(snapshot, HTTPStatus.ACCEPTED if started else HTTPStatus.CONFLICT)

        def client_identifier(self) -> str:
            candidate = self.client_address[0]
            if trust_proxy:
                forwarded = self.headers.get("Fly-Client-IP") or self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
                if forwarded:
                    candidate = forwarded
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                return "invalid-client"

    return ApiHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the IBTCM read-only API and dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--site", type=Path, default=Path("site"))
    parser.add_argument("--evidence", type=Path, default=Path("build/evidence.jsonl"))
    parser.add_argument(
        "--allowed-origin",
        action="append",
        default=[],
        help="Exact browser origin allowed to call the API (repeatable)",
    )
    args = parser.parse_args()
    configured = set(args.allowed_origin)
    configured.update(filter(None, os.getenv("IBTCM_ALLOWED_ORIGINS", "").split(",")))
    configured.update({f"http://127.0.0.1:{args.port}", f"http://localhost:{args.port}"})
    server = ThreadingHTTPServer(
        (args.host, args.port),
        handler_factory(
            args.site,
            args.evidence,
            allowed_origins=configured,
            admission_gate=JobAdmissionGate(int(os.getenv("IBTCM_JOB_COOLDOWN_SECONDS", "120"))),
            public_demo_enabled=env_bool("IBTCM_PUBLIC_DEMO_ENABLED", True),
            trust_proxy=env_bool("IBTCM_TRUST_PROXY"),
            max_artifact_bytes=int(os.getenv("IBTCM_MAX_ARTIFACT_BYTES", "1000000")),
        ),
    )
    print(f"IBTCM0400I DASHBOARD=http://{args.host}:{args.port} API=/api/v1/summary")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
