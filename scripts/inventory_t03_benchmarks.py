import csv
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

DOWNLOADS = Path.home() / "Downloads"

MQT = DOWNLOADS / "results"
QASMBENCH = DOWNLOADS / "QASMBench-master" / "QASMBench-master"

SUPER_RUNS = [
    Path("results/t03_supermarq_raw_v1"),
    Path("results/t03_supermarq_variational_v1"),
]

OUT = Path("results/t03_inventory_v1")

FIELDS = [
    "source",
    "source_version",
    "category",
    "filename",
    "local_path",
    "source_relative_path",
    "family_provisional",
    "qasm_version",
    "num_qubits",
    "size_group",
    "bytes",
    "sha256",
    "generator_parameters",
    "seed",
    "qiskit_version",
    "status",
    "error",
]


def sha256_file(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def read_metadata(path):
    qasm_version = ""
    qubits = 0
    declarations = 0
    in_comment = False

    with path.open("r", encoding="utf-8-sig") as f:
        for line in f:
            parts = re.split(r"(/\*|\*/|//)", line)
            clean = ""

            for part in parts:
                if part == "/*":
                    in_comment = True
                elif part == "*/":
                    in_comment = False
                elif part == "//" and not in_comment:
                    break
                elif not in_comment:
                    clean += part

            header = re.search(
                r"\bOPENQASM\s+(\d+(?:\.\d+)?)\s*;",
                clean
            )

            if header:
                qasm_version = header.group(1)

            qasm2_regs = re.findall(
                r"\bqreg\s+\w+\s*\[\s*(\d+)\s*\]\s*;",
                clean
            )

            qasm3_regs = re.findall(
                r"\bqubit\b\s*(?:\[\s*(\d+)\s*\])?"
                r"\s+\w+\s*;",
                clean
            )

            for size in qasm2_regs:
                qubits += int(size)
                declarations += 1

            for size in qasm3_regs:
                qubits += int(size) if size else 1
                declarations += 1

    return qasm_version, qubits if declarations else None


def size_group(n):
    if n is None:
        return "UNKNOWN"

    if n <= 5:
        return "02-05"

    if n <= 9:
        return "06-09"

    if n <= 20:
        return "10-20"

    if n <= 30:
        return "21-30"

    if n <= 40:
        return "31-40"

    return "41+"


def infer_family(path, source):
    stem = path.stem.lower()

    if source == "MQT Bench":
        return stem.split("_indep_")[0]

    if stem.startswith("random_qaoa"):
        return "qaoa"

    if stem.isdigit():
        return path.parent.name.lower()

    return re.sub(r"_n?\d+$", "", stem)


def inspect(path, source, root, category="", extra=None):
    extra = extra or {}

    row = {
        "source": source,
        "source_version": extra.get("source_version", "UNKNOWN"),
        "category": category,
        "filename": path.name,
        "local_path": str(path.resolve()),
        "source_relative_path": path.relative_to(root).as_posix(),
        "family_provisional": extra.get(
            "family", infer_family(path, source)
        ),
        "generator_parameters": extra.get("parameters", ""),
        "seed": extra.get("seed", ""),
        "qiskit_version": extra.get("qiskit_version", ""),
    }

    try:
        row["bytes"] = path.stat().st_size
        row["sha256"] = sha256_file(path)

        qasm_version, n = read_metadata(path)

        row.update({
            "qasm_version": qasm_version,
            "num_qubits": n,
            "size_group": size_group(n),
            "status": "INVENTORIED",
            "error": "",
        })

        if not qasm_version or n is None:
            row["status"] = "METADATA_REVIEW"

        expected = extra.get("sha256")

        if expected and expected.lower() != row["sha256"]:
            row["status"] = "HASH_MISMATCH"
            row["error"] = "Hash differs from generation report"

        expected_n = extra.get("num_qubits")

        if expected_n and n != int(expected_n):
            row["status"] = "METADATA_REVIEW"
            row["error"] = "Width differs from generation report"

    except Exception as exc:
        row["status"] = "READ_FAILED"
        row["error"] = f"{type(exc).__name__}: {exc}"

    return row


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


for root in [MQT, QASMBENCH, *SUPER_RUNS]:
    if not root.is_dir():
        raise FileNotFoundError(root)

OUT.mkdir(parents=True, exist_ok=False)

rows = []
excluded = []

# MQT Bench: original downloaded files
for path in sorted(MQT.rglob("*.qasm")):
    rows.append(inspect(path, "MQT Bench", MQT))

# QASMBench: raw candidates and excluded variants
for category in ["small", "medium", "large"]:
    for path in sorted((QASMBENCH / category).rglob("*.qasm")):
        if path.name.lower().endswith("_transpiled.qasm"):
            excluded.append({
                "source": "QASMBench",
                "relative_path": path.relative_to(
                    QASMBENCH
                ).as_posix(),
                "reason": "Filename indicates transpiled variant",
            })
            continue

        rows.append(
            inspect(path, "QASMBench", QASMBENCH, category)
        )

# SupermarQ: use generation reports
generation_failures = []

for run in SUPER_RUNS:
    with (run / "generation_report.csv").open(
        encoding="utf-8-sig"
    ) as f:
        for item in csv.DictReader(f):
            if item["status"] != "GENERATED":
                generation_failures.append({
                    "run": run.name,
                    "benchmark_id": item["benchmark_id"],
                    "status": item["status"],
                    "error": item.get("error", ""),
                })
                continue

            path = run / item["relative_path"]

            rows.append(
                inspect(path, "SupermarQ", run, run.name, item)
            )

# Exact byte duplicate candidates
groups = defaultdict(list)

for row in rows:
    if row.get("sha256"):
        groups[row["sha256"]].append(row)

duplicates = []

for digest, group in groups.items():
    if len(group) > 1:
        for row in group:
            duplicates.append({
                "sha256": digest,
                "source": row["source"],
                "local_path": row["local_path"],
                "group_size": len(group),
            })

write_csv(OUT / "inventory.csv", rows, FIELDS)

write_csv(
    OUT / "transpiled_exclusions.csv",
    excluded,
    ["source", "relative_path", "reason"]
)

write_csv(
    OUT / "exact_duplicates.csv",
    duplicates,
    ["sha256", "source", "local_path", "group_size"]
)

write_csv(
    OUT / "generation_failures.csv",
    generation_failures,
    ["run", "benchmark_id", "status", "error"]
)

print("\nSources:", dict(Counter(r["source"] for r in rows)))
print("Status:", dict(Counter(r["status"] for r in rows)))
print("Size groups:", dict(Counter(r.get("size_group") for r in rows)))
print("Raw candidates:", len(rows))
print("Excluded transpiled variants:", len(excluded))
print("Duplicate groups:", sum(len(g) > 1 for g in groups.values()))
print("Generation failures:", len(generation_failures))
print("Output:", OUT.resolve())