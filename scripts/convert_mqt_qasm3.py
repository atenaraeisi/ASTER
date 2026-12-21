#!/usr/bin/env python3
"""ASTER T-03: convert static, unmapped QASM3 (or strict QASM2) to portable QASM2.

Run with Qiskit >=2,<3 and qiskit-qasm3-import; pass a separate Python
interpreter with Qiskit exactly 0.45.3 for mandatory legacy validation.
Only accepted circuits are written to the output directory. Original files
are never modified. See docs/EXTERNAL_BENCHMARKS_README.md.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile


# Original OpenQASM 2 qelib1.inc gate set (not Qiskit's legacy extensions).
# Preserve these gates when possible and lower only unsupported gates.
PORTABLE_BASIS = (
    "id", "x", "y", "z", "h", "s", "sdg", "t", "tdg",
    "rx", "ry", "rz", "u1", "u2", "u3",
    "cx", "cy", "cz", "ch", "ccx", "crz", "cu1", "cu3",
)
# Explicit QASM2 definitions for common gates missing from the original qelib1.
# Retain the high-level gate (especially 2q gates) rather than inflate counts.
# Each definition is checked against the actual source and both loaders.
EXPLICIT_GATES = {
    "p": "gate p(theta) a { u1(theta) a; }",
    "u": "gate u(theta,phi,lam) a { u3(theta,phi,lam) a; }",
    "sx": "gate sx a { rx(pi/2) a; }",
    "sxdg": "gate sxdg a { rx(-pi/2) a; }",
    "cp": "gate cp(theta) a,b { cu1(theta) a,b; }",
    "swap": "gate swap a,b { cx a,b; cx b,a; cx a,b; }",
    "crx": "gate crx(theta) a,b { cu3(theta,-pi/2,pi/2) a,b; }",
    "cry": "gate cry(theta) a,b { cu3(theta,0,0) a,b; }",
    "rzz": "gate rzz(theta) a,b { cx a,b; rz(theta) b; cx a,b; }",
    "rxx": "gate rxx(theta) a,b { h a; h b; cx a,b; rz(theta) b; cx a,b; h a; h b; }",
    # Do NOT preserve ryy: Qiskit 0.45.3's compatibility loader was
    # observed to return a p operation for it. Lower it and validate instead.
    "cswap": "gate cswap a,b,c { cx b,c; ccx a,c,b; cx b,c; }",
}
LOCAL_EQUIV_LIMIT = 6
ATOL = 1e-10
RTOL = 1e-9
FIELDS = (
    "source", "source_format", "status", "stage", "error", "output",
    "source_sha256", "output_sha256", "qubits", "clbits",
    "source_instructions", "instructions", "source_2q_gates", "num_2q_gates",
    "source_measurements", "measurements", "source_gate_counts", "gate_counts",
    "lowered_gates", "large_gate_decompositions_unchecked",
    "small_circuit_equivalence", "modern_qiskit", "qasm3_import_version",
    "modern_parse", "legacy_qiskit", "legacy_parse",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def number(value):
    """Finite real, bound gate parameter; never silently drop parameters."""
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite gate parameter: {value}")
    return result


def signature(circuit):
    """Ordered operation, operand and parameter record, independent of names of registers."""
    return {
        "qubits": circuit.num_qubits,
        "clbits": circuit.num_clbits,
        "operations": [
            [
                inst.operation.name,
                [circuit.find_bit(q).index for q in inst.qubits],
                [circuit.find_bit(c).index for c in inst.clbits],
                [number(p) for p in inst.operation.params],
            ]
            for inst in circuit.data
        ],
    }


def compare_signatures(expected, actual):
    for key in ("qubits", "clbits"):
        if expected[key] != actual[key]:
            raise ValueError(f"Roundtrip changed {key}: {expected[key]} -> {actual[key]}")
    if len(expected["operations"]) != len(actual["operations"]):
        raise ValueError("Roundtrip changed instruction count")
    for index, (left, right) in enumerate(zip(expected["operations"], actual["operations"])):
        if left[:3] != right[:3] or len(left[3]) != len(right[3]):
            raise ValueError(f"Roundtrip changed operation or operands at instruction {index}")
        if not all(math.isclose(a, b, abs_tol=ATOL, rel_tol=RTOL)
                   for a, b in zip(left[3], right[3])):
            raise ValueError(f"Roundtrip changed parameters at instruction {index}")


def assert_roundtrip(expected, actual):
    """Check structure and each portable gate's unitary up to a global phase."""
    from qiskit.quantum_info import Operator

    compare_signatures(signature(expected), signature(actual))
    for index, (a, b) in enumerate(zip(expected.data, actual.data)):
        if a.operation.name in ("measure", "barrier"):
            continue
        if a.operation.num_qubits > 3:
            raise ValueError("Non-portable gate in serialized circuit")
        if not Operator(a.operation).equiv(Operator(b.operation), atol=ATOL, rtol=RTOL):
            raise ValueError(f"Roundtrip changed local gate semantics at instruction {index}")


def check_static(circuit):
    """Apply the existing ASTER external-input contract; do not strip unsupported ops."""
    from qiskit.circuit import Gate

    if circuit.num_parameters:
        raise ValueError("Unbound circuit parameters")
    measured = False
    for inst in circuit.data:
        op = inst.operation
        if getattr(op, "condition", None) is not None:
            raise ValueError("Classically conditioned operation is unsupported")
        if op.name == "measure":
            measured = True
        elif op.name == "barrier":
            continue
        elif not isinstance(op, Gate) or inst.clbits:
            raise ValueError(f"Unsupported non-unitary/dynamic input operation: {op.name}")
        elif measured:
            raise ValueError("Mid-circuit measurement is unsupported by ASTER's static input contract")
        else:
            for param in op.params:
                number(param)
    if not circuit.num_qubits:
        raise ValueError("Circuit has no qubits")


def measurement_map(circuit):
    return [(tuple(circuit.find_bit(q).index for q in inst.qubits),
             tuple(circuit.find_bit(c).index for c in inst.clbits))
            for inst in circuit.data if inst.operation.name == "measure"]


def barrier_map(circuit):
    return [tuple(circuit.find_bit(q).index for q in inst.qubits)
            for inst in circuit.data if inst.operation.name == "barrier"]


def serialize_portably(circuit):
    """Use Qiskit's exporter plus explicit definitions of missing qelib1 gates."""
    from qiskit import qasm2

    text = qasm2.dumps(circuit).rstrip() + "\n"
    used = circuit.count_ops()
    definitions = [
        definition for name, definition in EXPLICIT_GATES.items()
        if name in used and not re.search(r"(?m)^\s*gate\s+" + re.escape(name) + r"\b", text)
    ]
    if definitions:
        anchor = 'include "qelib1.inc";'
        if anchor not in text:
            raise ValueError("Exporter did not emit the expected qelib1 include")
        text = text.replace(anchor, anchor + "\n" + "\n".join(definitions), 1)
    return text


def portable_circuit(source):
    """Preserve declared standard gates; lower other gates individually without routing."""
    from qiskit import QuantumCircuit, transpile
    from qiskit.circuit.library.standard_gates import get_standard_gate_name_mapping
    from qiskit.quantum_info import Operator

    standard = get_standard_gate_name_mapping()
    result = source.copy_empty_like()
    # Standalone circuit global phase cannot be stored in QASM2 and does not
    # affect its measured distribution; phases inside controlled gates matter.
    result.global_phase = 0
    lowered = Counter()
    unchecked = Counter()
    for inst in source.data:
        op = inst.operation
        if op.name in ("measure", "barrier"):
            result.append(op, inst.qubits, inst.clbits)
            continue
        # For a custom QASM3 definition named like a standard gate (e.g. rzz),
        # use the standard gate only after checking its actual unitary.
        if op.name in PORTABLE_BASIS or op.name in EXPLICIT_GATES:
            template = standard[op.name]
            if op.base_class is template.base_class:
                result.append(op, inst.qubits)
                continue
            if (op.num_qubits == template.num_qubits
                    and len(op.params) == len(template.params)):
                candidate = template.base_class(*[number(p) for p in op.params])
                if Operator(op).equiv(Operator(candidate), atol=ATOL, rtol=RTOL):
                    result.append(candidate, inst.qubits)
                    continue
        lowered[op.name] += 1
        local = QuantumCircuit(op.num_qubits)
        local.append(op, list(range(op.num_qubits)))
        # No coupling_map or target, no layout, no routing; level 0 only.
        # Decomposing each gate separately preserves source instruction order
        # and avoids optimizing gates across source instruction boundaries.
        # A custom operation may deliberately share a qelib1 name but have
        # different semantics; expand its definition before translation.
        to_translate = (local.decompose(gates_to_decompose=[op.name])
                        if op.name in PORTABLE_BASIS else local)
        decomposed = transpile(to_translate, basis_gates=list(PORTABLE_BASIS),
                               optimization_level=0, seed_transpiler=0)
        if decomposed.num_qubits != op.num_qubits or decomposed.num_clbits:
            raise ValueError(f"Gate lowering changed local width: {op.name}")
        if op.num_qubits <= LOCAL_EQUIV_LIMIT:
            if not Operator(local).equiv(Operator(decomposed), atol=ATOL, rtol=RTOL):
                raise ValueError(f"Gate lowering changed semantics: {op.name}")
        else:
            unchecked[op.name] += 1
        for item in decomposed.data:
            child = item.operation
            if (child.name not in PORTABLE_BASIS
                    or child.base_class is not standard[child.name].base_class):
                raise ValueError(f"Non-portable gate after lowering: {child.name}")
            mapped = [inst.qubits[decomposed.find_bit(q).index] for q in item.qubits]
            result.append(child, mapped)
    if (source.num_qubits, source.num_clbits) != (result.num_qubits, result.num_clbits):
        raise ValueError("Gate lowering changed declared widths")
    if measurement_map(source) != measurement_map(result):
        raise ValueError("Gate lowering changed measurements")
    if barrier_map(source) != barrier_map(result):
        raise ValueError("Gate lowering changed barriers")
    check_static(result)
    return result, lowered, unchecked


def validate_small_circuit(source, output):
    """Full unitary comparison before terminal readout, for bounded small inputs."""
    from qiskit.quantum_info import Operator

    if source.num_qubits > LOCAL_EQUIV_LIMIT:
        return "not_run_size_limit"
    left = source.remove_final_measurements(inplace=False)
    right = output.remove_final_measurements(inplace=False)
    # A barrier is not a physical operation; explicitly ignore leftover barriers
    # for the unitary check only. They are preserved and checked in the output.
    for circuit in (left, right):
        circuit.data = [inst for inst in circuit.data if inst.operation.name != "barrier"]
    if not Operator(left).equiv(Operator(right), atol=ATOL, rtol=RTOL):
        raise ValueError("Small-circuit unitary equivalence check failed")
    return "passed_up_to_global_phase"


def detect_format(text):
    # Only detect the header here. Qiskit, not regex replacements, parses the program.
    match = re.match(r"\s*(?:(?://[^\n]*\n|/\*.*?\*/)\s*)*OPENQASM\s+([0-9.]+)\s*;",
                     text, flags=re.DOTALL)
    if not match:
        raise ValueError("Missing or invalid OPENQASM header")
    version = match.group(1)
    if version == "2.0":
        return "QASM2"
    if version in ("3", "3.0"):
        return "QASM3"
    raise ValueError(f"Unsupported OPENQASM version: {version}")


def source_entries(path):
    if path.is_file() and path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = sorted(
                (m for m in archive.infolist()
                 if not m.is_dir() and m.filename.lower().endswith(".qasm")),
                key=lambda m: (m.filename, m.header_offset),
            )
            for member in members:
                # Read only; never extract the archive to the filesystem.
                yield member.filename, lambda member=member: archive.read(member)
    elif path.is_file() and path.suffix.lower() == ".qasm":
        yield path.name, path.read_bytes
    elif path.is_dir():
        for item in sorted(path.rglob("*"), key=lambda p: p.as_posix()):
            if item.is_file() and item.suffix.lower() == ".qasm":
                yield item.relative_to(path).as_posix(), item.read_bytes
    else:
        raise ValueError("Input must be a QASM file, ZIP archive or directory")


def legacy_worker(path):
    """Executed only by the separate Qiskit 0.45.3 interpreter."""
    import qiskit
    from qiskit import QuantumCircuit, qasm2

    if qiskit.__version__ != "0.45.3":
        raise RuntimeError(f"Expected Qiskit 0.45.3, got {qiskit.__version__}")
    if path is None:
        print(json.dumps({"qiskit": qiskit.__version__}))
        return
    strict = qasm2.load(str(path), strict=True)
    parsed = QuantumCircuit.from_qasm_file(str(path))  # ASTER legacy loader
    assert_roundtrip(strict, parsed)
    print(json.dumps({"qiskit": qiskit.__version__, "signature": signature(parsed)}))


def call_legacy(python, timeout, path=None):
    cmd = [python, str(Path(__file__).resolve()), "--_legacy-worker"]
    if path is not None:
        cmd.append(str(path))
    process = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if process.returncode:
        raise RuntimeError("Legacy validation failed: " +
                           (process.stderr or process.stdout).strip()[-1500:])
    return json.loads(process.stdout)


def output_name(source, digest, index):
    # Keep a flat output directory; never trust a name in an input ZIP as a path.
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", PurePosixPath(source).stem)[:100] or "circuit"
    identity = sha256(f"{source}\0{digest}\0{index}".encode("utf-8"))[:16]
    return f"{stem}_{identity}.qasm"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New or empty output directory")
    parser.add_argument("--legacy-python", required=True,
                        help="Path to Python in a separate Qiskit 0.45.3 environment")
    parser.add_argument("--legacy-timeout", type=float, default=120,
                        help="Timeout in seconds for each legacy parse")
    args = parser.parse_args()
    if args.legacy_timeout <= 0 or not math.isfinite(args.legacy_timeout):
        parser.error("--legacy-timeout must be a positive finite number")
    try:
        import qiskit
        from qiskit import qasm2, qasm3, QuantumCircuit
        from importlib.metadata import version
        importer_version = version("qiskit-qasm3-import")
    except ImportError as exc:
        raise SystemExit("Install Qiskit >=2,<3 and qiskit-qasm3-import in a separate modern env: " + str(exc))
    if qiskit.__version__.split(".")[0] != "2":
        raise SystemExit(f"Use Qiskit >=2,<3 in the modern environment, not {qiskit.__version__}")
    try:
        legacy_version = call_legacy(args.legacy_python, args.legacy_timeout)["qiskit"]
    except Exception as exc:
        raise SystemExit(f"Legacy environment preflight failed: {exc}")

    source = args.input.resolve()
    out = args.output.resolve()
    if not source.exists():
        parser.error(f"Input does not exist: {source}")
    if source == out or (source.is_dir() and source in out.parents):
        parser.error("Output must be outside the input directory")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error("Output must be a new or empty directory (avoid stale accepted circuits)")
    out.mkdir(parents=True, exist_ok=True)
    report = out / "conversion_report.csv"
    passed = failed = 0
    with report.open("x", encoding="utf-8", newline="") as stream, tempfile.TemporaryDirectory() as temp:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        stream.flush()
        for index, (name, read_bytes) in enumerate(source_entries(source)):
            row = dict(source=name, status="failed", stage="read", error="",
                       modern_qiskit=qiskit.__version__, qasm3_import_version=importer_version,
                       legacy_qiskit=legacy_version, modern_parse="not_run", legacy_parse="not_run")
            try:
                raw = read_bytes()
                row["source_sha256"] = sha256(raw)
                text = raw.decode("utf-8-sig")
                row["stage"] = "detect_format"
                row["source_format"] = detect_format(text)
                row["stage"] = "source_parse"
                # QASM2 input must already conform to the strict specification.
                original = (qasm3.loads(text) if row["source_format"] == "QASM3"
                            else qasm2.loads(text, strict=True))
                row.update(qubits=original.num_qubits, clbits=original.num_clbits,
                           source_instructions=len(original.data),
                           source_2q_gates=sum(len(i.qubits) == 2 and i.operation.name != "barrier"
                                               for i in original.data),
                           source_measurements=len(measurement_map(original)),
                           source_gate_counts=json.dumps(dict(original.count_ops()), sort_keys=True))
                row["stage"] = "static_input_check"
                check_static(original)
                row["stage"] = "gate_lowering"
                normalized, lowered, unchecked = portable_circuit(original)
                row.update(lowered_gates=json.dumps(dict(lowered), sort_keys=True),
                           large_gate_decompositions_unchecked=json.dumps(dict(unchecked), sort_keys=True))
                row["stage"] = "modern_roundtrip"
                row["modern_parse"] = "failed"
                serialized = serialize_portably(normalized)
                strict = qasm2.loads(serialized, strict=True)
                compat = QuantumCircuit.from_qasm_str(serialized)
                assert_roundtrip(normalized, strict)
                assert_roundtrip(normalized, compat)
                row["modern_parse"] = "passed"
                row["stage"] = "small_circuit_equivalence"
                row["small_circuit_equivalence"] = validate_small_circuit(original, strict)
                row["stage"] = "legacy_roundtrip"
                row["legacy_parse"] = "failed"
                output_bytes = serialized.encode("utf-8")
                staged = Path(temp) / "candidate.qasm"
                staged.write_bytes(output_bytes)
                legacy = call_legacy(args.legacy_python, args.legacy_timeout, staged)
                compare_signatures(signature(strict), legacy["signature"])
                row["legacy_parse"] = "passed"
                dest = out / output_name(name, row["source_sha256"], index)
                row["stage"] = "write"
                partial = dest.with_suffix(".qasm.part")
                try:
                    if dest.exists():
                        raise FileExistsError(dest)
                    with partial.open("xb") as target:
                        target.write(output_bytes)
                    partial.replace(dest)
                finally:
                    partial.unlink(missing_ok=True)
                row.update(status="converted", stage="complete",
                           output=dest.name, output_sha256=sha256(output_bytes),
                           instructions=len(strict.data),
                           num_2q_gates=sum(len(i.qubits) == 2 and i.operation.name != "barrier"
                                            for i in strict.data),
                           measurements=len(measurement_map(strict)),
                           gate_counts=json.dumps(dict(strict.count_ops()), sort_keys=True))
                passed += 1
            except Exception as exc:
                row["error"] = f"{type(exc).__name__}: {exc}"[:2500]
                failed += 1
            writer.writerow(row)
            stream.flush()
            print(f"{name}: {row['status']} [{row['stage']}] {row['error'][:200]}", flush=True)
    print(f"Converted and dual-validated: {passed}/{passed + failed}")
    print(f"Report: {report}")
    # Partial conversion is explicit: valid files are retained but exit != 0.
    return 0 if passed and not failed else 1


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--_legacy-worker":
        legacy_worker(Path(sys.argv[2]) if len(sys.argv) == 3 else None)
    else:
        raise SystemExit(main())
