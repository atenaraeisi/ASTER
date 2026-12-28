#!/usr/bin/env python3
"""Reproduce the fixed, family- and size-selected T-03B representation pilot."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from audit_t03b_qasm import include_policy, read_manifest, write_json
from compare_t03b_representations import describe_circuit
from run_t03b_dataset import DATASET, MANIFEST, case_path, digest
from qubit_reuse_repair import ReusePlan
from qubit_reuse_repair.circuits import canonical_bytes, circuit_from_canonical, normalize_circuit, parse_qasm
from qubit_reuse_repair.compiler.semantic_audit import SemanticLimits, validate_normalization

QASM2_PILOT = {
    "qasmbench__deutsch_n2__6e8b9b278d17": "two-wire control",
    "qasmbench__bell_n4__9cd82db3c7f1": "small entanglement control",
    "qasmbench__wstate_n3__301fb3f3ce83": "three-wire custom state preparation",
    "qasmbench__adder_n10__485a03faa769": "arithmetic with multi-qubit gates",
    "qasmbench__bv_n14__fc9f8de911f6": "larger hidden-subgroup circuit",
}
QASM3_PILOT = {
    "mqtbench__graphstate_indep_opt0_8__55b1f3bd5dab": "small graph-state control",
    "mqtbench__grover_indep_opt0_10__29f73d018b25": "search with nested composite gates",
    "mqt_v2_ae_indep_opt0_n12": "AE with wide inverse QFT",
    "ref_qaoa_u3r_n16_s20261221_p1": "variational circuit",
    "ref_grcs_4x4_c11_i0": "rectangular random-circuit control",
}


def describe(row, args):
    name = row["benchmark_id"]
    source = DATASET / row["dataset_relative_path"]
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"{name}: raw hash differs from manifest")
    includes = include_policy(DATASET.resolve(), row, "small")
    original = parse_qasm(raw, include_files=includes).circuit
    work = args.out / name
    work.mkdir(parents=True, exist_ok=True)
    if name in QASM2_PILOT:
        normalized = normalize_circuit(original)
        canonical = work / "legacy_normalized.json"
        content = canonical_bytes(normalized.circuit)
        canonical.write_bytes(content)
        circuit_from_canonical(content)
        semantic = validate_normalization(original, normalized, SemanticLimits(max_work=50000, local_checks=512))
        arguments = ["--caqr-root", str(args.caqr_root), "--target-qubits", str(original.num_qubits - 1)]
        if original.num_qubits <= 4:
            arguments += ["--route-line-width", str(original.num_qubits)]
        for directory in sorted({item.path.parent for item in includes.values()}):
            arguments += ["--include-dir", str(directory)]
        evidence = {"normalization_evidence": semantic.status}
    else:
        canonical, receipt = audited_artifact(args.audit, row)
        target = circuit_from_canonical(canonical.read_bytes())
        before, _, _ = describe_circuit(original)
        after, _, _ = describe_circuit(target)
        if before["active_qubits"] != after["active_qubits"]:
            raise ValueError(f"{name}: active wire set differs")
        active = before["active_qubits"]
        common = set(before["legal_reuse_boundaries"]) & set(after["legal_reuse_boundaries"])
        boundary = min(common) if common else ()
        chains = [list(boundary)] if boundary else []
        chains.extend([q] for q in active if q not in boundary)
        plan = ReusePlan(chains)
        plan_path = work / "shared_plan.json"
        plan_path.write_text(plan.to_json(), encoding="utf-8")
        arguments = ["--plan", f"original={plan_path}", "--plan", f"normalized={plan_path}"]
        evidence = {"normalization_evidence": receipt["stages"]["semantic_validation"],
                    "shared_plan_boundary": boundary,
                    "original_reference_caqr": "unavailable_in_legacy_environment"}
    return work, source, canonical, arguments, evidence


def audited_artifact(audit, row):
    name = row["benchmark_id"]
    receipt = json.loads(case_path(audit, name).read_text(encoding="utf-8"))
    canonical = audit / receipt["artifact"]
    if digest(canonical) != receipt["normalized_sha256"] or receipt["raw_sha256"] != row["sha256"]:
        raise ValueError(f"{name}: audit hashes differ")
    return canonical, receipt


def execute(work, arguments, output):
    log = work / f"{output.stem}.log"
    if output.exists():
        return "preserved_existing_report"
    with TemporaryDirectory(prefix="comparison-", dir=work) as temporary, log.open("a", encoding="utf-8") as stream:
        staged = Path(temporary) / output.name
        command = [sys.executable, "-B", str(Path(__file__).with_name("compare_t03b_representations.py")),
                   "--seed", "200", "--audit-readout", "--out", str(staged), *arguments]
        try:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=65)
        except subprocess.TimeoutExpired:
            return "timeout"
        if result.returncode:
            return f"exit_{result.returncode}"
        staged.replace(output)
    return "recorded"


def summarize(out, summary):
    results = {}
    for name in (*QASM2_PILOT, *QASM3_PILOT):
        work = out / name
        result = json.loads((work / "pilot.json").read_text(encoding="utf-8"))
        results[name] = result
        for stem in ("comparison", "normalized_reference_caqr"):
            path = work / f"{stem}.json"
            if not path.is_file():
                continue
            full = json.loads(path.read_text(encoding="utf-8"))
            detail = {key: full[key] for key in ("qiskit_version", "target_qubits", "routing")}
            detail["sha256"] = digest(path)
            detail["reference_source_hashes"] = {
                Path(source).name: hash_value for source, hash_value in (full["caqr_source_sha256"] or {}).items()
            }
            detail["variants"] = {}
            for label, variant in full["variants"].items():
                plan = variant.get("plan", {})
                arm = {key: variant[key] for key in ("status", "stages", "metrics", "dag_nodes", "dag_edges",
                                                      "plan_seconds", "error") if key in variant}
                arm.update({key: plan[key] for key in ("signature", "chains", "validity", "materialization_seconds",
                                                       "materialized_width", "materialized_readout", "depth_features",
                                                       "norm_depth_reason", "routing") if key in plan})
                arm["logical_dependency_count"] = len(variant.get("logical_input_output_dependencies", []))
                arm["legal_boundary_count"] = len(variant.get("legal_reuse_boundaries", []))
                arm["input_sha256"] = variant["variant_provenance"]["input_sha256"]
                arm["include_sha256"] = [item["sha256"] for item in
                                         variant["variant_provenance"].get("includes", []) if item["sha256"]]
                detail["variants"][label] = arm
            differences = full["differences"].get("normalized")
            if differences:
                detail["deltas"] = differences.copy()
                for field in ("logical_input_output_dependencies", "legal_reuse_boundaries", "ordered_interactions"):
                    detail["deltas"][field] = {key: len(value) for key, value in differences[field].items()}
            result[stem] = detail
    write_json(summary, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--caqr-root", type=Path, help="Use legacy reference CaQR")
    parser.add_argument("--audit", type=Path, help="Use normalized QASM3 artifacts from the frozen audit")
    parser.add_argument("--summary", type=Path, help="Summarize existing pilot records")
    args = parser.parse_args()
    if args.summary:
        summarize(args.out, args.summary)
        return
    if not (args.caqr_root or args.audit):
        parser.error("Provide --caqr-root and/or --audit")
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, MANIFEST.read_bytes())}
    if args.caqr_root and args.audit:
        for name in QASM3_PILOT:
            if name == "mqtbench__grover_indep_opt0_10__29f73d018b25":
                continue  # Exclude the 33k-instruction arm from legacy plan generation.
            row = rows[name]
            canonical, _ = audited_artifact(args.audit, row)
            work = args.out / name
            work.mkdir(parents=True, exist_ok=True)
            status = execute(work, ["--reference", "normalized", "--variant", f"normalized={canonical}",
                                    "--caqr-root", str(args.caqr_root),
                                    "--target-qubits", str(int(row["num_qubits"]) - 1)],
                             work / "normalized_reference_caqr.json")
            print(name, status, flush=True)
        return
    selected = QASM2_PILOT if args.caqr_root else QASM3_PILOT
    for name, selection in selected.items():
        work, source, canonical, extra, evidence = describe(rows[name], args)
        status = execute(work, ["--reference", "original", "--variant", f"original={source}",
                                "--variant", f"normalized={canonical}", *extra], work / "comparison.json")
        write_json(work / "pilot.json", dict(benchmark_id=name, selection=selection, status=status, **evidence))
        print(name, status, flush=True)


if __name__ == "__main__":
    main()
