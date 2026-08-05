import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from .api import env_bool, handler_factory
from .security import JobAdmissionGate, SessionAuthority
from .evidence import operator_message
from .report import build_report
from .rpc import BitcoinRpc
from .validation import verify_block


RPC_URL = "http://127.0.0.1:18444"
RPC_USER = "ibtcm"
RPC_PASSWORD = "local-regtest-only"
TREASURY_WALLET = "ibtcm-treasury"
BENEFICIARY_WALLET = "ibtcm-beneficiary"
TRANSFER_SATS = 1_000_000
ProgressCallback = Callable[[str, str, str], None]

SCENARIOS = {
    "standard-payment": {
        "id": "standard-payment",
        "title": "Standard treasury payment",
        "description": "A real regtest payment passes lifecycle and block-evidence COBOL controls.",
        "expected": "PASS",
    },
    "fee-policy-warning": {
        "id": "fee-policy-warning",
        "title": "Fee policy warning",
        "description": "A valid regtest payment is accepted by Bitcoin but exceeds a deliberately tight treasury fee policy.",
        "expected": "WARNING",
    },
    "lifecycle-negative-control": {
        "id": "lifecycle-negative-control",
        "title": "Lifecycle negative control",
        "description": "A real valid payment is preserved, while an altered control copy proves COBOL rejects an out-of-order state.",
        "expected": "EXPECTED_REJECTION",
    },
    "descriptor-policy-monitor": {
        "id": "descriptor-policy-monitor",
        "title": "Watch-only Miniscript policy",
        "description": "Funds a regtest Miniscript descriptor and reconciles its watch-only policy evidence without giving IBTCM signing authority.",
        "expected": "PASS",
    },
}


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

    @property
    def transaction(self) -> Path:
        return self.root / "transaction-lifecycle.json"

    @property
    def cobol_transaction(self) -> Path:
        return self.root / "cobol-tx-lifecycle.dat"

    @property
    def cobol_transaction_report(self) -> Path:
        return self.root / "cobol-tx-control-report.txt"

    @property
    def treasury_report(self) -> Path:
        return self.root / "treasury-report.md"

    @property
    def policy_record(self) -> Path:
        return self.root / "cobol-policy.dat"

    @property
    def policy_report(self) -> Path:
        return self.root / "cobol-policy-report.txt"

    @property
    def negative_lifecycle(self) -> Path:
        return self.root / "cobol-tx-negative.dat"

    @property
    def negative_report(self) -> Path:
        return self.root / "cobol-tx-negative-report.txt"

    @property
    def descriptor_policy(self) -> Path:
        return self.root / "descriptor-policy.json"

    @property
    def descriptor_policy_record(self) -> Path:
        return self.root / "cobol-descriptor-policy.dat"

    @property
    def descriptor_policy_report(self) -> Path:
        return self.root / "cobol-descriptor-policy-report.txt"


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


def lifecycle_cobol_record(record: dict) -> str:
    value = "".join(
        [
            "001",
            f"{int(record['sequence']):02d}",
            str(record["state"])[:12].ljust(12),
            str(record["txid"]).lower()[:64].ljust(64, "0"),
            f"{int(record['amount_sats']):016d}",
            f"{int(record['fee_sats']):016d}",
            f"{int(record.get('block_height') or 0):010d}",
            f"{int(record.get('confirmations') or 0):06d}",
            "Y" if record["valid"] else "N",
            str(record["observed_at"])[:14].ljust(14),
            "bitcoin-core-rpc".ljust(20),
            " " * 28,
        ]
    )
    if len(value) != 192:
        raise ValueError(f"COBOL lifecycle record must be 192 characters, got {len(value)}")
    return value


def compile_and_run_cobol(source_name: str, binary_name: str, cwd: Path) -> dict:
    cobc = shutil.which("cobc")
    if not cobc:
        return {"status": "NOT_INSTALLED", "return_code": None, "message": "GnuCOBOL compiler not found"}
    repository = Path(__file__).resolve().parents[2]
    source = repository / "mainframe" / source_name
    binary_dir = repository / "build" / "cobol"
    binary_dir.mkdir(parents=True, exist_ok=True)
    binary = binary_dir / binary_name
    compiled = subprocess.run([cobc, "-x", "-free", "-Wall", "-o", str(binary), str(source)], capture_output=True, text=True, timeout=30)
    if compiled.returncode != 0:
        return {"status": "COMPILE_FAILED", "return_code": compiled.returncode, "message": compiled.stderr.strip()}
    executed = subprocess.run([str(binary)], cwd=cwd, capture_output=True, text=True, timeout=30)
    return {
        "status": "PASSED" if executed.returncode == 0 else "FAILED",
        "return_code": executed.returncode,
        "message": executed.stdout.strip() or executed.stderr.strip(),
    }


def run_lifecycle_cobol_control(paths: LabPaths, lifecycle: list[dict]) -> dict:
    paths.cobol_transaction.write_text("".join(lifecycle_cobol_record(record) + "\n" for record in lifecycle), encoding="ascii")
    return compile_and_run_cobol("IBTCMTXL.cob", "ibtcmtxl", paths.root)


def policy_cobol_record(transaction: dict, max_fee_sats: int) -> str:
    final = transaction["lifecycle"][-1]
    value = "".join(
        [
            "001",
            str(transaction["txid"]).lower()[:64].ljust(64, "0"),
            f"{int(final['amount_sats']):016d}",
            f"{int(final['fee_sats']):016d}",
            f"{2_000_000:016d}",
            f"{max_fee_sats:016d}",
            f"{int(final['confirmations']):06d}",
            "Y" if final["valid"] else "N",
            " " * 22,
        ]
    )
    if len(value) != 160:
        raise ValueError(f"COBOL policy record must be 160 characters, got {len(value)}")
    return value


def run_policy_cobol_control(paths: LabPaths, transaction: dict, max_fee_sats: int) -> dict:
    paths.policy_record.write_text(policy_cobol_record(transaction, max_fee_sats) + "\n", encoding="ascii")
    return compile_and_run_cobol("IBTCMPOL.cob", "ibtcmpol", paths.root)


def run_negative_lifecycle_control(paths: LabPaths, lifecycle: list[dict]) -> dict:
    altered = [dict(record) for record in lifecycle]
    altered[2]["state"] = "MINED"
    control_dir = paths.root / "negative-control"
    control_dir.mkdir(exist_ok=True)
    (control_dir / "cobol-tx-lifecycle.dat").write_text(
        "".join(lifecycle_cobol_record(record) + "\n" for record in altered), encoding="ascii"
    )
    result = compile_and_run_cobol("IBTCMTXL.cob", "ibtcmtxl-negative", control_dir)
    paths.negative_lifecycle.write_text(
        "".join(lifecycle_cobol_record(record) + "\n" for record in altered), encoding="ascii"
    )
    generated = control_dir / "cobol-tx-control-report.txt"
    if generated.exists():
        paths.negative_report.write_text(generated.read_text(encoding="utf-8"), encoding="utf-8")
    return result


def descriptor_policy_cobol_record(policy: dict, transaction: dict) -> str:
    final = transaction["lifecycle"][-1]
    value = "".join(
        [
            "001",
            str(policy["policy_id"])[:32].ljust(32),
            str(policy["policy_hash"]).lower()[:64].ljust(64, "0"),
            str(transaction["txid"]).lower()[:64].ljust(64, "0"),
            f"{int(transaction['destination_vout']):04d}",
            f"{int(final['amount_sats']):016d}",
            f"{int(final['confirmations']):06d}",
            "Y" if policy["watch_only"] else "N",
            "Y" if policy["solvable"] else "N",
            "Y" if policy["has_private_keys"] else "N",
            f"{int(policy['timelock_blocks']):06d}",
            " " * 58,
        ]
    )
    if len(value) != 256:
        raise ValueError(f"COBOL descriptor-policy record must be 256 characters, got {len(value)}")
    return value


def run_descriptor_policy_cobol_control(paths: LabPaths, policy: dict, transaction: dict) -> dict:
    paths.descriptor_policy_record.write_text(
        descriptor_policy_cobol_record(policy, transaction) + "\n", encoding="ascii"
    )
    return compile_and_run_cobol("IBTCMDPL.cob", "ibtcmdpl", paths.root)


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

    def ensure_wallet(self, name: str) -> BitcoinRpc:
        loaded = self.rpc.call("listwallets")
        if name not in loaded:
            available = {item["name"] for item in self.rpc.call("listwalletdir")["wallets"]}
            if name in available:
                self.rpc.call("loadwallet", [name])
            else:
                self.rpc.call("createwallet", [name])
        return BitcoinRpc(f"{RPC_URL}/wallet/{name}", RPC_USER, RPC_PASSWORD, timeout=15.0)

    def ensure_wallets_and_funds(self) -> tuple[BitcoinRpc, BitcoinRpc]:
        treasury = self.ensure_wallet(TREASURY_WALLET)
        beneficiary = self.ensure_wallet(BENEFICIARY_WALLET)
        if float(treasury.call("getbalance")) < 1.0:
            address = treasury.call("getnewaddress", ["ibtcm-mining", "bech32"])
            treasury.call("generatetoaddress", [101, address])
        return treasury, beneficiary

    def build_watch_policy(self, treasury: BitcoinRpc, recovery: BitcoinRpc) -> dict:
        treasury_address = treasury.call("getnewaddress", ["ibtcm-policy-treasury", "bech32"])
        recovery_address = recovery.call("getnewaddress", ["ibtcm-policy-recovery", "bech32"])
        treasury_pubkey = treasury.call("getaddressinfo", [treasury_address])["pubkey"]
        recovery_pubkey = recovery.call("getaddressinfo", [recovery_address])["pubkey"]
        source = f"wsh(or_d(pk({treasury_pubkey}),and_v(v:pk({recovery_pubkey}),older(10))))"
        info = self.rpc.call("getdescriptorinfo", [source])
        destination = self.rpc.call("deriveaddresses", [info["descriptor"]])[0]
        return {
            "policy_id": "TREASURY-RECOVERY-01",
            "policy_hash": hashlib.sha256(info["descriptor"].encode()).hexdigest(),
            "descriptor": info["descriptor"],
            "descriptor_checksum": info["checksum"],
            "destination": destination,
            "normal_path": "TREASURY_KEY",
            "recovery_path": "RECOVERY_KEY_AFTER_10_BLOCKS",
            "timelock_blocks": 10,
            "watch_only": True,
            "solvable": bool(info["issolvable"]),
            "has_private_keys": bool(info["hasprivatekeys"]),
        }

    def execute_transaction(
        self,
        treasury: BitcoinRpc,
        beneficiary: BitcoinRpc,
        progress: ProgressCallback | None = None,
        destination: str | None = None,
    ) -> dict:
        observed: list[dict] = []
        destination = destination or beneficiary.call("getnewaddress", ["ibtcm-beneficiary", "bech32"])
        amount_btc = TRANSFER_SATS / 100_000_000
        raw = self.rpc.call("createrawtransaction", [[], [{destination: amount_btc}]])
        funded = treasury.call("fundrawtransaction", [raw])
        signed = treasury.call("signrawtransactionwithwallet", [funded["hex"]])
        if not signed.get("complete"):
            raise RuntimeError("treasury wallet did not completely sign the regtest transaction")
        decoded = self.rpc.call("decoderawtransaction", [signed["hex"]])
        txid = decoded["txid"]
        destination_vout = next(
            output["n"]
            for output in decoded["vout"]
            if output.get("scriptPubKey", {}).get("address") == destination
        )
        fee_sats = round(float(funded["fee"]) * 100_000_000)

        def record(sequence: int, state: str, *, block_height: int = 0, confirmations: int = 0) -> None:
            observed.append(
                {
                    "sequence": sequence,
                    "state": state,
                    "txid": txid,
                    "amount_sats": TRANSFER_SATS,
                    "fee_sats": fee_sats,
                    "block_height": block_height,
                    "confirmations": confirmations,
                    "valid": True,
                    "observed_at": datetime.now(UTC).strftime("%Y%m%d%H%M%S"),
                }
            )
            if progress:
                progress("TX_LIFECYCLE", state, f"Transaction observed as {state.lower()}")

        record(1, "CREATED")
        broadcast_txid = self.rpc.call("sendrawtransaction", [signed["hex"]])
        if broadcast_txid != txid:
            raise RuntimeError("broadcast txid differs from the pre-broadcast decoded txid")
        record(2, "BROADCAST")
        self.rpc.call("getmempoolentry", [txid])
        record(3, "MEMPOOL")

        miner_address = treasury.call("getnewaddress", ["ibtcm-confirmation", "bech32"])
        treasury.call("generatetoaddress", [1, miner_address])
        mined = self.rpc.call("getrawtransaction", [txid, True])
        block_header = self.rpc.call("getblockheader", [mined["blockhash"], True])
        record(4, "MINED", block_height=block_header["height"], confirmations=int(mined.get("confirmations", 1)))

        treasury.call("generatetoaddress", [1, miner_address])
        confirmed = self.rpc.call("getrawtransaction", [txid, True])
        confirmations = int(confirmed.get("confirmations", 0))
        if confirmations < 2:
            raise RuntimeError(f"expected at least two confirmations, got {confirmations}")
        record(5, "CONFIRMED", block_height=block_header["height"], confirmations=confirmations)
        return {"txid": txid, "destination": destination, "destination_vout": destination_vout, "lifecycle": observed}

    def stop(self) -> None:
        try:
            self.rpc.call("stop")
        except Exception:
            pass


def build_lab(
    paths: LabPaths,
    rpc: BitcoinRpc,
    tip: int,
    transaction: dict,
    progress: ProgressCallback | None = None,
    scenario_id: str = "standard-payment",
    check_deadline: Callable[[], None] | None = None,
) -> dict:
    paths.root.mkdir(parents=True, exist_ok=True)
    evidence_records: list[dict] = []
    events = [event("BITCOIN_CORE", "RUNNING", "Private regtest node RPC is ready", tip=tip)]
    if progress:
        progress("VALIDATOR", "RUNNING", f"Verifying blocks 0 through {tip}")
    previous_hash = None
    for height in range(0, tip + 1):
        if check_deadline:
            check_deadline()
        block_hash = rpc.call("getblockhash", [height])
        block = rpc.call("getblock", [block_hash, 2])
        evidence = verify_block(block, previous_hash)
        evidence_records.append(evidence.to_dict())
        if not evidence.valid:
            events.append(event("VALIDATOR", "REVIEW", "Deterministic validation failed", height=height))
        previous_hash = evidence.block_hash

    valid_count = sum(record["valid"] for record in evidence_records)
    events.append(event("VALIDATOR", "COMPLETE", "Block evidence verified", checked=len(evidence_records), valid=valid_count))
    if progress:
        progress("VALIDATOR", "COMPLETE", f"Verified {valid_count} of {len(evidence_records)} blocks")
    write_jsonl(paths.evidence, evidence_records)
    events.append(event("EVIDENCE", "WRITTEN", "Append-style evidence contract materialized", file=paths.evidence.name))
    if progress:
        progress("EVIDENCE", "WRITTEN", "Append-style evidence contract materialized")

    mq_records = [
        {
            "event_type": "IBTCM.BLOCK.VERIFIED" if record["valid"] else "IBTCM.BLOCK.REVIEW",
            "transport": "SIMULATED_MQ_CONTRACT",
            "payload": {"height": record["height"], "hash": record["block_hash"], "valid": record["valid"]},
        }
        for record in evidence_records
    ]
    mq_records.extend(
        {
            "event_type": "IBTCM.TX.LIFECYCLE",
            "transport": "SIMULATED_MQ_CONTRACT",
            "payload": record,
        }
        for record in transaction["lifecycle"]
    )
    policy = transaction.get("descriptor_policy")
    if policy:
        mq_records.extend(
            [
                {
                    "event_type": "IBTCM.POLICY.REGISTERED",
                    "transport": "SIMULATED_MQ_CONTRACT",
                    "payload": {
                        "policy_id": policy["policy_id"],
                        "policy_hash": policy["policy_hash"],
                        "watch_only": policy["watch_only"],
                        "has_private_keys": policy["has_private_keys"],
                    },
                },
                {
                    "event_type": "IBTCM.UTXO.DETECTED",
                    "transport": "SIMULATED_MQ_CONTRACT",
                    "payload": {
                        "policy_id": policy["policy_id"],
                        "txid": transaction["txid"],
                        "vout": transaction["destination_vout"],
                        "amount_sats": TRANSFER_SATS,
                    },
                },
            ]
        )
    write_jsonl(paths.mq_events, mq_records)
    events.append(event("MQ_ADAPTER", "SIMULATED", "MQ-compatible event contract written; no queue manager used", messages=len(mq_records)))
    if progress:
        progress("MQ_ADAPTER", "SIMULATED", f"Wrote {len(mq_records)} MQ-contract messages")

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
    if progress:
        progress("JES_SDSF", "SIMULATED", "Operator spool report generated")

    cobol_result = run_cobol_control(paths, evidence_records)
    if progress:
        progress("COBOL_CONTROL", cobol_result["status"], f"Block evidence control RC={cobol_result['return_code']}")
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

    lifecycle_result = run_lifecycle_cobol_control(paths, transaction["lifecycle"])
    if progress:
        progress("COBOL_TX_CONTROL", lifecycle_result["status"], f"Lifecycle control RC={lifecycle_result['return_code']}")
    events.extend(
        event(
            "TX_LIFECYCLE",
            record["state"],
            f"Transaction observed as {record['state'].lower()}",
            txid=record["txid"],
            sequence=record["sequence"],
        )
        for record in transaction["lifecycle"]
    )
    events.append(
        event(
            "COBOL_TX_CONTROL",
            lifecycle_result["status"],
            "GnuCOBOL lifecycle sequence control completed",
            return_code=lifecycle_result["return_code"],
            output=lifecycle_result["message"],
        )
    )
    if lifecycle_result["status"] != "PASSED":
        write_jsonl(paths.events, events)
        raise RuntimeError(f"COBOL transaction lifecycle control did not pass: {lifecycle_result['message']}")

    scenario_control = {"status": "NOT_APPLICABLE", "return_code": None, "message": "No additional scenario control"}
    if scenario_id == "fee-policy-warning":
        # This low threshold is intentional: the scenario demonstrates that a
        # transaction can be consensus-valid while requiring treasury review.
        scenario_control = run_policy_cobol_control(paths, transaction, max_fee_sats=100)
        expected_warning = scenario_control["return_code"] == 4
        status = "EXPECTED_WARNING" if expected_warning else "UNEXPECTED_RESULT"
        if progress:
            progress("COBOL_POLICY", status, f"Treasury fee policy RC={scenario_control['return_code']}")
        events.append(
            event(
                "COBOL_POLICY",
                status,
                "GnuCOBOL treasury policy control completed",
                control_status=scenario_control["status"],
                return_code=scenario_control["return_code"],
                output=scenario_control["message"],
            )
        )
        if not expected_warning:
            write_jsonl(paths.events, events)
            raise RuntimeError(f"fee-policy scenario expected COBOL RC=4, got {scenario_control['return_code']}")
        scenario_control = {**scenario_control, "status": status}
    elif scenario_id == "lifecycle-negative-control":
        scenario_control = run_negative_lifecycle_control(paths, transaction["lifecycle"])
        expected_rejection = scenario_control["return_code"] == 8
        status = "EXPECTED_REJECTION" if expected_rejection else "UNEXPECTED_RESULT"
        if progress:
            progress("COBOL_NEGATIVE", status, f"Altered lifecycle control RC={scenario_control['return_code']}")
        events.append(
            event(
                "COBOL_NEGATIVE",
                status,
                "GnuCOBOL rejected the deliberately altered control copy",
                control_status=scenario_control["status"],
                return_code=scenario_control["return_code"],
                output=scenario_control["message"],
            )
        )
        if not expected_rejection:
            write_jsonl(paths.events, events)
            raise RuntimeError(f"negative-control scenario expected COBOL RC=8, got {scenario_control['return_code']}")
        scenario_control = {**scenario_control, "status": status}
    elif scenario_id == "descriptor-policy-monitor":
        policy = transaction["descriptor_policy"]
        paths.descriptor_policy.write_text(json.dumps(policy, indent=2), encoding="utf-8")
        scenario_control = run_descriptor_policy_cobol_control(paths, policy, transaction)
        expected_pass = scenario_control["return_code"] == 0
        status = "PASSED" if expected_pass else "UNEXPECTED_RESULT"
        if progress:
            progress("COBOL_DESCRIPTOR", status, f"Watch-only descriptor control RC={scenario_control['return_code']}")
        events.extend(
            [
                event("POLICY_MONITOR", "REGISTERED", "Watch-only Miniscript descriptor registered", policy_id=policy["policy_id"]),
                event("POLICY_MONITOR", "UTXO_DETECTED", "Confirmed output matched registered policy", txid=transaction["txid"]),
                event(
                    "COBOL_DESCRIPTOR",
                    status,
                    "GnuCOBOL watch-only descriptor reconciliation completed",
                    return_code=scenario_control["return_code"],
                    output=scenario_control["message"],
                ),
            ]
        )
        if not expected_pass:
            write_jsonl(paths.events, events)
            raise RuntimeError(f"descriptor-policy scenario expected COBOL RC=0, got {scenario_control['return_code']}")
        scenario_control = {**scenario_control, "status": status}

    transaction_payload = {
        **transaction,
        "cobol_control": lifecycle_result,
        "final": transaction["lifecycle"][-1],
        "scenario": SCENARIOS[scenario_id],
        "scenario_control": scenario_control,
        "descriptor_policy": transaction.get("descriptor_policy"),
    }
    paths.transaction.write_text(json.dumps(transaction_payload, indent=2), encoding="utf-8")
    final = transaction["lifecycle"][-1]
    paths.treasury_report.write_text(
        "\n".join(
            [
                "# IBTCM Treasury Transaction Report",
                "",
                "> Deterministic regtest report. No real funds and no AI-generated conclusions.",
                "",
                f"- Transaction ID: `{transaction['txid']}`",
                f"- From wallet: `{TREASURY_WALLET}`",
                f"- To wallet: `{BENEFICIARY_WALLET}`",
                f"- Destination: `{transaction['destination']}`",
                f"- Amount: {TRANSFER_SATS:,} sats (regtest only)",
                f"- Miner fee: {final['fee_sats']:,} sats",
                f"- Mined height: {final['block_height']}",
                f"- Confirmations observed: {final['confirmations']}",
                f"- Lifecycle: {' → '.join(item['state'] for item in transaction['lifecycle'])}",
                f"- Block evidence COBOL RC: {cobol_result['return_code']}",
                f"- Lifecycle COBOL RC: {lifecycle_result['return_code']}",
                f"- Scenario: {SCENARIOS[scenario_id]['title']} (`{scenario_id}`)",
                f"- Scenario control result: {scenario_control['status']} / RC {scenario_control['return_code']}",
                *(
                    [
                        f"- Descriptor policy: `{transaction['descriptor_policy']['policy_id']}`",
                        f"- Descriptor hash: `{transaction['descriptor_policy']['policy_hash']}`",
                        "- Custody boundary: watch-only; IBTCM holds no policy private keys",
                    ]
                    if transaction.get("descriptor_policy")
                    else []
                ),
                "- MQ delivery: simulated contract only",
                "",
            ]
        ),
        encoding="utf-8",
    )
    events.append(event("TREASURY_REPORT", "COMPLETE", "End-of-run treasury report generated", file=paths.treasury_report.name))
    if progress:
        progress("TREASURY_REPORT", "COMPLETE", "End-of-run treasury report generated")

    paths.report.write_text(build_report(evidence_records), encoding="utf-8")
    events.append(event("REPORT", "COMPLETE", "Deterministic integrity report generated", file=paths.report.name))
    if progress:
        progress("REPORT", "COMPLETE", "Deterministic integrity report generated")
    write_jsonl(paths.events, events)

    state = {
        "generated_at": utc_now(),
        "scenario": SCENARIOS[scenario_id],
        "mode": "LIVE_REGTEST",
        "bitcoin_core": {"network": "regtest", "rpc": RPC_URL, "tip": tip},
        "validation": {"checked": len(evidence_records), "valid": valid_count, "requiring_review": len(evidence_records) - valid_count},
        "integrations": {
            "mq": "SIMULATED_CONTRACT",
            "jes_sdsf": "SIMULATED_OUTPUT",
            "cobol": f"GNUCOBOL_{cobol_result['status']}",
            "cobol_tx": f"GNUCOBOL_{lifecycle_result['status']}",
            "cobol_scenario": scenario_control["status"],
            "ai": "DISABLED",
        },
        "storage_bytes": sum(path.stat().st_size for path in paths.root.rglob("*") if path.is_file()),
                "transaction": {
            "txid": transaction["txid"],
            "amount_sats": TRANSFER_SATS,
            "state": final["state"],
            "confirmations": final["confirmations"],
            "block_height": final["block_height"],
        },
    }
    paths.state.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


class LabJobController:
    """Runs one bounded regtest demonstration at a time.

    The browser can request this predefined job; it cannot submit shell commands,
    paths, JCL, RPC methods, amounts, or other executable input.
    """

    def __init__(
        self,
        paths: LabPaths,
        regtest: LocalRegtest,
        *,
        job_timeout_seconds: int = 60,
        public_mode: bool = False,
    ):
        self.paths = paths
        self.regtest = regtest
        self.job_timeout_seconds = job_timeout_seconds
        self.public_mode = public_mode
        paths.root.mkdir(parents=True, exist_ok=True)
        self._generated = (
            paths.evidence,
            paths.events,
            paths.mq_events,
            paths.spool,
            paths.report,
            paths.state,
            paths.cobol_evidence,
            paths.cobol_report,
            paths.transaction,
            paths.cobol_transaction,
            paths.cobol_transaction_report,
            paths.treasury_report,
            paths.policy_record,
            paths.policy_report,
            paths.negative_lifecycle,
            paths.negative_report,
            paths.descriptor_policy,
            paths.descriptor_policy_record,
            paths.descriptor_policy_report,
        )
        self._clean_outputs()
        self._lock = threading.Lock()
        self._status = "READY"
        self._events: list[dict] = [event("BITCOIN_CORE", "READY", "Private regtest node is ready; job not submitted")]
        self._run_number = 0
        self._scenario_id: str | None = None
        self._error: str | None = None
        self._deadline: float | None = None

    def _clean_outputs(self) -> None:
        for generated in self._generated:
            generated.unlink(missing_ok=True)
        shutil.rmtree(self.paths.root / "negative-control", ignore_errors=True)

    def check_deadline(self) -> None:
        if self._deadline is not None and time.monotonic() > self._deadline:
            raise TimeoutError(f"bounded demonstration exceeded {self.job_timeout_seconds} seconds")

    def progress(self, stage: str, status: str, message: str) -> None:
        self.check_deadline()
        self.emit(stage, status, message)

    def emit(self, stage: str, status: str, message: str) -> None:
        with self._lock:
            self._events.append(event(stage, status, message))

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "status": self._status,
                "run_number": self._run_number,
                "scenario_id": self._scenario_id,
                "events": list(self._events),
                "error": self._error,
                "authoritative": False,
                "mode": "LIVE_LOCAL_REGTEST",
            }

    def scenarios(self) -> list[dict]:
        return list(SCENARIOS.values())

    def start(self, scenario_id: str = "standard-payment") -> tuple[bool, dict]:
        with self._lock:
            if scenario_id not in SCENARIOS:
                snapshot = self.snapshot_unlocked()
                snapshot["error"] = "unknown scenario_id"
                snapshot["allowed_scenarios"] = list(SCENARIOS)
                return False, snapshot
            if self._status == "RUNNING":
                return False, self.snapshot_unlocked()
            self._run_number += 1
            self._clean_outputs()
            self._status = "RUNNING"
            self._scenario_id = scenario_id
            self._deadline = time.monotonic() + self.job_timeout_seconds
            self._error = None
            self._events = [event("JOB", "SUBMITTED", f"IBTCM01 run {self._run_number} submitted", scenario_id=scenario_id)]
            snapshot = self.snapshot_unlocked()
        threading.Thread(target=self._run, name="ibtcm-lab-job", daemon=True).start()
        return True, snapshot

    def snapshot_unlocked(self) -> dict:
        return {
            "status": self._status,
            "run_number": self._run_number,
            "scenario_id": self._scenario_id,
            "events": list(self._events),
            "error": self._error,
            "authoritative": False,
            "mode": "LIVE_LOCAL_REGTEST",
        }

    def _run(self) -> None:
        try:
            self.emit("BITCOIN_CORE", "RUNNING", "Preparing treasury and beneficiary wallets")
            treasury, beneficiary = self.regtest.ensure_wallets_and_funds()
            self.check_deadline()
            if self._scenario_id == "descriptor-policy-monitor":
                policy = self.regtest.build_watch_policy(treasury, beneficiary)
                self.emit("POLICY_MONITOR", "REGISTERED", "Bitcoin Core validated a watch-only Miniscript descriptor")
                transaction = self.regtest.execute_transaction(
                    treasury, beneficiary, self.progress, destination=policy["destination"]
                )
                transaction["descriptor_policy"] = policy
            else:
                transaction = self.regtest.execute_transaction(treasury, beneficiary, self.progress)
            self.check_deadline()
            tip = self.regtest.rpc.call("getblockcount")
            state = build_lab(
                self.paths,
                self.regtest.rpc,
                tip,
                transaction,
                self.progress,
                self._scenario_id or "standard-payment",
                self.check_deadline,
            )
            self.check_deadline()
            self.emit("JOB", "COMPLETE", f"IBTCM01 completed at verified tip {state['bitcoin_core']['tip']}")
            with self._lock:
                self._status = "COMPLETE"
        except Exception as exc:
            error_id = secrets.token_hex(4)
            if self.public_mode:
                traceback.print_exc(file=sys.stderr)
            if isinstance(exc, TimeoutError):
                public_error = "bounded demonstration timed out"
            elif self.public_mode:
                public_error = f"demonstration failed; reference {error_id}"
            else:
                public_error = str(exc)
            self.emit("JOB", "FAILED", public_error)
            with self._lock:
                self._status = "FAILED"
                self._error = public_error
        finally:
            self._deadline = None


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
    public_mode = env_bool("IBTCM_PUBLIC_MODE")
    print("IBTCM1000I STARTING PRIVATE BITCOIN CORE REGTEST")
    regtest.start()
    try:
        regtest.ensure_wallets_and_funds()
        controller = LabJobController(
            paths,
            regtest,
            job_timeout_seconds=int(os.getenv("IBTCM_JOB_TIMEOUT_SECONDS", "60")),
            public_mode=public_mode,
        )
        print("IBTCM1001I NODE=READY JOB=WAITING_FOR_OPERATOR")
        from http.server import ThreadingHTTPServer

        origins = {f"http://127.0.0.1:{args.port}", f"http://localhost:{args.port}"}
        origins.update(filter(None, os.getenv("IBTCM_ALLOWED_ORIGINS", "").split(",")))
        server = ThreadingHTTPServer(
            (args.host, args.port),
            handler_factory(
                args.site,
                paths.evidence,
                paths.root,
                controller,
                allowed_origins=origins,
                session_authority=SessionAuthority.from_environment(
                    ttl_seconds=int(os.getenv("IBTCM_SESSION_TTL_SECONDS", "900"))
                ),
                admission_gate=JobAdmissionGate(
                    cooldown_seconds=int(os.getenv("IBTCM_JOB_COOLDOWN_SECONDS", "5"))
                ),
                public_demo_enabled=env_bool("IBTCM_PUBLIC_DEMO_ENABLED", True),
                trust_proxy=env_bool("IBTCM_TRUST_PROXY"),
                max_artifact_bytes=int(os.getenv("IBTCM_MAX_ARTIFACT_BYTES", "1000000")),
            ),
        )
        print(f"IBTCM1002I DASHBOARD=http://{args.host}:{args.port} ACTION=PRESS_RUN CTRL_C=STOP")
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
