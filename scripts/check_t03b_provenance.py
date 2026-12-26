#!/usr/bin/env python3
"""Verify pinned local sources for the QASMBench include review, AE exports and GRCS imports."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
from importlib.machinery import PathFinder
from importlib.metadata import Distribution, DistributionFinder, version
import json
from math import pi, remainder, tau
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from zipfile import ZipFile

import numpy as np
from qiskit import qasm3, qpy
from qiskit.circuit.library import CZGate, HGate, RXGate, RYGate, TGate
from qiskit.quantum_info import Operator

DATASET = Path("results/t03_dataset_v2")
MANIFEST = Path("docs/t03/v2/benchmark_manifest.csv")
EXTENSION = DATASET / "reports/extension_evidence"
TOL = 1e-9


def sha(content):
    return sha256(content).hexdigest()


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return {row["benchmark_id"]: row for row in csv.DictReader(file)}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, *hashes):
    content = path.read_bytes()
    require(all(sha(content) == digest for digest in hashes), f"SHA-256 mismatch: {path}")
    return content


def operands(circuit, item):
    return tuple(tuple(circuit.find_bit(bit).index for bit in bits) for bits in (item.qubits, item.clbits))


def same_phase(left, right):
    return abs(remainder(float(left.global_phase) - float(right.global_phase), tau)) <= TOL


def local_match(left, right):
    return np.allclose(Operator(left).data, Operator(right).data, atol=TOL, rtol=TOL)


def compare_ae_gate(left, right):
    a, b = Operator(left).data, Operator(right).data
    phase = float(np.angle(np.vdot(b, a)))
    absolute = float(np.max(np.abs(a - b)))
    aligned = float(np.max(np.abs(a - np.exp(1j * phase) * b)))
    return phase, absolute, aligned, bool(np.allclose(a, np.exp(1j * phase) * b, atol=TOL, rtol=TOL))


def flat_definition_evidence(left, right):
    """Compare one definition level, using only small child operators and ordered operands."""
    first, second = left.definition, right.definition
    if first is None or second is None:
        return {"reason": "Missing direct definition"}
    if (first.num_qubits != second.num_qubits or first.num_clbits or second.num_clbits
            or len(first.data) != len(second.data) or len(first.data) > 1024 or not same_phase(first, second)):
        return {"reason": "Direct definition shape, phase or size differs", "sizes": [len(first.data), len(second.data)]}
    for index, (a, b) in enumerate(zip(first.data, second.data, strict=True)):
        if operands(first, a) != operands(second, b):
            return {"reason": f"Direct definition operands differ at {index}"}
        if a.operation.name == b.operation.name == "barrier":
            continue
        if a.clbits or b.clbits or len(a.qubits) > 4:
            return {"reason": f"Direct child operation at {index} exceeds local contract"}
        if not local_match(a.operation, b.operation):
            return {"reason": f"Direct child operator differs at {index}"}
    return {"direct_instructions_checked": len(first.data)}


def check_ae(row, retry, original_jobs, retry_jobs, failures):
    name = row["benchmark_id"]
    qpy_file = DATASET / row["original_artifact_path"]
    recorded = read_json(qpy_file.with_name("metadata.json"))
    job = read_json(qpy_file.with_name("job.json"))
    initial = failures[name]
    require(job == original_jobs[name] == retry_jobs[name], "Original plan, retry plan and job differ")
    require(initial["status"] == "FAILED" and initial["family_provisional"] == "ae"
            and initial["error"], "Original export failure is missing")
    require(job["generator_parameters"] == row["generator_parameters"] and str(job["seed"]) == row["seed"],
            "Manifest generation parameters differ")
    require(retry["status"] == recorded["status"] == "QASM3_EXPORTED"
            and retry["qpy_circuit_equality"] == "True", "Missing successful export and QPY evidence")
    replacements = json.loads(retry["matrix_operations"])
    require(replacements == recorded["matrix_operations"]
            and all(item["local_matrix_check"] == "PASS" for item in replacements),
            "Matrix replacement records disagree")
    pinned(qpy_file, row["original_artifact_sha256"], retry["qpy_sha256"], recorded["qpy_sha256"])
    raw = pinned(DATASET / row["dataset_relative_path"], row["sha256"], row["copied_sha256"],
                 retry["qasm_sha256"], recorded["qasm_sha256"])
    with qpy_file.open("rb") as stream:
        before, = qpy.load(stream)
    after = qasm3.loads(raw.decode("utf-8"))
    dims = lambda circuit: (circuit.num_qubits, circuit.num_clbits, len(circuit.data))
    require(dims(before) == dims(after) == (
        int(retry["num_qubits"]), int(retry["num_clbits"]), int(retry["original_instruction_count"]),
    ), "QPY, QASM and record dimensions differ")
    require(same_phase(before, after), "Top-level circuit phase differs")
    replaced = {item["index"]: item for item in replacements}
    checks = Counter()
    wide = []
    gate_discrepancies = []
    for i, (a, b) in enumerate(zip(before.data, after.data, strict=True)):
        require(operands(before, a) == operands(after, b), f"Top-level operand mapping differs at {i}")
        left, right = a.operation, b.operation
        if i in replaced:
            require(left.name == replaced[i]["name"] and right.name == f"ae_matrix_gate_{i}",
                    f"Recorded replacement differs at {i}")
        if left.name in {"measure", "barrier"}:
            require(left.name == right.name, f"Directive differs at {i}")
            checks["directives"] += 1
        elif len(a.qubits) <= 4:
            phase, absolute, aligned, phase_only = compare_ae_gate(left, right)
            if absolute > TOL:
                gate_discrepancies.append(dict(index=i, phase_before_relative_to_after=phase,
                                               max_absolute_error=absolute, phase_aligned_error=aligned,
                                               phase_only=phase_only))
            checks["local_operators"] += 1
        else:
            wide.append(dict(index=i, qubits=len(a.qubits), name=left.name,
                             **flat_definition_evidence(left, right)))
    status = "verified"
    aggregate_phase = None
    if any("reason" in item for item in wide):
        status = "partial"
    elif all(item["phase_only"] for item in gate_discrepancies):
        aggregate_phase = remainder(sum(item["phase_before_relative_to_after"] for item in gate_discrepancies), tau)
    if gate_discrepancies:
        status = "failed"
    return dict(status=status,
                reason="Phase-sensitive local operator comparison failed" if gate_discrepancies else None,
                source_sha256=row["original_artifact_sha256"], raw_sha256=row["sha256"],
                matrix_replacements=len(replacements), instructions=len(before.data), checks=checks,
                wide_operations=wide, gate_discrepancies=gate_discrepancies,
                aggregate_phase_before_relative_to_after=aggregate_phase)


def check_grcs(row, recorded, archive, archive_hash, commit):
    member = row["archive_member"]
    source = pinned(DATASET / row["original_artifact_path"],
                    row["original_artifact_sha256"], recorded["source_sha256"])
    require(commit == row["source_version"] == recorded["source_commit"]
            and archive_hash == row["source_archive_sha256"] == recorded["archive_sha256"]
            and member == recorded["source_member"], "Commit or archive records disagree")
    require(archive.extractfile(member).read() == source, "Retained member differs from archive")
    raw = pinned(DATASET / row["dataset_relative_path"], recorded["output_sha256"],
                 row["sha256"], row["copied_sha256"])
    circuit = qasm3.loads(raw.decode("utf-8"))
    first, *lines = source.decode("utf-8").splitlines()
    n = int(first)
    require(n == circuit.num_qubits == circuit.num_clbits == int(recorded["num_qubits"]),
            "Width or readout size differs")
    expected_gates = {"h": HGate(), "t": TGate(), "x_1_2": RXGate(pi / 2),
                      "y_1_2": RYGate(pi / 2), "cz": CZGate()}
    require(len(circuit.data) == len(lines) + n == int(recorded["instruction_count"]), "Instruction count differs")
    require(recorded["measurement_policy"] == "added_terminal_readout"
            and float(circuit.global_phase) == 0, "Readout policy or global phase differs")
    cycles = []
    counts = Counter()
    occupied = set()
    for i, (line, item) in enumerate(zip(lines, circuit.data[:len(lines)], strict=True)):
        cycle, name, *wires = line.split()
        cycle = int(cycle)
        used = tuple(map(int, wires))
        if not cycles or cycle != cycles[-1]:
            occupied.clear()
        require(not occupied.intersection(used) and len(set(used)) == len(used)
                and all(0 <= q < n for q in used), f"Invalid source schedule at {i}")
        occupied.update(used)
        cycles.append(cycle)
        expected = expected_gates[name]
        require(operands(circuit, item) == (used, ()) and item.operation.name == expected.name
                and local_match(expected, item.operation), f"Imported operation or mapping differs at {i}")
        counts[name] += 1
    require(cycles == sorted(cycles) and cycles[0] == 0 and cycles[-1] == int(recorded["maxcycle"])
            and counts == json.loads(recorded["gate_counts"]), "Cycle range or gate counts differ")
    for i, item in enumerate(circuit.data[len(lines):]):
        require(item.operation.name == "measure" and operands(circuit, item) == ((i,), (i,)),
                f"Terminal readout mapping differs at {i}")
    return dict(status="verified", source_sha256=sha(source), raw_sha256=sha(raw), archive_sha256=archive_hash,
                commit=commit, source_gates=len(lines), terminal_measurements=n, source_gate_counts=counts)


def check_qelib(rows, path):
    sources = read_json(Path("docs/t03/v2/sources.json"))["v1_sources"]["QASMBench"]
    pinned(path, sources["archive_sha256"])
    evidence = Path("docs/t03b/evidence")
    small = read_json(evidence / "t03b-qelib-small-v1.json")
    root = read_json(evidence / "t03b-qelib-root-v1.json")
    require(small["manifest_sha256"] == root["manifest_sha256"] == sha(MANIFEST.read_bytes()),
            "Recorded include comparisons use a different manifest")
    decisions = {}
    with ZipFile(path) as archive:
        archive_root = "QASMBench-master/"
        libraries = {}
        for label, relative in (("root", "qelib1.inc"), ("small", "small/qelib1.inc")):
            archived = archive.read(archive_root + relative)
            pinned(DATASET / "raw/qasmbench" / relative, sha(archived))
            code = re.sub(r"//[^\n]*", "", archived.decode("utf-8"))
            libraries[label] = {name: re.sub(r"\s+", "", gate) for gate, name in re.findall(
                r"(\bgate\s+(\w+)\b[^{}]*\{[^{}]*\})", code, re.DOTALL)}
        first, second = libraries["root"], libraries["small"]
        differences = {name for name in first.keys() | second.keys() if first.get(name) != second.get(name)}
        for a, b in zip(root["rows"], small["rows"], strict=True):
            name = a["benchmark_id"]
            require(name == b["benchmark_id"], "Recorded include reports are out of order")
            row = rows[name]
            source = archive.read(row["archive_member"])
            pinned(DATASET / row["dataset_relative_path"], sha(source), row["sha256"])
            code = re.sub(r"//[^\n]*", "", source.decode("utf-8"))
            ga, gb = a.get("normalized_sha256"), b.get("normalized_sha256")
            decisions[name] = dict(
                source_member=row["archive_member"], source_sha256=sha(source),
                candidate_sensitive_gate_names=sorted(set(re.findall(r"\b\w+\b", code)) & differences),
                root_error=a["error"], small_error=b["error"],
                hashes="same" if ga and ga == gb else "different" if ga and gb else "unavailable",
            )
        return dict(archive_sha256=sources["archive_sha256"], archive_comment=archive.comment.decode(),
                    root_only=sorted(first.keys() - second.keys()),
                    shared_differences=sorted(first.keys() & second.keys() & differences), rows=decisions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--grcs", type=Path, required=True)
    parser.add_argument("--qasmbench-archive", type=Path, required=True)
    parser.add_argument("--importer-site", type=Path, required=True,
                        help="Directory holding the existing pure-Python QASM3 importer and dependencies")
    args = parser.parse_args()
    # Resolve only the importer dependencies from the adjacent modern environment.
    # Qiskit, NumPy and all other packages stay in the QPY-generating environment.
    class ImporterOnly:
        @staticmethod
        def find_spec(fullname, path=None, target=None):
            if fullname in {"qiskit_qasm3_import", "openqasm3", "antlr4"}:
                return PathFinder.find_spec(fullname, [str(args.importer_site)])

        @staticmethod
        def find_distributions(context):
            name = (context.name or "").replace("_", "-").lower()
            if name in {"qiskit-qasm3-import", "openqasm3", "antlr4-python3-runtime"}:
                return Distribution.discover(
                    context=DistributionFinder.Context(name=name, path=[str(args.importer_site)]),
                ) if list(context.path) != [str(args.importer_site)] else ()
            return ()

    sys.meta_path.append(ImporterOnly())
    importer, = Distribution.discover(name="qiskit-qasm3-import", path=[str(args.importer_site)])
    require(version("qiskit") == "2.6.3", "Use the AE QPY generation environment")
    rows = read_csv(MANIFEST)
    retry = EXTENSION / "t03_mqt_ae_retry_v1"
    initial = EXTENSION / "t03_mqt_extension_v1"
    retry_plan = read_json(retry / "retry_plan.json")
    require(retry_plan["versions"] == read_json(initial / "environment.json")["versions"]
            == {name: version(name) for name in ("qiskit", "mqt.bench")}, "Generation versions differ")
    pinned(initial / "generation_plan.json", retry_plan["source_plan_sha256"])
    pinned(initial / "generation_report.csv", retry_plan["source_report_sha256"])
    original_jobs = {job["benchmark_id"]: job for job in read_json(initial / "generation_plan.json")["jobs"]}
    retry_jobs = {job["benchmark_id"]: job for job in retry_plan["jobs"]}
    failures = read_csv(initial / "generation_report.csv")
    grcs = read_csv(EXTENSION / "t03_reference_grcs_v1/generation_report.csv")
    commit = subprocess.check_output(["git", "-C", str(args.grcs), "rev-parse", "HEAD"], text=True).strip()
    provenance = {}
    for name, record in read_csv(retry / "retry_report.csv").items():
        try:
            provenance[name] = check_ae(rows[name], record, original_jobs, retry_jobs, failures)
        except Exception as exc:
            provenance[name] = dict(status="failed", reason=f"{type(exc).__name__}: {exc}")
    for grid in ("4x4", "5x6"):
        relative = f"inst/rectangular/cz_v2/{grid}.tar.gz"
        path = args.grcs / relative
        digest = sha(path.read_bytes())
        require(sha(subprocess.check_output(["git", "-C", str(args.grcs), "show", f"{commit}:{relative}"]))
                == digest, f"GRCS archive differs from Git commit: {relative}")
        with tarfile.open(path, "r:gz") as archive:
            for name, record in grcs.items():
                if record["grid"] != grid:
                    continue
                try:
                    provenance[name] = check_grcs(rows[name], record, archive, digest, commit)
                except Exception as exc:
                    provenance[name] = dict(status="failed", reason=f"{type(exc).__name__}: {exc}")
    info = dict(qiskit=version("qiskit"), importer=importer.version, tolerance=TOL,
                rows=provenance, qasmbench=check_qelib(rows, args.qasmbench_archive))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(Counter(row["status"] for row in provenance.values()))


if __name__ == "__main__":
    main()
