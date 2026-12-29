from pathlib import Path
import tarfile
import hashlib
import subprocess
import csv
import json
import os
from collections import Counter

repo = Path.home() / "Downloads" / "GRCS"
archives = repo / "inst" / "rectangular" / "cz_v2"
out = Path("results/t03_reference_grcs_v1")

if out.exists():
    raise SystemExit("Output already exists; preserve the previous run.")

(out / "original").mkdir(parents=True)
(out / "raw").mkdir()

commit = subprocess.check_output(
    ["git", "-C", str(repo), "rev-parse", "HEAD"],
    text=True
).strip()

def sha(data):
    return hashlib.sha256(data).hexdigest()

gate_map = {
    "h": "h",
    "x_1_2": "rx(pi/2)",
    "y_1_2": "ry(pi/2)",
    "t": "t",
    "cz": "cz",
}

rows = []

for grid, expected_n in [("4x4", 16), ("5x6", 30)]:
    archive = archives / f"{grid}.tar.gz"
    archive_hash = sha(archive.read_bytes())

    with tarfile.open(archive, "r:gz") as tar:
        for maxcycle in (11, 12, 15):
            for instance in (0, 1):
                name = f"inst_{grid}_{maxcycle}_{instance}.txt"
                member = f"{grid}/{name}"
                bid = f"ref_grcs_{grid}_c{maxcycle}_i{instance}"

                row = {
                    "benchmark_id": bid,
                    "grid": grid,
                    "maxcycle": maxcycle,
                    "instance": instance,
                    "source_commit": commit,
                    "archive_sha256": archive_hash,
                    "source_member": member,
                    "status": "FAILED",
                }

                try:
                    raw = tar.extractfile(member).read()
                    (out / "original" / name).write_bytes(raw)
                    row["source_sha256"] = sha(raw)

                    lines = [
                        x.strip() for x in raw.decode().splitlines()
                        if x.strip()
                    ]

                    n = int(lines[0])
                    if n != expected_n:
                        raise ValueError("Unexpected qubit count")

                    qasm = [
                        "OPENQASM 3.0;",
                        'include "stdgates.inc";',
                        f"bit[{n}] c;",
                        f"qubit[{n}] q;",
                    ]

                    counts = Counter()
                    cycles = []
                    used = set()
                    occupied = set()
                    previous_cycle = -1

                    for line in lines[1:]:
                        parts = line.split()
                        cycle = int(parts[0])
                        gate = parts[1]
                        qs = list(map(int, parts[2:]))

                        if gate not in gate_map:
                            raise ValueError(f"Unknown gate: {gate}")

                        if len(qs) != (2 if gate == "cz" else 1):
                            raise ValueError("Invalid gate arity")

                        if any(q < 0 or q >= n for q in qs):
                            raise ValueError("Invalid qubit index")

                        if cycle < previous_cycle:
                            raise ValueError("Invalid cycle order")

                        if cycle != previous_cycle:
                            occupied.clear()

                        if len(set(qs)) != len(qs) or occupied.intersection(qs):
                            raise ValueError("Overlapping gates in cycle")

                        occupied.update(qs)
                        previous_cycle = cycle
                        cycles.append(cycle)
                        used.update(qs)
                        counts[gate] += 1

                        operands = ", ".join(f"q[{q}]" for q in qs)
                        qasm.append(f"{gate_map[gate]} {operands};")

                    if not cycles or min(cycles) != 0 or max(cycles) != maxcycle:
                        raise ValueError("Unexpected cycle range")

                    for q in range(n):
                        qasm.append(f"c[{q}] = measure q[{q}];")

                    data = ("\n".join(qasm) + "\n").encode()
                    dest = out / "raw" / f"{bid}.qasm"
                    dest.write_bytes(data)

                    row.update(
                        num_qubits=n,
                        active_qubits=len(used),
                        source_gate_count=sum(counts.values()),
                        two_qubit_gates=counts["cz"],
                        measurement_count=n,
                        instruction_count=sum(counts.values()) + n,
                        gate_counts=json.dumps(dict(counts), sort_keys=True),
                        output_file=dest.name,
                        output_sha256=sha(data),
                        measurement_policy="added_terminal_readout",
                        status="GENERATED",
                    )

                except Exception as exc:
                    row["error"] = str(exc)

                rows.append(row)
                print(bid, row["status"], row.get("error", ""))

fields = list(dict.fromkeys(k for r in rows for k in r))

with (out / "generation_report.csv").open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print("Statuses:", dict(Counter(r["status"] for r in rows)))
print("Source commit:", commit)

if any(r["status"] != "GENERATED" for r in rows):
    raise SystemExit(1)
