#!/usr/bin/env python3
"""Run the fixed EXP-037 QS arms and native SR comparator."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter

from qiskit import QuantumCircuit, user_config

from audit_t03b_qasm import include_policy, read_manifest
from qr_map_pilot_readout import MAX_DYNAMIC_QUBITS, dynamic_distribution, terminal_distribution
from run_qr_map_pilot import (
    ATOL, BV, COHORT, LIMITS, MAX_BRANCHES, MAX_QUBITS, REPAIR, SEED,
    branch_distribution, common_arm, readout,
)
from run_t03b_dataset import DATASET, MANIFEST
from qubit_reuse_repair import (
    CaQRAdapter, QiskitSabreRouter, ReuseValidityChecker, RoutingSettings, StaticPlanMaterializer,
    StructuralScorer, make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.adapters import CaQRActivityMismatch
from qubit_reuse_repair.circuits import canonical_bytes, normalize_circuit, parse_qasm
from qubit_reuse_repair.compiler.semantic_audit import (
    SemanticLimits, exact_classical_distribution, validate_normalization,
)


LEVELS = (2, 3)
SR_EXTENDED_QUBITS = 10
SR_EXTENDED_BRANCHES = 4096
# These controls were chosen without inspecting native or repaired outcomes.
CONTROLS = {
    "sparse_qasm3": (b'OPENQASM 3.0; include "stdgates.inc"; qubit[7] q; bit[3] c; '
                     b'h q[1]; cx q[1],q[4]; x q[6]; '
                     b'c[2] = measure q[6]; c[1] = measure q[4]; c[0] = measure q[1];'),
    "measurement_only": (b'OPENQASM 3.0; include "stdgates.inc"; qubit[3] q; bit[2] c; '
                         b'h q[1]; c[0] = measure q[1]; c[1] = measure q[2];'),
    "unmeasured": (b'OPENQASM 2.0; include "qelib1.inc"; qreg q[3]; '
                   b'h q[0]; cx q[0],q[1]; x q[2];'),
}
SR_CONTROL = (
    b'OPENQASM 2.0; include "qelib1.inc"; qreg q[4]; creg c[4]; '
    b'ry(pi/3) q[0]; h q[1]; cx q[0],q[1]; cx q[0],q[1]; '
    b'h q[2]; cx q[1],q[2]; h q[3]; cx q[0],q[3]; measure q -> c;'
)


def load_source(dataset, case, row):
    if row is None:
        raw = SR_CONTROL if case == "sr_routing_with_reuse" else CONTROLS[case]
        return parse_qasm(raw), {"raw_sha256": sha256(raw).hexdigest(), "fixture": case}
    raw = (dataset / row["dataset_relative_path"]).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != row["sha256"]:
        raise ValueError("Raw SHA-256 differs from T-03 manifest")
    loaded = parse_qasm(raw, include_files=include_policy(dataset, row, "small"))
    if loaded.circuit.num_qubits != int(row["num_qubits"]):
        raise ValueError("Parsed width differs from the manifest")
    return loaded, {"raw_sha256": digest, "dataset_relative_path": row["dataset_relative_path"],
                    "includes": [asdict(item) for item in loaded.includes]}


def readout_reference(original, case):
    measured = [item for item in original.data if item.operation.name == "measure"]
    bits = tuple(range(original.num_clbits))
    if not measured:
        return None, bits, {"status": "unverified", "reason": "Source has no measured outputs"}
    method = terminal_distribution if case == BV else branch_distribution
    try:
        reference = method(original, bits)
        return reference, bits, {"status": "computed", "method": method.__name__,
                                 "nonzero_outcomes": sum(p > ATOL for p in reference.values())}
    except ValueError as exc:
        return None, bits, {"status": "unverified", "reason": str(exc)}


def terminal_physical_distribution(circuit, bits):
    """Audit the routed program at its emitted physical indices."""
    physical = QuantumCircuit(circuit.num_qubits, circuit.num_clbits).compose(circuit)
    return terminal_distribution(physical, bits)


def bv_distribution(circuit, bits):
    if not circuit.count_ops().get("reset", 0):
        return terminal_physical_distribution(circuit, bits)
    if circuit.num_qubits <= MAX_DYNAMIC_QUBITS:
        return dynamic_distribution(circuit, bits)
    return branch_distribution(circuit, bits)


def sr_branch_distribution(circuit, bits):
    if circuit.num_qubits <= SR_EXTENDED_QUBITS:
        return exact_classical_distribution(circuit, output_bits=bits, max_qubits=SR_EXTENDED_QUBITS,
                                            max_branches=SR_EXTENDED_BRANCHES)
    return branch_distribution(circuit, bits)


def qs_evaluate(source, initial, coupling, settings, reference, bits, distribution, reference_info):
    result = {"status": "failed"}
    start = perf_counter()
    try:
        checker = ReuseValidityChecker(source)
        original = checker.validate(initial.plan, target_width=initial.plan.active_width)
        if not original.is_valid:
            raise ValueError(f"Initial ASTER validity failed: {original.reason}")
        pipeline = repair_and_route(
            source, initial.plan, config=REPAIR, backend=QiskitSabreRouter(coupling, settings),
            scorer=StructuralScorer.from_circuit(source), limits=LIMITS, evaluation_seed=SEED,
        )
        chosen = pipeline.physical
        proposal = checker.validate(chosen.candidate_plan, target_width=initial.plan.active_width)
        pair = StaticPlanMaterializer(source, checker=checker).materialize_pair(
            initial.plan, chosen.candidate_plan
        )
        if not proposal.is_valid or proposal.full_width != pair.full_width or pair.full_width != initial.full_width:
            raise ValueError("Candidate validity or fixed-width verification failed")
        before = common_arm(pair.original, chosen.original_route, reference, bits, distribution, coupling)
        after = common_arm(pair.repaired, chosen.repaired_route, reference, bits, distribution, coupling)
        statuses = {arm[key]["status"] for arm in (before, after)
                    for key in ("materialized_semantic", "routed_semantic")}
        result.update(
            initial_validity=original.as_dict(), proposal_validity=proposal.as_dict(),
            repair={"stop": pipeline.search.stop_reason, "scored": pipeline.search.n_scored,
                    "changed": pipeline.search.changed, "proposal": chosen.candidate_plan.to_dict(),
                    "proposal_signature": chosen.candidate_plan.signature,
                    "proposal_edges": chosen.candidate_plan.reuse_edges,
                    "guard_selection": chosen.selected_source},
            pipeline_timing=pipeline.to_dict()["timing"],
            common_initial=before, common_repair_proposal=after,
            common_guard_selected={"plan_signature": chosen.selected_plan.signature,
                                   "full_width": pair.full_width, **chosen.selected_route.to_dict()},
            proposed_gain={metric: before[metric] - after[metric] for metric in ("swap_count", "routed_depth")},
            guarded_gain={metric: before[metric] - getattr(chosen.selected_route, metric)
                          for metric in ("swap_count", "routed_depth")},
        )
        if reference is None:
            # Preserve the concrete reason on the case instead of comparing empty distributions.
            result["readout_limitation"] = reference_info["reason"]
        if "failed" in statuses:
            raise ValueError("Initial or repaired route failed exact readout")
        result["status"] = "ok" if statuses == {"passed"} else "unverified"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    result["elapsed_sec"] = perf_counter() - start
    return result


def verify_native_sr(source, circuit, report, coupling):
    width = coupling.size()
    if (report["schema_version"] != 1 or report["mode"] != "sr"
            or report["physical_qubits_available"] != width or circuit.num_qubits != width
            or report["original_logical_width"] != source.num_qubits or circuit.num_clbits != source.num_clbits):
        raise ValueError("Native SR dimensions or report schema disagree with the request")
    directed = {tuple(edge) for edge in coupling.get_edges()}
    recorded = {tuple(edge) for edge in report["metric_definitions"]["device"]["coupling_edges"]}
    if directed != recorded:
        raise ValueError("SR report topology disagrees with the requested device")
    allowed = directed | {(b, a) for a, b in directed}
    for item in circuit.data:
        if len(item.qubits) == 2 and tuple(circuit.find_bit(q).index for q in item.qubits) not in allowed:
            raise ValueError("SR emitted a gate off its undirected coupling graph")
    used = sorted({circuit.find_bit(q).index for item in circuit.data for q in item.qubits})
    if used != report["distinct_physical_qubits_used"] or len(used) != report["physical_qubits_used"]:
        raise ValueError("SR reported inconsistent physical occupancy")
    source_counts, native_counts = Counter(source.count_ops()), Counter(circuit.count_ops())
    swaps = report["inserted_swap_count"]
    if (native_counts["swap"] - source_counts["swap"] != swaps or len(report["swap_events"]) != swaps
            or report["depth"] != circuit.depth()):
        raise ValueError("SR emitted inconsistent native SWAP or depth metrics")
    native_counts.subtract({"swap": swaps, "reset": report["reset_count"]})
    if +native_counts != source_counts or any(count < 0 for count in native_counts.values()):
        raise ValueError("SR operation coverage disagrees with source plus reported resets and SWAPs")
    schedule = report["scheduled_input_instruction_indices"]
    positions = [i for i, item in enumerate(source.data) if item.operation.name != "measure"]
    if sorted(schedule) != positions or any(
        [index for index in schedule if q in source.data[index].qubits]
        != [index for index in positions if q in source.data[index].qubits] for q in source.qubits
    ):
        raise ValueError("SR schedule lost operations or changed per-wire dependency order")
    expected_readout = sorted(
        (i, source.find_bit(item.qubits[0]).index, source.find_bit(item.clbits[0]).index)
        for i, item in enumerate(source.data) if item.operation.name == "measure"
    )
    if sorted((e["original_index"], e["logical"], e["classical_bit"])
              for e in report["measurement_events"]) != expected_readout:
        raise ValueError("SR measurement events disagree with the source destinations")
    actual = [(circuit.find_bit(item.qubits[0]).index, circuit.find_bit(item.clbits[0]).index)
              for item in circuit.data if item.operation.name == "measure"]
    if actual != [(e["physical"], e["classical_bit"]) for e in report["measurement_events"]]:
        raise ValueError("SR routed measurements disagree with the native physical trace")


def native_sr(adapter, source, coupling, case, reference, bits, artifacts, reference_info):
    start = perf_counter()
    result = {"status": "failed"}
    try:
        native = adapter.run_native_sr(source, name=f"line{coupling.size()}",
                                       physical_qubits=coupling.size(), coupling_edges=sorted(coupling.get_edges()),
                                       baseline_seed=SEED)
        result.update(native_report=native.report, source_qpy_sha256=native.source_qpy_sha256,
                      routed_qpy_sha256=native.routed_qpy_sha256)
        path = artifacts / f"{case}.qpy"
        path.write_bytes(native.routed_qpy)
        result["local_routed_artifact"] = f"native-routes/{path.name}"
        verify_native_sr(source, native.circuit, native.report, coupling)
        result["native_structure"] = "passed"
        semantic = readout(native.circuit, reference, bits, bv_distribution if case == BV else sr_branch_distribution)
        if reference is None:
            semantic["reason"] = reference_info["reason"]
        result["semantic"] = semantic
        result["status"] = {"passed": "ok", "failed": "failed", "unverified": "unverified"}[semantic["status"]]
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    result["elapsed_sec"] = perf_counter() - start
    return result


def run_case(adapter, dataset, case, row, artifacts):
    shared = {"benchmark_id": case, "role": "cohort" if row is not None else "control"}
    try:
        loaded, provenance = load_source(dataset, case, row)
        original = loaded.circuit
        normalized = normalize_circuit(original)
        source = normalized.circuit
        semantic = asdict(validate_normalization(
            original, normalized, SemanticLimits(max_work=50000, local_checks=512, probe_qubits=14)
        ))
        shared.update(provenance, original_width=original.num_qubits, classical_bits=original.num_clbits,
                      qasm_version=loaded.qasm_version, normalization_semantic=semantic,
                      normalized_sha256=sha256(canonical_bytes(source)).hexdigest())
        if semantic["status"] == "failed":
            raise ValueError("Source normalization failed semantic validation")
        reference, bits, reference_info = readout_reference(original, case)
        shared["reference_readout"] = reference_info
        if case == "sr_routing_with_reuse":
            coupling = make_coupling_map("line", physical_qubits=3)
            common = {level: {"status": "not_applicable", "reason": "Native SR control"} for level in LEVELS}
        else:
            start = perf_counter()
            initial = adapter.generate(source)
            coupling = make_coupling_map("line", physical_qubits=max(2, initial.full_width))
            shared["qs_ingress"] = {
                "active_width": initial.plan.active_width, "full_width": initial.full_width,
                "native_plan": initial.native_record(), "source_qpy_sha256": initial.source_qpy_sha256,
                "canonical_plan": initial.plan.to_dict(), "signature": initial.plan.signature,
                "elapsed_sec": perf_counter() - start,
            }
            distribution = bv_distribution if case == BV else branch_distribution
            common = {level: qs_evaluate(source, initial, coupling, RoutingSettings(optimization_level=level),
                                         reference, bits, distribution, reference_info) for level in LEVELS}
        shared["hardware"] = {"physical_qubits": coupling.size(), "directed_edges": sorted(coupling.get_edges())}
        sr = native_sr(adapter, source, coupling, case, reference, bits, artifacts, reference_info)
        return shared, common, sr
    except CaQRActivityMismatch as exc:
        unsupported = {"status": "rejected", "reason": str(exc), "extra_logical_ids": list(exc.extra_ids)}
        return shared, {level: unsupported for level in LEVELS}, {
            "status": "not_applicable", "reason": "No matched QS budget after ingress rejection",
        }
    except Exception as exc:
        failed = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        return shared, {level: failed for level in LEVELS}, {
            "status": "not_applicable", "reason": "Source or matched hardware unavailable",
        }


def write_report(path, report):
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caqr-root", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if os.getenv("QISKIT_SABRE_ALL_THREADS") or user_config.get_config().get("sabre_all_threads"):
        parser.error("Clear QISKIT_SABRE_ALL_THREADS and sabre_all_threads for the pilot")
    adapter = CaQRAdapter(args.caqr_root)
    if adapter.provenance["gidnet_available"]:
        parser.error("Run this reproducibility audit in an environment without GidNET")
    manifest = MANIFEST.read_bytes()
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, manifest)}
    artifacts = args.out_dir / "native-routes"
    artifacts.mkdir(parents=True, exist_ok=True)
    metadata = {
        "experiment": "EXP-037", "cohort": list(COHORT), "controls": [*CONTROLS, "sr_routing_with_reuse"],
        "manifest_sha256": sha256(manifest).hexdigest(), "generator": adapter.provenance,
        "aster_dependencies": {"qubit-reuse-repair": version("qubit-reuse-repair"),
                               **adapter.provenance["dependencies"]},
        "semantic_protocol": {"input": "ideal all-zero; compare original classical outputs",
                              "tvd_threshold": ATOL, "branch_limit": MAX_BRANCHES, "qubit_limit": MAX_QUBITS,
                              "bv": "terminal statevector for reset-free outputs; density audit at dynamic width <= 4",
                              "extended_sr_branch_limit": SR_EXTENDED_BRANCHES,
                              "extended_sr_qubit_limit": SR_EXTENDED_QUBITS},
    }
    common_rows = {level: [] for level in LEVELS}
    native_rows = []
    for case in (*COHORT, *CONTROLS, "sr_routing_with_reuse"):
        shared, common, sr = run_case(adapter, args.dataset.resolve(), case, rows.get(case), artifacts)
        for level in LEVELS:
            common_rows[level].append({**shared, **common[level]})
        native_rows.append({**shared, **sr})
        print(case, *(f"L{level}={common[level]['status']}" for level in LEVELS), f"SR={sr['status']}",
              flush=True)

    for level, cases in common_rows.items():
        write_report(args.out_dir / f"qs-opt{level}.json", {
            "schema": "aster/qs-caqr-pilot-v1", **metadata,
            "protocol": {"router": RoutingSettings(optimization_level=level).to_dict(),
                         "topology": "bidirectional line", "physical_budget": "max(2, initial full width)",
                         "evaluation_seed": SEED, "sabre_trials": "Qiskit defaults; all-threads disabled",
                         "materializer": "StaticPlanMaterializer", "repair": asdict(REPAIR),
                         "search_limits": asdict(LIMITS), "qs_width_basis": "declared", "qs_target": None,
                         "qs_weights": [1, 1, 1]}, "cases": cases,
        })
    write_report(args.out_dir / "native-sr.json", {
        "schema": "aster/native-sr-caqr-pilot-v1", **metadata,
        "protocol": {"topology": "bidirectional line", "physical_budget": "matched to QS where available",
                     "control_physical_budget": 3, "sr_native_rerouted": False,
                     "optional_original_sabre_baseline_seed": SEED}, "cases": native_rows,
    })
    return int(any(row["status"] == "failed" for cases in common_rows.values() for row in cases)
               or any(row.get("semantic", {}).get("status") == "failed"
                      or row["status"] == "failed" and "native_report" in row for row in native_rows))


if __name__ == "__main__":
    raise SystemExit(main())
