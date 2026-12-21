import csv
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from importlib.metadata import version

OUT = Path("results/t03_supermarq_variational_v1")
SEED = 20261221
TIMEOUT = 180
SIZES = [8, 10]
FAMILIES = ["qaoa", "vqe"]

FIELDS = [
    "benchmark_id", "source", "source_version",
    "qiskit_version", "family", "variant",
    "num_qubits", "parameters", "seed",
    "qasm_version", "relative_path", "sha256",
    "bytes", "instruction_count", "generation_seconds",
    "status", "error"
]


def base_row(family, n):
    params = {"num_qubits": n}

    if family == "vqe":
        params["num_layers"] = 1

    return {
        "benchmark_id": f"supermarq_{family}_n{n}",
        "source": "SupermarQ",
        "source_version": version("supermarq"),
        "qiskit_version": version("qiskit"),
        "family": family,
        "num_qubits": n,
        "parameters": json.dumps(params),
        "seed": SEED,
        "qasm_version": "3.0",
    }


def worker(family, n, stage):
    import numpy as np
    from qiskit import qasm3

    random.seed(SEED)
    np.random.seed(SEED)

    if family == "qaoa":
        from supermarq.benchmarks.qaoa_vanilla_proxy import (
            QAOAVanillaProxy
        )

        benchmark = QAOAVanillaProxy(n)
        variants = ["vanilla"]

    else:
        from supermarq.benchmarks.vqe_proxy import VQEProxy

        benchmark = VQEProxy(n, num_layers=1)
        variants = ["z_basis", "x_basis"]

    circuits = benchmark.qiskit_circuit()

    if not isinstance(circuits, (list, tuple)):
        circuits = [circuits]

    if len(circuits) != len(variants):
        raise ValueError("Unexpected circuit count")

    rows = []

    for variant, circuit in zip(variants, circuits):
        if circuit.num_qubits != n:
            raise ValueError("Unexpected circuit width")

        bid = f"supermarq_{family}_{variant}_n{n}"
        data = qasm3.dumps(circuit).encode("utf-8")
        filename = f"{bid}.qasm"

        (stage / filename).write_bytes(data)

        row = base_row(family, n)

        row.update({
            "benchmark_id": bid,
            "variant": variant,
            "relative_path": f"raw/{filename}",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "instruction_count": len(circuit.data),
            "status": "GENERATED",
            "error": "",
        })

        rows.append(row)

    (stage / "rows.json").write_text(
        json.dumps(rows), encoding="utf-8"
    )


def main():
    raw = OUT / "raw"
    raw.mkdir(parents=True, exist_ok=False)

    env = os.environ.copy()
    env["PYTHONHASHSEED"] = "0"

    report = OUT / "generation_report.csv"

    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()

        for family in FAMILIES:
            for n in SIZES:
                start = time.perf_counter()
                row = base_row(family, n)

                print(f"Generating {family}, n={n} ...", flush=True)

                try:
                    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
                        stage = Path(tmp).resolve()

                        result = subprocess.run(
                            [
                                sys.executable,
                                str(Path(__file__).resolve()),
                                "--worker",
                                family,
                                str(n),
                                str(stage),
                            ],
                            env=env,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            timeout=TIMEOUT,
                        )

                        if result.returncode != 0:
                            raise RuntimeError(
                                result.stderr[-2000:] or
                                result.stdout[-2000:]
                            )

                        rows = json.loads(
                            (stage / "rows.json").read_text(
                                encoding="utf-8"
                            )
                        )

                        for item in rows:
                            filename = Path(
                                item["relative_path"]
                            ).name

                            shutil.copy2(
                                stage / filename,
                                raw / filename
                            )

                except subprocess.TimeoutExpired:
                    row.update({
                        "status": "TIMEOUT",
                        "error": f"Exceeded {TIMEOUT} seconds",
                    })
                    rows = [row]

                except Exception as exc:
                    row.update({
                        "status": "FAILED",
                        "error": f"{type(exc).__name__}: {exc}",
                    })
                    rows = [row]

                elapsed = round(
                    time.perf_counter() - start, 6
                )

                for item in rows:
                    item["generation_seconds"] = elapsed
                    writer.writerow(item)

                    print(
                        item["benchmark_id"],
                        item["status"],
                        flush=True,
                    )

                f.flush()

    print(f"Report: {report.resolve()}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(
            sys.argv[2],
            int(sys.argv[3]),
            Path(sys.argv[4]),
        )
    else:
        main()