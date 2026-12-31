#!/usr/bin/env python3
"""Run fixed EXP-038 DQCC MRV arms at one Qiskit optimization level."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import os
from pathlib import Path
from time import perf_counter

from qiskit import user_config

from audit_t03b_qasm import include_policy, read_manifest, write_json
from dqcc_pilot_semantics import (
    MAX_MIXED_QUBITS, MAX_QUANTUM_OUTPUTS, quantum_marginal, quantum_readout, readout_distribution,
)
from qr_map_pilot_readout import MAX_DYNAMIC_QUBITS
from run_qr_map_pilot import ATOL, COHORT, LIMITS, MAX_BRANCHES, MAX_QUBITS, REPAIR, SEED, common_arm, readout
from run_t03b_dataset import DATASET, MANIFEST
from qubit_reuse_repair import (
    DQCCAdapter, QiskitSabreRouter, RoutingSettings, StaticPlanMaterializer, make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.circuits import CircuitError, normalize_circuit, normalized_sha256, parse_qasm
from qubit_reuse_repair.compiler.semantic_audit import SemanticLimits, validate_normalization


# EXP-037's three controls and SR routing control, plus two ingress rejection probes.
CONTROLS = {
    "sparse_qasm3": (b'OPENQASM 3.0; include "stdgates.inc"; qubit[7] q; bit[3] c; '
                     b'h q[1]; cx q[1],q[4]; x q[6]; '
                     b'c[2] = measure q[6]; c[1] = measure q[4]; c[0] = measure q[1];'),
    "measurement_only": (b'OPENQASM 3.0; include "stdgates.inc"; qubit[3] q; bit[2] c; '
                         b'h q[1]; c[0] = measure q[1]; c[1] = measure q[2];'),
    "unmeasured": (b'OPENQASM 2.0; include "qelib1.inc"; qreg q[3]; '
                   b'h q[0]; cx q[0],q[1]; x q[2];'),
    "sr_routing_with_reuse": (b'OPENQASM 2.0; include "qelib1.inc"; qreg q[4]; creg c[4]; '
                              b'ry(pi/3) q[0]; h q[1]; cx q[0],q[1]; cx q[0],q[1]; '
                              b'h q[2]; cx q[1],q[2]; h q[3]; cx q[0],q[3]; measure q -> c;'),
    "unsupported_gate": (b'OPENQASM 3.0; include "stdgates.inc"; qubit[2] q; bit[2] c; '
                         b'h q[0]; cp(pi/3) q[0],q[1]; c = measure q;'),
    "unsupported_mid_wire_measurement": (b'OPENQASM 2.0; include "qelib1.inc"; qreg q[1]; creg c[1]; '
                                         b'measure q[0] -> c[0]; h q[0];'),
}


def load_source(dataset, name, row):
    if row is None:
        raw = CONTROLS[name]
        return parse_qasm(raw), {"raw_sha256": sha256(raw).hexdigest(), "fixture": name}
    raw = (dataset / row["dataset_relative_path"]).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != row["sha256"]:
        raise ValueError("Raw SHA-256 differs from the benchmark manifest")
    policies = include_policy(dataset, row, "small")
    loaded = parse_qasm(raw, include_files=policies)
    if loaded.circuit.num_qubits != int(row["num_qubits"]):
        raise ValueError("Parsed width differs from the benchmark manifest")
    includes = [{**asdict(item), **({"provider": policies[item.name].path.relative_to(dataset).as_posix()}
                                  if item.name in policies else {})} for item in loaded.includes]
    return loaded, {"raw_sha256": digest, "dataset_relative_path": row["dataset_relative_path"],
                    "includes": includes, "family": row["family_id"]}


def evaluate_common(source, initial, settings, reference, bits, quantum, unmeasured):
    coupling = make_coupling_map("line", physical_qubits=max(2, initial.full_width))
    pipeline = repair_and_route(source, initial.plan, config=REPAIR, backend=QiskitSabreRouter(coupling, settings),
                                limits=LIMITS, evaluation_seed=SEED, require_terminal_measurement=True)
    search, selected = pipeline.search, pipeline.physical
    pair = StaticPlanMaterializer(source, require_terminal_measurement=True).materialize_pair(initial.plan, search.selected)
    if pair.full_width != initial.full_width:
        raise ValueError("ASTER materialization changed the initial full width")

    def arm(materialized, observation):
        data = common_arm(materialized, observation, reference, bits, readout_distribution, coupling)
        if not bits:
            data["materialized_semantic"] = data["routed_semantic"] = {"status": "not_applicable"}
        data["active_width"] = materialized.active_width
        data["materialized_quantum"] = quantum_readout(materialized.circuit, quantum, unmeasured,
                                                      materialized.logical_to_physical)
        data["routed_quantum"] = quantum_readout(observation.circuit, quantum, unmeasured,
                                                materialized.logical_to_physical)
        return data

    before = arm(pair.original, selected.original_route)
    after = arm(pair.repaired, selected.repaired_route)
    proposal_gains = {key: before[key] - after[key] for key in ("swap_count", "routed_depth")}
    return {"common_hardware": {"physical_qubits": coupling.size(), "directed_edges": sorted(coupling.get_edges())},
            "common_initial": before, "common_repair_proposal": after, "proposed_gain": proposal_gains,
            "repair": {"scored": search.n_scored, "changed": search.changed, "stop": search.stop_reason,
                       "selected_source": selected.selected_source, "selected_signature": selected.selected_plan.signature,
                       "selected_metrics": selected.selected_route.to_dict(),
                       "proposal": search.selected.to_dict(), "proposal_signature": search.selected.signature,
                       "search_time_sec": pipeline.search_time_sec,
                       "materialization_time_sec": pipeline.materialization_time_sec,
                       "physical_selection_time_sec": pipeline.physical_selection_time_sec}}


def run_case(adapter, dataset, name, row, settings):
    result = {"benchmark_id": name, "status": "failed"}
    stage = "load"
    try:
        loaded, identity = load_source(dataset, name, row)
        result.update(identity)
        stage = "normalize"
        original = loaded.circuit
        normalized = normalize_circuit(original)
        source = normalized.circuit
        result["normalized_sha256"] = normalized_sha256(source)
        result["normalization_semantic"] = asdict(validate_normalization(
            original, normalized, SemanticLimits(max_work=50000, local_checks=512, probe_qubits=14)))
        if result["normalization_semantic"]["status"] == "failed":
            raise ValueError("Source normalization failed semantic validation")
        stage = "generate"
        start = perf_counter()
        initial = adapter.generate(source, verify_reference=True)
        record = initial.native_record()
        result.update(dqcc_plan=record, reference_parity=initial.reference_audit, generation_sec=perf_counter() - start)
        stage = "readout_reference"
        bits = sorted(c for _, c in record["source"]["measurements"])
        unmeasured = sorted(set(range(original.num_qubits)) - {q for q, _ in record["source"]["measurements"]})
        result["selected_classical_bits"] = bits
        result["unmeasured_logical_qubits"] = unmeasured
        reference = quantum = None
        if bits:
            try:
                reference = readout_distribution(original, bits)
                result["reference_readout"] = {"status": "computed", "nonzero_outcomes": sum(p > ATOL for p in reference.values())}
            except ValueError as exc:
                result["reference_readout"] = {"status": "unverified", "reason": str(exc)}
        if unmeasured:
            try:
                quantum = quantum_marginal(original, unmeasured)
                result["reference_quantum"] = {"status": "computed"}
            except ValueError as exc:
                result["reference_quantum"] = {"status": "unverified", "reason": str(exc)}
        stage = "native_semantics"
        native = initial.native_circuit
        native_readout = readout(native, reference, bits, readout_distribution) if bits else {"status": "not_applicable"}
        native_quantum = quantum_readout(native, quantum, unmeasured, record["native"]["logical_to_slot"])
        result["native_dqcc"] = {"width": native.num_qubits, "operation_counts": dict(native.count_ops()),
                                 "readout": native_readout, "quantum": native_quantum}
        semantic_statuses = [native_readout["status"], native_quantum["status"]]
        if initial.plan is None:
            result["status"] = "failed" if "failed" in semantic_statuses else "unsupported"
            result["error"] = {"stage": "import", "reason": record["aster"]["reason"]}
            return result

        stage = "repair_materialize_route"
        result.update(evaluate_common(source, initial, settings, reference, bits, quantum, unmeasured))
        for arm in ("common_initial", "common_repair_proposal"):
            semantic_statuses.extend(result[arm][key]["status"] for key in
                                     ("materialized_semantic", "routed_semantic", "materialized_quantum", "routed_quantum"))
        if "failed" in semantic_statuses:
            raise ValueError("An exact readout or unmeasured-output comparison failed")
        result["status"] = "unverified" if "unverified" in semantic_statuses else "ok"
    except CircuitError as exc:
        result["status"] = "unsupported" if stage in {"load", "normalize", "generate"} else "failed"
        result["error"] = {"stage": stage, "code": exc.code, "reason": str(exc)}
    except Exception as exc:
        result["error"] = {"stage": stage, "reason": f"{type(exc).__name__}: {exc}"}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dqcc-root", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--optimization-level", type=int, required=True, choices=(2, 3))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if os.getenv("QISKIT_SABRE_ALL_THREADS") or user_config.get_config().get("sabre_all_threads"):
        parser.error("Clear QISKIT_SABRE_ALL_THREADS and sabre_all_threads to use default SABRE trial counts")
    adapter = DQCCAdapter(args.dqcc_root)
    settings = RoutingSettings(optimization_level=args.optimization_level)
    manifest = MANIFEST.read_bytes()
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, manifest)}
    cohort = [*COHORT, *CONTROLS]
    report = {"schema": "aster/dqcc-pilot-v1", "experiment": "EXP-038", "cohort": cohort,
              "manifest_sha256": sha256(manifest).hexdigest(), "generator": adapter.provenance,
              "aster_package": version("qubit-reuse-repair"),
              "common_protocol": {"router": settings.to_dict(), "topology": "bidirectional line",
                                  "physical_budget": "max(2, initial full reuse width)", "routing_seed": SEED,
                                  "supplied_initial_layout": None, "supplied_basis_gates": None,
                                  "sabre_trials": "Qiskit defaults", "search": asdict(REPAIR), "limits": asdict(LIMITS),
                                  "require_terminal_measurement": True},
              "semantic_protocol": {"input": "all_zero", "atol": ATOL, "max_qubits": MAX_QUBITS,
                                    "max_branches": MAX_BRANCHES, "max_dynamic_classical_qubits": MAX_DYNAMIC_QUBITS,
                                    "max_mixed_qubits": MAX_MIXED_QUBITS, "max_quantum_outputs": MAX_QUANTUM_OUTPUTS},
              "cases": []}
    for name in cohort:
        case = run_case(adapter, args.dataset.resolve(), name, rows.get(name), settings)
        report["cases"].append(case)
        print(name, case["status"], case.get("error", ""), flush=True)
    write_json(args.out, report)
    return int(any(case["status"] == "failed" for case in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
