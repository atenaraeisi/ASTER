#!/usr/bin/env python3
"""ASTER T-03: read-only, statevector-based audit of converted static circuits.

Rechecks the original/converted file hashes and terminal measurement maps.
Runs the original circuit and its QASM2 version directly (no transpile or
routing) on |0...0> plus reproducible random input states. Probe agreement
is numerical evidence, not an all-input unitary equivalence proof.

Run with the same modern Qiskit 2.x and qiskit-qasm3-import environment
used by the converter. A separate subprocess and timeout isolate each
circuit; timeout, skipped, and failed cases are always reported.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time
import zipfile

FIELDS = (
    "source", "output", "status", "reason", "qubits", "clbits",
    "source_sha256", "output_sha256", "hashes_match", "measurement_map_match",
    "source_instructions", "output_instructions", "probes_completed",
    "max_infidelity", "max_phase_aligned_amplitude_error", "zero_input_tvd", "max_probe_tvd",
    "max_norm_error", "modern_qiskit", "qasm3_import_version",
    "random_probes_requested", "probe_seed", "atol", "wall_seconds",
)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def under_directory(root: Path, name: str) -> Path:
    rel = PurePosixPath(name.replace("\\", "/"))
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Unsafe relative path in report: {name}")
    root = root.resolve()
    path = (root / Path(*rel.parts)).resolve()
    path.relative_to(root)
    return path

def read_source(root: Path, name: str) -> bytes:
    if root.is_dir():
        return under_directory(root, name).read_bytes()
    if root.is_file() and root.suffix.lower() == ".zip":
        with zipfile.ZipFile(root) as z:
            matches = [i for i in z.infolist() if not i.is_dir() and i.filename == name]
            if len(matches) != 1:
                raise ValueError(f"Expected a unique ZIP member for {name}, got {len(matches)}")
            return z.read(matches[0])
    if root.is_file() and root.suffix.lower() == ".qasm" and root.name == name:
        return root.read_bytes()
    raise ValueError("Source must be the same QASM directory, ZIP, or file used for conversion")

def strip_terminal_readout(circuit):
    """Preserve gate order/operands; remove readout/barriers only for simulation."""
    from qiskit import QuantumCircuit
    from qiskit.circuit import Gate
    if circuit.num_parameters:
        raise ValueError("Unbound circuit parameters")
    unitary = QuantumCircuit(circuit.num_qubits)
    unitary.global_phase = circuit.global_phase
    measurements, barriers = [], []
    measured = False
    for inst in circuit.data:
        op = inst.operation
        q = tuple(circuit.find_bit(b).index for b in inst.qubits)
        c = tuple(circuit.find_bit(b).index for b in inst.clbits)
        if getattr(op, "condition", None) is not None:
            raise ValueError("Conditioned instruction is outside the static contract")
        if op.name == "measure":
            measurements.append((q, c))
            measured = True
        elif op.name == "barrier":
            barriers.append(q)
        elif measured or not isinstance(op, Gate) or c:
            raise ValueError(f"Unsupported dynamic/non-unitary instruction: {op.name}")
        else:
            unitary.append(op, list(q))
    return unitary, measurements, barriers

def state_errors(a, b):
    """Phase-insensitive state comparison, with explicit normalization audit."""
    import numpy as np
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("Invalid or incompatible simulated states")
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if na == 0 or nb == 0:
        raise ValueError("Zero-norm simulated state")
    norm_error = max(abs(na - 1), abs(nb - 1))
    a, b = a / na, b / nb
    overlap = np.vdot(a, b)
    magnitude = min(1.0, float(abs(overlap)))
    phase = overlap / abs(overlap) if abs(overlap) else 1.0 + 0j
    infidelity = max(0.0, 1.0 - magnitude**2)
    amplitude = float(np.max(np.abs(b - phase * a)))
    tvd = float(0.5 * np.sum(np.abs(np.abs(a)**2 - np.abs(b)**2)))
    return infidelity, amplitude, tvd, norm_error

def probe_seed(base_seed: int, digest: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{base_seed}:{digest}".encode()).digest()[:8], "big")

def perform(args, row, result):
    from importlib.metadata import version
    import numpy as np
    import qiskit
    from qiskit import qasm2, qasm3
    from qiskit.quantum_info import Statevector

    result.update(modern_qiskit=qiskit.__version__,
                  qasm3_import_version=version("qiskit-qasm3-import"))
    if qiskit.__version__.split(".")[0] != "2":
        raise RuntimeError(f"Expected modern Qiskit 2.x, got {qiskit.__version__}")
    if row.get("modern_qiskit") and row["modern_qiskit"] != qiskit.__version__:
        raise RuntimeError("Modern Qiskit does not match the conversion-report version")
    if row.get("qasm3_import_version") and row["qasm3_import_version"] != result["qasm3_import_version"]:
        raise RuntimeError("QASM3 importer does not match the conversion-report version")

    raw = read_source(args.source, row["source"])
    converted = under_directory(args.converted, row["output"]).read_bytes()
    source_digest, output_digest = sha256(raw), sha256(converted)
    result.update(source_sha256=source_digest, output_sha256=output_digest)
    same_hashes = (source_digest == row["source_sha256"] and output_digest == row["output_sha256"])
    result["hashes_match"] = same_hashes
    if not same_hashes:
        raise ValueError("Original or converted file SHA-256 differs from the conversion report")

    fmt = row["source_format"]
    if fmt == "QASM3":
        original = qasm3.loads(raw.decode("utf-8-sig"))
    elif fmt == "QASM2":
        original = qasm2.loads(raw.decode("utf-8-sig"), strict=True)
    else:
        raise ValueError(f"Unsupported source format in report: {fmt}")
    output = qasm2.loads(converted.decode("utf-8-sig"), strict=True)

    n = original.num_qubits
    result.update(qubits=n, clbits=original.num_clbits,
                  source_instructions=len(original.data), output_instructions=len(output.data))
    if n != output.num_qubits or original.num_clbits != output.num_clbits:
        raise ValueError("Quantum or classical width changed")
    if row.get("qubits") and n != int(row["qubits"]):
        raise ValueError("Width does not match conversion report")
    if row.get("clbits") and original.num_clbits != int(row["clbits"]):
        raise ValueError("Classical width does not match conversion report")

    left, lm, lb = strip_terminal_readout(original)
    right, rm, rb = strip_terminal_readout(output)
    result["measurement_map_match"] = lm == rm
    if lm != rm or lb != rb:
        raise ValueError("Terminal measurement map or barrier operands changed")

    if n > args.max_qubits:
        result.update(status="SKIPPED_SIZE_LIMIT", reason=f"{n} qubits > {args.max_qubits}")
        return
    if n < 1:
        raise ValueError("Circuit has no qubits")

    seed = probe_seed(args.seed, source_digest)
    result["probe_seed"] = seed
    rng = np.random.default_rng(seed)
    dimension = 2 ** n
    zero = np.zeros(dimension, dtype=np.complex128)
    zero[0] = 1.0
    worst_i = worst_a = worst_norm = worst_tvd = 0.0
    for index in range(args.random_probes + 1):
        if index == 0:
            initial = zero
        else:
            initial = rng.standard_normal(dimension) + 1j * rng.standard_normal(dimension)
            initial /= np.linalg.norm(initial)
        a = Statevector(initial.copy()).evolve(left).data
        b = Statevector(initial.copy()).evolve(right).data
        infidelity, amplitude, tvd, norm_error = state_errors(a, b)
        worst_i = max(worst_i, infidelity)
        worst_a = max(worst_a, amplitude)
        worst_norm = max(worst_norm, norm_error)
        worst_tvd = max(worst_tvd, tvd)
        result.update(probes_completed=index + 1, max_infidelity=worst_i,
                      max_phase_aligned_amplitude_error=worst_a, max_norm_error=worst_norm,
                      max_probe_tvd=worst_tvd)
        if index == 0:
            result["zero_input_tvd"] = tvd
        if max(infidelity, amplitude, tvd, norm_error) > args.atol:
            result.update(status="SEMANTIC_MISMATCH", reason=f"Numerical mismatch on probe {index}")
            return
    result.update(status="PASS_STATEVECTOR_PROBES", reason="All configured numerical probes passed")

def worker(args):
    with args.report.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    row = rows[args._worker]
    result = {"source": row.get("source", ""), "output": row.get("output", ""),
              "status": "FAILED", "random_probes_requested": args.random_probes,
              "atol": args.atol, "probes_completed": 0}
    start = time.monotonic()
    try:
        if row.get("status") != "converted":
            result.update(status="NOT_CONVERTED", reason=row.get("error") or row.get("status", "unknown"))
        else:
            perform(args, row, result)
    except Exception as exc:
        result.update(status="FAILED", reason=f"{type(exc).__name__}: {exc}")
    result["wall_seconds"] = round(time.monotonic() - start, 3)
    print(json.dumps(result, allow_nan=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--converted", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New CSV path; existing files not overwritten")
    parser.add_argument("--random-probes", type=int, default=1)
    parser.add_argument("--max-qubits", type=int, default=12)
    parser.add_argument("--seed", type=int, default=3103)
    parser.add_argument("--atol", type=float, default=1e-7)
    parser.add_argument("--timeout", type=float, default=600, help="Per-circuit wall-clock timeout, seconds")
    parser.add_argument("--_worker", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (args.random_probes < 0 or not 1 <= args.max_qubits <= 16
            or not math.isfinite(args.timeout) or args.timeout <= 0
            or not math.isfinite(args.atol) or args.atol <= 0):
        parser.error("Use nonnegative random probes, max-qubits 1..16 and positive finite timeout/tolerance.")
    if args._worker is not None:
        worker(args)
        return 0
    if not args.source.exists() or not args.converted.is_dir() or not args.report.is_file():
        parser.error("Source, converted directory or conversion report does not exist")
    if args.output.exists():
        parser.error("Output CSV already exists; choose a fresh name")
    with args.report.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"source", "source_format", "status", "output", "source_sha256", "output_sha256"}
        if not required.issubset(reader.fieldnames or []):
            parser.error("Conversion report is missing required columns")
        rows = list(reader)
    if not rows:
        parser.error("Empty conversion report")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    cmd = [sys.executable, str(Path(__file__).resolve()),
           "--source", str(args.source.resolve()), "--converted", str(args.converted.resolve()),
           "--report", str(args.report.resolve()), "--output", str(args.output.resolve()),
           "--random-probes", str(args.random_probes), "--max-qubits", str(args.max_qubits),
           "--seed", str(args.seed), "--atol", str(args.atol), "--timeout", str(args.timeout)]
    with args.output.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        f.flush()
        for i, row in enumerate(rows):
            print(f"[{i+1}/{len(rows)}] {row['source']}", flush=True)
            start = time.monotonic()
            result = {"source": row["source"], "output": row["output"],
                      "random_probes_requested": args.random_probes, "atol": args.atol}
            try:
                p = subprocess.run(cmd + ["--_worker", str(i)], capture_output=True,
                                   text=True, timeout=args.timeout)
                if p.returncode != 0:
                    raise RuntimeError((p.stderr or p.stdout).strip()[-1500:])
                message = json.loads(p.stdout)
                if not isinstance(message, dict) or message.get("source") != row["source"]:
                    raise ValueError("Worker returned unexpected result")
                result.update(message)
            except subprocess.TimeoutExpired:
                result.update(status="TIMEOUT", reason=f"Exceeded {args.timeout:g} seconds")
            except Exception as exc:
                result.update(status="FAILED", reason=f"{type(exc).__name__}: {exc}")
            result.setdefault("wall_seconds", round(time.monotonic() - start, 3))
            writer.writerow(result)
            f.flush()
            status = result["status"]
            counts[status] = counts.get(status, 0) + 1
            print(f"  {status}: {result.get('reason', '')}", flush=True)
    print(json.dumps(counts, sort_keys=True))
    print("Report:", args.output.resolve())
    return 0 if counts.get("PASS_STATEVECTOR_PROBES", 0) == len(rows) else 1

if __name__ == "__main__":
    raise SystemExit(main())
