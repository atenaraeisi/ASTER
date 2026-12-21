"""ASTER T-03: predetermined MQT Bench extension, no repair or routing.

Run from repository root with MQT Bench 2.4.0 and Qiskit 2.6.3.
Each generation attempt runs in an isolated Python subprocess.
Output is a new collection directory; the v1 dataset stays untouched.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata as md
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback
from collections import Counter

FAMILIES = (
    "qft", "qpeinexact", "ae", "qnn", "vqe_su2", "qaoa",
    "randomcircuit", "cdkm_ripple_carry_adder",
)
SIZES = (12, 16, 20, 24, 28, 32)
SEED = 20261221
EXPECTED = {"mqt.bench": "2.4.0", "qiskit": "2.6.3"}
FIELDS = (
    "benchmark_id", "source", "source_version", "qiskit_version",
    "family_provisional", "requested_size", "num_qubits", "size_match",
    "num_clbits", "level", "opt_level", "compiler", "seed",
    "generator_parameters", "qasm_version", "relative_path", "bytes",
    "sha256", "instruction_count", "two_qubit_instruction_count",
    "logical_depth", "num_parameters", "generation_seconds", "status",
    "error", "log_path",
)

def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def jobs():
    for family in FAMILIES:
        for size in SIZES:
            options = {"seed": SEED}
            if family == "cdkm_ripple_carry_adder":
                options["kind"] = "full"
            yield {
                "benchmark_id": f"mqt_v2_{family}_indep_opt0_n{size}",
                "source": "MQT Bench",
                "family_provisional": family,
                "requested_size": size,
                "level": "INDEP",
                "opt_level": 0,
                "compiler": "qiskit",
                "seed": SEED,
                "generator_parameters": json.dumps(
                    {"benchmark": family, "circuit_size": size, "level": "INDEP",
                     "opt_level": 0, "compiler": "qiskit",
                     "random_parameters": True, **options}, sort_keys=True),
            }

def worker(job, stage):
    from mqt.bench import BenchmarkLevel, get_benchmark
    from qiskit import qasm3

    options = json.loads(job["generator_parameters"])
    options.pop("level")
    qc = get_benchmark(level=BenchmarkLevel.INDEP, **options)
    raw = qasm3.dumps(qc).encode("utf-8")
    if not raw.lstrip().startswith(b"OPENQASM 3"):
        raise ValueError("Unexpected QASM3 exporter header")
    (stage / "circuit.qasm").write_bytes(raw)
    write_json(stage / "metadata.json", {
        "num_qubits": qc.num_qubits,
        "size_match": qc.num_qubits == job["requested_size"],
        "num_clbits": qc.num_clbits,
        "qasm_version": "3",
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "instruction_count": len(qc.data),
        "two_qubit_instruction_count": sum(
            len(i.qubits) == 2 and i.operation.name != "barrier" for i in qc.data),
        "logical_depth": qc.depth(),
        "num_parameters": qc.num_parameters,
    })

def save_report(output, rows):
    tmp = output / "generation_report.tmp"
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(output / "generation_report.csv")

def as_bytes(value):
    return value.encode("utf-8", errors="replace") if isinstance(value, str) else (value or b"")

def run_one(job, output, versions, timeout):
    row = {**job, "source_version": versions["mqt.bench"],
           "qiskit_version": versions["qiskit"]}
    started = time.monotonic()
    name = job["benchmark_id"]
    log = output / "logs" / f"{name}.log"
    row["log_path"] = log.relative_to(output).as_posix()
    stdout = stderr = b""
    try:
        with tempfile.TemporaryDirectory(prefix="t03-mqt-") as d:
            stage = Path(d)
            write_json(stage / "job.json", job)
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker", str(stage)],
                capture_output=True, timeout=timeout, check=False,
            )
            stdout, stderr = proc.stdout, proc.stderr
            if proc.returncode:
                raise RuntimeError(f"Worker exit {proc.returncode}: "
                                   + stderr.decode("utf-8", errors="replace")[-1500:])
            meta = json.loads((stage / "metadata.json").read_text(encoding="utf-8"))
            data = (stage / "circuit.qasm").read_bytes()
            if hashlib.sha256(data).hexdigest() != meta["sha256"] or len(data) != meta["bytes"]:
                raise RuntimeError("Worker output verification failed")
            target = output / "raw" / job["family_provisional"] / f"{name}.qasm"
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
            if hashlib.sha256(target.read_bytes()).hexdigest() != meta["sha256"]:
                raise RuntimeError("Copied output verification failed")
            row.update(meta)
            row.update(relative_path=target.relative_to(output).as_posix(),
                       status="GENERATED", error="")
    except subprocess.TimeoutExpired as e:
        stdout, stderr = as_bytes(e.stdout), as_bytes(e.stderr)
        row.update(status="TIMEOUT", error=f"Exceeded {timeout}s generation timeout")
    except Exception as e:
        row.update(status="FAILED", error=str(e))
        stderr = as_bytes(stderr) + b"\n" + as_bytes(traceback.format_exc())
    log.write_bytes(b"STDOUT\n" + as_bytes(stdout) + b"\nSTDERR\n" + as_bytes(stderr))
    row["generation_seconds"] = round(time.monotonic() - started, 3)
    return row

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/t03_mqt_extension_v1"))
    parser.add_argument("--timeout", type=int, default=120, help="seconds per generation attempt")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker is not None:
        worker(json.loads((args.worker / "job.json").read_text(encoding="utf-8")), args.worker)
        return
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    versions = {k: md.version(k) for k in EXPECTED}
    if versions != EXPECTED:
        raise SystemExit(f"Unexpected versions: {versions}; expected {EXPECTED}")
    output = args.output.resolve()
    # Never overwrite existing evidence or the v1 dataset.
    output.mkdir(parents=True, exist_ok=False)
    (output / "logs").mkdir()
    (output / "raw").mkdir()
    plan = list(jobs())
    write_json(output / "generation_plan.json", {
        "purpose": "Predetermined MQT Bench expansion, independent of ASTER outcomes",
        "timeout_seconds": args.timeout, "expected_attempts": len(plan), "jobs": plan,
    })
    write_json(output / "environment.json", {
        "python": sys.version, "platform": platform.platform(),
        "versions": versions, "source_url": "https://github.com/cda-tum/mqt-bench",
        "docs_url": "https://mqt.readthedocs.io/projects/bench/stable/",
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    })
    req = subprocess.check_output([sys.executable, "-m", "pip", "freeze"])
    (output / "requirements.txt").write_bytes(req)
    rows = []
    save_report(output, rows)
    for idx, job in enumerate(plan, 1):
        print(f"[{idx}/{len(plan)}] {job['benchmark_id']} ...", flush=True)
        row = run_one(job, output, versions, args.timeout)
        rows.append(row)
        save_report(output, rows)
        print(f"  {row['status']}: qubits={row.get('num_qubits', '-')}; "
              f"seconds={row['generation_seconds']}", flush=True)
    by_status = dict(Counter(r["status"] for r in rows))
    successful = [r for r in rows if r["status"] == "GENERATED"]
    write_json(output / "summary.json", {
        "planned": len(plan), "attempted": len(rows), "statuses": by_status,
        "size_mismatches": [r["benchmark_id"] for r in successful if not r["size_match"]],
        "families_generated": dict(Counter(r["family_provisional"] for r in successful)),
        "actual_qubits_generated": dict(Counter(r["num_qubits"] for r in successful)),
        "repair_eligibility": "NOT_TESTED",
    })
    print("Statuses:", by_status)
    print("Report:", output / "generation_report.csv")

if __name__ == "__main__":
    main()
