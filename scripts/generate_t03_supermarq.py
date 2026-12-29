import csv
import hashlib
import json
import time
from pathlib import Path
from importlib.metadata import version

from qiskit import qasm3
from supermarq.benchmarks.ghz import GHZ
from supermarq.benchmarks.hamiltonian_simulation import HamiltonianSimulation

OUT = Path("results/t03_supermarq_raw_v1")
RAW = OUT / "raw"

RAW.mkdir(parents=True, exist_ok=False)

SIZES = [10, 15, 20, 25, 30, 35]
METHODS = ["ladder", "star", "logdepth"]

jobs = []

for n in SIZES:
    for method in METHODS:
        jobs.append({
            "family": "ghz",
            "variant": method,
            "num_qubits": n,
            "parameters": {
                "num_qubits": n,
                "method": method,
            },
        })

    jobs.append({
        "family": "hamiltonian_simulation",
        "variant": "tfim",
        "num_qubits": n,
        "parameters": {
            "num_qubits": n,
            "time_step": 1,
            "total_time": 3,
        },
    })

fields = [
    "benchmark_id",
    "source",
    "source_version",
    "qiskit_version",
    "family",
    "variant",
    "num_qubits",
    "parameters",
    "qasm_version",
    "relative_path",
    "sha256",
    "bytes",
    "instruction_count",
    "generation_seconds",
    "status",
    "error",
]

report = OUT / "generation_report.csv"

with report.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for i, job in enumerate(jobs, 1):
        n = job["num_qubits"]

        benchmark_id = (
            f"supermarq_{job['family']}"
            f"_{job['variant']}_n{n}"
        )

        row = {
            "benchmark_id": benchmark_id,
            "source": "SupermarQ",
            "source_version": version("supermarq"),
            "qiskit_version": version("qiskit"),
            "family": job["family"],
            "variant": job["variant"],
            "num_qubits": n,
            "parameters": json.dumps(job["parameters"]),
            "qasm_version": "3.0",
        }

        start = time.perf_counter()

        try:
            if job["family"] == "ghz":
                benchmark = GHZ(**job["parameters"])
            else:
                benchmark = HamiltonianSimulation(
                    **job["parameters"]
                )

            circuit = benchmark.qiskit_circuit()

            if circuit.num_qubits != n:
                raise ValueError("Unexpected circuit width")

            data = qasm3.dumps(circuit).encode("utf-8")

            path = RAW / f"{benchmark_id}.qasm"
            path.write_bytes(data)

            row.update({
                "relative_path": path.relative_to(OUT).as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "instruction_count": len(circuit.data),
                "status": "GENERATED",
                "error": "",
            })

        except Exception as exc:
            row.update({
                "status": "FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            })

        row["generation_seconds"] = round(
            time.perf_counter() - start, 6
        )

        writer.writerow(row)
        f.flush()

        print(
            f"[{i}/{len(jobs)}] "
            f"{benchmark_id}: {row['status']}"
        )

print(f"\nReport: {report.resolve()}")