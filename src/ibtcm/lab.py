import argparse
import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .api import handler_factory
from .evidence import operator_message
from .report import build_report
from .rpc import BitcoinRpc
from .validation import verify_block


RPC_URL = "http://127.0.0.1:18444"
RPC_USER = "ibtcm"
RPC_PASSWORD = "local-regtest-only"
WALLET = "ibtcm-lab"


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class LabPaths:
    root: Path

    @property
    def bitcoin(self) -> Path:
        return self.root / "bitcoin"

    @property
    def evidence(self) -> Path:
        return self.root / "evidence.jsonl"

    @property
    def events(self) -> Path:
        return self.root / "events.jsonl"

    @property
    def mq_events(self) -> Path:
        return self.root / "mq-events.jsonl"

    @property
    def spool(self) -> Path:
        return self.root / "sdsf-spool.log"

    @property
    def report(self) -> Path:
        return self.root / "integrity-report.md"

    @property
    def state(self) -> Path:
        return self.root / "lab-state.json"

    @property
    def cobol_evidence(self) -> Path:
        return self.root / "cobol-evidence.dat"

    @property
    def cobol_report(self) -> Path:
        return self.root / "cobol-control-report.txt"


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(record, sort_keys=True) + "\n" for record in records), encoding="utf-8")


def event(stage: str, status: str, message: str, **details) -> dict:
    return {"ts": utc_now(), "stage": stage, "status": status, "message": message, "details": details}


def cobol_record(record: dict) -> str:
    source = str(record["source"])[:20].ljust(20)
    block_hash = str(record["block_hash"]).lower()[:64].ljust(64, "0")
    value = "".join(
        [
            "001",
            f"{int(record['height']):010d}",
            block_hash,
            f"{int(record['transaction_count']):010d}",
            "Y" if record["merkle_ok"] else "N",
            "Y" if record["chain_link_ok"] else "N",
            "Y" if record["valid"] else "N",
            source,
            " " * 50,
        ]
    )
    if len(value) != 160:
        raise ValueError(f"COBOL evidence record must be 160 characters, got {len(value)}")
    return value


def run_cobol_control(paths: LabPaths, evidence_records: list[dict]) -> dict:
    paths.cobol_evidence.write_text("".join(cobol_record(record) + "\n" for record in evidence_records), encoding="ascii")
    cobc = shutil.which("cobc")
    if not cobc:
        return {"status": "NOT_INSTALLED", "return_code": None, "message": "GnuCOBOL compiler not found"}
    repository = Path(__file__).resolve().parents[2]
    source = repository / "mainframe" / "IBTCMCTL.cob"
    binary_dir = repository / "build" / "cobol"
    binary_dir.mkdir(parents=True, exist_ok=True)
    binary = binary_dir / "ibtcmctl"
    compile_result = subprocess.run(
        [cobc, "-x", "-free", "-Wall", "-o", str(binary), str(source)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if compile_result.returncode != 0:
        return {"status": "COMPILE_FAILED", "return_code": compile_result.returncode, "message": compile_result.stderr.strip()}
    run_result = subprocess.run([str(binary)], cwd=paths.root, capture_output=True, text=True, timeout=30)
    return {
        "status": "PASSED" if run_result.returncode == 0 else "FAILED",
        "return_code": run_result.returncode,
        "message": run_result.stdout.strip() or run_result.stderr.strip(),
    }


class LocalRegtest:
    def __init__(self, paths: LabPaths):
        self.paths = paths
        self.rpc = BitcoinRpc(RPC_URL, RPC_USER, RPC_PASSWORD, timeout=5.0)

    def start(self) -> None:
        bitcoind = shutil.which("bitcoind")
        if not bitcoind:
            raise RuntimeError("bitcoind is required; install Bitcoin Core before running the live lab")
        self.paths.bitcoin.mkdir(parents=True, exist_ok=True)
        try:
            self.rpc.call("getblockchaininfo")
            return
        except Exception:
            pass
        command = [
            bitcoind,
            f"-datadir={self.paths.bitcoin}",
            "-regtest=1",
            "-server=1",
            "-daemonwait=1",
            "-txindex=1",
            "-listen=0",
            "-dnsseed=0",
            "-discover=0",
            "-rpcbind=127.0.0.1",
            "-rpcallowip=127.0.0.1",
            "-rpcport=18444",
            f"-rpcuser={RPC_USER}",
            f"-rpcpassword={RPC_PASSWORD}",
            "-fallbackfee=0.00001",
        ]
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=30)
        for _ in range(40):
            try:
                self.rpc.call("getblockchaininfo")
                return
            except Exception:
                time.sleep(0.25)
        raise RuntimeError("Bitcoin Core started but its regtest RPC did not become ready")

    def ensure_wallet_and_blocks(self, minimum_height: int = 101) -> int:
        loaded = self.rpc.call("listwallets")
        if WALLET not in loaded:
            available = {item["name"] for item in self.rpc.call("listwalletdir")["wallets"]}
            if WALLET in available:
                self.rpc.call("loadwallet", [WALLET])
            else:
                self.rpc.call("createwallet", [WALLET])
        wallet_rpc = BitcoinRpc(f"{RPC_URL}/wallet/{WALLET}", RPC_USER, RPC_PASSWORD, timeout=15.0)
        tip = self.rpc.call("getblockcount")
        if tip < minimum_height:
            address = wallet_rpc.call("getnewaddress", ["ibtcm-lab", "bech32"])
            wallet_rpc.call("generatetoaddress", [minimum_height - tip, address])
        return self.rpc.call("getblockcount")

    def stop(self) -> None:
        try:
            self.rpc.call("stop")
        except Exception:
            pass


def build_lab(paths: LabPaths, rpc: BitcoinRpc, tip: int) -> dict:
    paths.root.mkdir(parents=True, exist_ok=True)
    evidence_records: list[dict] = []
    events = [event("BITCOIN_CORE", "RUNNING", "Private regtest node RPC is ready", tip=tip)]
    previous_hash = None
    for height in range(0, tip + 1):
        block_hash = rpc.call("getblockhash", [height])
        block = rpc.call("getblock", [block_hash, 2])
        evidence = verify_block(block, previous_hash)
        evidence_records.append(evidence.to_dict())
        if not evidence.valid:
            events.append(event("VALIDATOR", "REVIEW", "Deterministic validation failed", height=height))
        previous_hash = evidence.block_hash

    valid_count = sum(record["valid"] for record in evidence_records)
    events.append(event("VALIDATOR", "COMPLETE", "Block evidence verified", checked=len(evidence_records), valid=valid_count))
    write_jsonl(paths.evidence, evidence_records)
    events.append(event("EVIDENCE", "WRITTEN", "Append-style evidence contract materialized", file=paths.evidence.name))

    mq_records = [
        {
            "event_type": "IBTCM.BLOCK.VERIFIED" if record["valid"] else "IBTCM.BLOCK.REVIEW",
            "transport": "SIMULATED_MQ_CONTRACT",
            "payload": {"height": record["height"], "hash": record["block_hash"], "valid": record["valid"]},
        }
        for record in evidence_records
    ]
    write_jsonl(paths.mq_events, mq_records)
    events.append(event("MQ_ADAPTER", "SIMULATED", "MQ-compatible event contract written; no queue manager used", messages=len(mq_records)))

    operator_lines = [
        "SDSF OUTPUT DISPLAY IBTCM01  JOB00001  DSID 2 LINE 0",
        "---- SIMULATED JES/SDSF SPOOL: NOT PRODUCED BY z/OS ----",
        "IBTCM0000I STEP=NODEOBS  RC=0000  SOURCE=BITCOIN_CORE_REGTEST",
        f"IBTCM0001I STEP=VERIFY   RC={'0000' if valid_count == len(evidence_records) else '0008'}  BLOCKS={len(evidence_records):07d}",
        "IBTCM0002I STEP=MQPUB    RC=0000  MODE=SIMULATED_MQ_CONTRACT",
        operator_message(verify_block(rpc.call("getblock", [rpc.call("getblockhash", [tip]), 2]), evidence_records[-2]["block_hash"] if tip else None)),
        "IBTCM0099I JOB IBTCM01 COMPLETE",
    ]
    paths.spool.write_text("\n".join(operator_lines) + "\n", encoding="utf-8")
    events.append(event("JES_SDSF", "SIMULATED", "Operator spool report generated", file=paths.spool.name))

    cobol_result = run_cobol_control(paths, evidence_records)
    events.append(
        event(
            "COBOL_CONTROL",
            cobol_result["status"],
            "GnuCOBOL fixed-width evidence control completed",
            return_code=cobol_result["return_code"],
            output=cobol_result["message"],
        )
    )
    if cobol_result["status"] != "PASSED":
        write_jsonl(paths.events, events)
        raise RuntimeError(f"COBOL evidence control did not pass: {cobol_result['message']}")

    paths.report.write_text(build_report(evidence_records), encoding="utf-8")
    events.append(event("REPORT", "COMPLETE", "Deterministic integrity report generated", file=paths.report.name))
    write_jsonl(paths.events, events)

    state = {
        "generated_at": utc_now(),
        "mode": "LIVE_REGTEST",
        "bitcoin_core": {"network": "regtest", "rpc": RPC_URL, "tip": tip},
        "validation": {"checked": len(evidence_records), "valid": valid_count, "requiring_review": len(evidence_records) - valid_count},
        "integrations": {
            "mq": "SIMULATED_CONTRACT",
            "jes_sdsf": "SIMULATED_OUTPUT",
            "cobol": f"GNUCOBOL_{cobol_result['status']}",
            "ai": "DISABLED",
        },
        "storage_bytes": sum(path.stat().st_size for path in paths.root.rglob("*") if path.is_file()),
    }
    paths.state.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local IBTCM subsystem demonstration")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--site", type=Path, default=Path("site"))
    parser.add_argument("--lab-dir", type=Path, default=Path("build/lab"))
    parser.add_argument("--keep-node", action="store_true", help="Leave the private regtest daemon running on exit")
    args = parser.parse_args()
    paths = LabPaths(args.lab_dir)
    regtest = LocalRegtest(paths)
    print("IBTCM1000I STARTING PRIVATE BITCOIN CORE REGTEST")
    regtest.start()
    try:
        tip = regtest.ensure_wallet_and_blocks()
        state = build_lab(paths, regtest.rpc, tip)
        print(f"IBTCM1001I VERIFIED={state['validation']['valid']} TIP={tip} MODE=LIVE_REGTEST")
        from http.server import ThreadingHTTPServer

        server = ThreadingHTTPServer((args.host, args.port), handler_factory(args.site, paths.evidence, paths.root))
        print(f"IBTCM1002I DASHBOARD=http://{args.host}:{args.port} CTRL_C=STOP")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        if not args.keep_node:
            regtest.stop()
            print("IBTCM1099I PRIVATE REGTEST STOPPED")


if __name__ == "__main__":
    main()
