#!/usr/bin/env python3
"""Audit selected static QASM inputs in individually timed worker processes."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from qubit_reuse_repair.circuits import (POLICY_VERSION, CircuitError, IncludeFile, LoadedQasm, NormalizationLimits,
                                         canonical_bytes, circuit_from_canonical, normalize_circuit, parse_qasm)
from qubit_reuse_repair.circuits.qasm import IncludeRecord
from qubit_reuse_repair.compiler.semantic_audit import SemanticLimits, validate_normalization

STAGES = ("identity", "parse", "normalization", "artifact_roundtrip", "semantic_validation")
REPORT_VERSION = 2
SEMANTICALLY_ELIGIBLE = {"passed_exact", "passed_compositional", "passed_operator"}
SAT_ROW = "raw/qasmbench/medium/sat_n11/sat_n11.qasm"


def contained_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not relative or Path(relative).is_absolute() or not path.is_relative_to(root) or path == root:
        raise CircuitError("unsafe_manifest_path", relative)
    return path


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def include_policy(root, row, small_qelib):
    context = json.loads(row.get("include_context_candidates") or "{}")
    includes = {}
    for name, info in sorted(context.items()):
        candidates = info["candidates"]
        if len(candidates) > 1:
            if name != "qelib1.inc" or row.get("source") != "QASMBench" or small_qelib is None:
                raise CircuitError("ambiguous_include", f"{name}: {[entry['path'] for entry in candidates]}")
            requested = ("raw/qasmbench/small/qelib1.inc" if small_qelib == "small"
                         else "raw/qasmbench/qelib1.inc")
            candidates = [candidate for candidate in candidates if candidate["path"] == requested]
            if len(candidates) != 1:
                raise CircuitError("ambiguous_include", f"No unique manifest candidate for {requested}")
        if candidates:
            entry = candidates[0]
            includes[name] = IncludeFile(contained_path(root, entry["path"]), entry["sha256"])
    return includes


def initial_record(row):
    return {
        "benchmark_id": row["benchmark_id"], "dataset_relative_path": row["dataset_relative_path"],
        "expected_sha256": row["sha256"], "historical_source_sha256": row.get("historical_source_sha256"),
        "source": row.get("source"), "source_version": row.get("source_version"),
        "source_relative_path": row.get("source_relative_path"),
        "family_id": row.get("family_id"), "family_original": row.get("family_original"),
        "analysis_scope": row.get("analysis_scope"), "source_variant": row.get("source_variant"),
        "policy": POLICY_VERSION, "stages": dict.fromkeys(STAGES, "not_run"),
        "error": None,
    }


def audit_case(job, checkpoint):
    row = job["row"]
    root, output = Path(job["root"]), Path(job["output"])
    result = initial_record(row)
    start = monotonic()
    stage = "identity"

    def begin(next_stage):
        nonlocal stage
        stage = next_stage
        result["stages"][stage] = "running"
        write_json(checkpoint, result)

    try:
        begin("identity")
        if row.get("previous_failure"):
            raise CircuitError("historical_artifact_unavailable", row["previous_failure"])
        path = contained_path(root, row["dataset_relative_path"])
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        result["raw_sha256"] = digest
        if digest != row["sha256"] or row.get("copied_sha256") not in (None, "", digest):
            raise CircuitError("raw_hash_mismatch", "Input differs from manifest SHA-256")
        result["stages"][stage] = "passed"

        begin("parse")
        includes = include_policy(root, row, job["small_qelib"])
        if job.get("historical_legacy"):
            # Match the archived CaQR campaign's QuantumCircuit.from_qasm_file parser.
            import qiskit
            from qiskit import QuantumCircuit

            if qiskit.__version__ != "0.45.3" or includes:
                raise CircuitError("historical_parser_mismatch", "Expected Qiskit 0.45.3 and its legacy qelib1")
            loaded = LoadedQasm(
                circuit=QuantumCircuit.from_qasm_str(raw.decode("utf-8-sig")), raw_bytes=raw, raw_sha256=digest,
                qasm_version="2.0", parser="QuantumCircuit.from_qasm_str", parser_version=qiskit.__version__,
                qiskit_version=qiskit.__version__, includes=(IncludeRecord("qelib1.inc", "qiskit_legacy_builtin"),),
                header_recovered=False,
            )
        else:
            loaded = parse_qasm(raw, include_files=includes,
                                recover_t03_sat_header=(row.get("source") == "QASMBench"
                                                        and row["dataset_relative_path"] == SAT_ROW))
        result.update(qasm_version=loaded.qasm_version, qiskit_version=loaded.qiskit_version,
                      parser=loaded.parser, parser_version=loaded.parser_version,
                      header_recovered=loaded.header_recovered,
                      includes=[asdict(item) for item in loaded.includes],
                      parsed_num_qubits=loaded.circuit.num_qubits,
                      parsed_num_clbits=loaded.circuit.num_clbits)
        result["manifest_width_mismatches"] = {}
        for field in ("num_qubits", "num_clbits"):
            declared = (row.get(field) or "").strip()
            expected = int(declared) if declared.isdecimal() else declared or None
            actual = result[f"parsed_{field}"]
            result[f"manifest_{field}"] = expected
            if expected is not None and expected != actual:
                result["manifest_width_mismatches"][field] = {"expected": expected, "actual": actual}
        result["stages"][stage] = "passed"

        begin("normalization")
        from qubit_reuse_repair.circuits.normalization import circuit_metrics

        result["original_metrics"] = asdict(circuit_metrics(loaded.circuit))
        write_json(checkpoint, result)
        normalized = normalize_circuit(loaded.circuit, NormalizationLimits(**job["normalization_limits"]))
        result["normalized_metrics"] = asdict(normalized.normalized_metrics)
        result["stages"][stage] = "passed"

        begin("artifact_roundtrip")
        content = canonical_bytes(normalized.circuit)
        normalized_digest = sha256(content).hexdigest()
        relative_artifact = f"normalized/{normalized_digest}.json"
        artifact = output / relative_artifact
        artifact.parent.mkdir(parents=True, exist_ok=True)
        temporary = checkpoint.parent / "artifact.tmp"
        # Write and replace inside the output filesystem, independent of the raw path.
        temporary.write_bytes(content)
        written = temporary.read_bytes()
        if sha256(written).hexdigest() != normalized_digest:
            raise CircuitError("artifact_hash_mismatch", "Written canonical bytes differ from normalized bytes")
        circuit_from_canonical(written)
        temporary.replace(artifact)
        result.update(normalized_sha256=normalized_digest, artifact=relative_artifact,
                      artifact_roundtrip="passed")
        result["stages"][stage] = "passed"

        if job.get("historical_legacy"):
            return

        begin("semantic_validation")
        semantic = validate_normalization(loaded.circuit, normalized, SemanticLimits(**job["semantic_limits"]))
        result["semantic_validation"] = asdict(semantic)
        result["stages"][stage] = semantic.status
    except Exception as exc:
        result["stages"][stage] = "failed"
        result["error"] = {"stage": stage, "code": getattr(exc, "code", type(exc).__name__),
                           "message": str(exc)}
    finally:
        result["worker_seconds"] = monotonic() - start
        write_json(checkpoint, result)


def run_case(job, timeout):
    result = initial_record(job["row"])
    start = monotonic()
    with TemporaryDirectory(prefix="worker-", dir=job["output"]) as work:
        checkpoint = Path(work) / "checkpoint.json"
        request = json.dumps(dict(job, checkpoint=str(checkpoint)))
        try:
            process = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker"],
                                     input=request, text=True, capture_output=True, timeout=timeout)
            if process.returncode:
                raise RuntimeError(process.stderr[-3000:] or f"Worker exited with code {process.returncode}")
            finished = json.loads(checkpoint.read_text(encoding="utf-8"))
            if (not isinstance(finished, dict) or not isinstance(finished.get("stages"), dict)
                    or "worker_seconds" not in finished or "running" in finished["stages"].values()):
                raise RuntimeError("Worker exited without a terminal checkpoint")
            result = finished
        except (subprocess.TimeoutExpired, RuntimeError, OSError, ValueError) as exc:
            if checkpoint.exists():
                try:
                    saved = json.loads(checkpoint.read_text(encoding="utf-8"))
                    if isinstance(saved, dict) and isinstance(saved.get("stages"), dict):
                        result = saved
                except (OSError, ValueError):
                    pass
            stage = next((name for name in STAGES if result["stages"][name] == "running"), "worker")
            status = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "worker_error"
            result["stages"][stage] = status
            result["error"] = {"stage": stage, "code": status, "message": str(exc)}
    result["wall_seconds"] = monotonic() - start
    result["semantic_validation_eligible"] = is_semantically_eligible(result)
    return result


def read_manifest(path, content):
    with StringIO(content.decode("utf-8-sig"), newline="") as stream:
        table = csv.DictReader(stream)
        fields = set(table.fieldnames or ())
        if {"benchmark_id", "dataset_relative_path", "sha256"} <= fields:
            return list(table)
        if {"source", "status", "output", "source_sha256", "output_sha256"} <= fields:
            return [
                dict(benchmark_id=row["source"], dataset_relative_path=row["output"],
                     sha256=row["output_sha256"], historical_source_sha256=row["source_sha256"],
                     source="historical_qasm2_conversion", source_relative_path=row["source"],
                     num_qubits=row.get("qubits"), num_clbits=row.get("clbits"),
                     previous_failure=(None if row["status"] == "converted"
                                       else f'{row["status"]}: {row.get("error", "")}'))
                for row in table
            ]
        raise ValueError(f"Unrecognized manifest schema: {path}")


def hashes_by_benchmark(rows):
    groups = {}
    for row in rows:
        digest = row.get("normalized_sha256")
        if digest is not None:
            groups.setdefault(digest, []).append(row["benchmark_id"])
    return groups


def is_semantically_eligible(row):
    stages = row["stages"]
    return (row.get("artifact_roundtrip") == "passed" and stages.get("normalization") == "passed"
            and stages.get("semantic_validation") in SEMANTICALLY_ELIGIBLE
            and stages.get("worker") not in {"timeout", "worker_error"}
            and row.get("error") is None)


def load_completed_report(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("report_version") != REPORT_VERSION or report.get("status") != "complete":
        raise ValueError("Comparison requires a completed v2 audit report. Rerun older or interrupted audits.")
    if report.get("policy") != POLICY_VERSION:
        raise ValueError("Comparison reports must use the same normalization policy")
    rows = report["rows"]
    if (not report.get("run_id")
            or [row["benchmark_id"] for row in rows] != report["expected_benchmark_ids"]
            or any(row.get("run_id") != report["run_id"] or "running" in row["stages"].values() for row in rows)):
        raise ValueError("Comparison report contains incomplete or stale rows")
    manifest = Path(report["manifest"])
    if manifest.is_file() and sha256(manifest.read_bytes()).hexdigest() != report["manifest_sha256"]:
        raise ValueError("Comparison report is stale. Its source manifest has changed.")
    for row in rows:
        if row.get("normalized_sha256"):
            artifact = contained_path(path.parent.resolve(), row["artifact"])
            if (row.get("artifact_roundtrip") != "passed" or not artifact.is_file()
                    or sha256(artifact.read_bytes()).hexdigest() != row["normalized_sha256"]):
                raise ValueError(f"Missing, stale or unverified artifact for {row['benchmark_id']}")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True, help="Root for manifest paths")
    parser.add_argument("--out-dir", type=Path, required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--id", action="append", help="Exact benchmark ID, repeatable")
    scope.add_argument("--all", action="store_true", help="Process every manifest row")
    parser.add_argument("--compare-report", type=Path, help="Earlier audit.json with the same policy")
    parser.add_argument("--qasmbench-small-qelib", choices=("small", "root"))
    parser.add_argument("--timeout", type=float, default=45)
    parser.add_argument("--max-instructions", type=int, default=NormalizationLimits.max_instructions)
    parser.add_argument("--max-expansion-steps", type=int, default=NormalizationLimits.max_expansion_steps)
    parser.add_argument("--max-depth", type=int, default=NormalizationLimits.max_depth)
    parser.add_argument("--max-normalization-seconds", type=float, default=NormalizationLimits.max_seconds)
    parser.add_argument("--operator-qubits", type=int, default=SemanticLimits.operator_qubits)
    parser.add_argument("--probe-qubits", type=int, default=SemanticLimits.probe_qubits)
    parser.add_argument("--semantic-max-work", type=int, default=SemanticLimits.max_work)
    parser.add_argument("--semantic-local-checks", type=int, default=SemanticLimits.local_checks)
    parser.add_argument("--semantic-local-qubits", type=int, default=SemanticLimits.local_qubits)
    parser.add_argument("--seed", type=int, default=SemanticLimits.seed)
    parser.add_argument("--atol", type=float, default=SemanticLimits.atol)
    parser.add_argument("--rtol", type=float, default=SemanticLimits.rtol)
    args = parser.parse_args()
    root, output = args.root.resolve(), args.out_dir.resolve()
    if output.is_relative_to(root):
        parser.error("--out-dir must be outside the input root")
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be finite and positive")
    limits = NormalizationLimits(args.max_instructions, args.max_depth, args.max_expansion_steps,
                                 args.max_normalization_seconds)
    semantic = SemanticLimits(operator_qubits=args.operator_qubits, probe_qubits=args.probe_qubits,
                              max_work=args.semantic_max_work, local_checks=args.semantic_local_checks, local_qubits=args.semantic_local_qubits,
                              seed=args.seed, atol=args.atol, rtol=args.rtol)
    manifest_bytes = args.manifest.read_bytes()
    rows = read_manifest(args.manifest, manifest_bytes)
    available = {row["benchmark_id"] for row in rows}
    if "" in available or len(available) != len(rows):
        parser.error("Manifest benchmark IDs must be nonempty and unique")
    selected = set(args.id or ())
    if selected - available:
        parser.error(f"Unknown benchmark IDs: {sorted(selected - available)}")
    prior = None
    report_path = output / "audit.json"
    if args.compare_report:
        if args.compare_report.resolve() == report_path:
            parser.error("--compare-report must be separate from the current audit report")
        try:
            prior = load_completed_report(args.compare_report)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))

    output.mkdir(parents=True, exist_ok=True)
    selected_rows = [row for row in rows if args.all or row["benchmark_id"] in selected]
    run_id = uuid4().hex
    report = dict(report_version=REPORT_VERSION, run_id=run_id, status="in_progress",
                  selection="all" if args.all else "selected", policy=POLICY_VERSION,
                  manifest=str(args.manifest.resolve()), manifest_sha256=sha256(manifest_bytes).hexdigest(),
                  expected_benchmark_ids=[row["benchmark_id"] for row in selected_rows],
                  wall_timeout_seconds=args.timeout, qasmbench_small_qelib=args.qasmbench_small_qelib,
                  normalization_limits=asdict(limits), semantic_limits=asdict(semantic), rows=[])
    write_json(report_path, report)
    for row in selected_rows:
        job = dict(row=row, root=str(root), output=str(output), small_qelib=args.qasmbench_small_qelib,
                   normalization_limits=asdict(limits), semantic_limits=asdict(semantic))
        result = run_case(job, args.timeout)
        result["run_id"] = run_id
        report["rows"].append(result)
        case_key = sha256(row["benchmark_id"].encode("utf-8")).hexdigest()
        write_json(output / "cases" / f"{case_key}.json", result)
        write_json(report_path, report)

    results = report["rows"]
    groups = hashes_by_benchmark(results)
    report.update(status="complete", duplicate_groups={key: ids for key, ids in groups.items() if len(ids) > 1},
                  semantic_validation_eligible_ids=[row["benchmark_id"] for row in results
                                                    if row["semantic_validation_eligible"]])
    if prior is not None:
        previous = hashes_by_benchmark(prior["rows"])
        report["comparison_run_id"] = prior["run_id"]
        report["cross_report_matches"] = {
            key: {"current": groups[key], "other": previous[key]} for key in sorted(groups.keys() & previous.keys())
        }
    write_json(report_path, report)
    print(f"Recorded {len(results)} audit rows in {output / 'audit.json'}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        job = json.load(sys.stdin)
        audit_case(job, Path(job["checkpoint"]))
    else:
        main()
