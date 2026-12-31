#!/usr/bin/env python3
"""Replay the frozen EXP-038 cohort for DeCross at one optimization level."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import os
from pathlib import Path
from time import perf_counter

from qiskit import user_config

from audit_t03b_qasm import read_manifest, write_json
from dqcc_pilot_semantics import readout_distribution
from run_dqcc_integration_pilot import CONTROLS, evaluate_common, load_source
from run_qr_map_pilot import ATOL, COHORT, LIMITS, MAX_BRANCHES, MAX_DYNAMIC_QUBITS, MAX_QUBITS, REPAIR, SEED, readout
from run_t03b_dataset import DATASET, MANIFEST
from qubit_reuse_repair import RoutingSettings
from qubit_reuse_repair.adapters import GENERATOR_ADAPTERS
from qubit_reuse_repair.circuits import CircuitError, normalize_circuit, normalized_sha256
from qubit_reuse_repair.compiler.semantic_audit import SemanticLimits, validate_normalization


def run_case(adapter, dataset, name, row, settings):
    result = {"benchmark_id": name, "status": "failed"}
    stage = "load"
    try:
        loaded, identity = load_source(dataset, name, row)
        original = loaded.circuit
        result.update(identity, original_width=original.num_qubits, qasm_version=loaded.qasm_version)
        stage = "normalize"
        normalized = normalize_circuit(original)
        source = normalized.circuit
        result["normalized_sha256"] = normalized_sha256(source)
        result["normalization_semantic"] = asdict(validate_normalization(
            original, normalized, SemanticLimits(max_work=50000, local_checks=512, probe_qubits=14)))
        if result["normalization_semantic"]["status"] == "failed":
            raise ValueError("Source normalization failed semantic validation")

        stage = "generate"
        start = perf_counter()
        initial = adapter.generate(source)
        record = initial.native_record()
        result.update(decross_plan=record, generation_sec=perf_counter() - start)
        stage = "reference_readout"
        bits = sorted(c for _, c in record["source"]["measurements"])
        result["selected_classical_bits"] = bits
        reference = None
        try:
            reference = readout_distribution(original, bits)
            result["reference_readout"] = {"status": "computed", "nonzero_outcomes": sum(p > ATOL for p in reference.values())}
        except ValueError as exc:
            result["reference_readout"] = {"status": "unverified", "reason": str(exc)}

        stage = "native_semantics"
        native = initial.native_circuit
        native_readout = readout(native, reference, bits, readout_distribution)
        result["native_decross"] = {"width": native.num_qubits, "operation_counts": dict(native.count_ops()),
                                    "readout": native_readout}
        stage = "repair_materialize_route"
        # DeCross inputs have all wires terminally measured. The existing strict
        # evaluator applies the same width, routing and readout policy as EXP-038.
        result.update(evaluate_common(source, initial, settings, reference, bits, quantum=None, unmeasured=[]))
        statuses = [native_readout["status"]]
        for arm in ("common_initial", "common_repair_proposal"):
            statuses.extend(result[arm][key]["status"] for key in ("materialized_semantic", "routed_semantic"))
        if "failed" in statuses:
            raise ValueError("An exact classical readout comparison failed")
        result["status"] = "unverified" if "unverified" in statuses else "ok"
    except CircuitError as exc:
        result["status"] = "unsupported" if stage in {"load", "normalize", "generate"} else "failed"
        result["error"] = {"stage": stage, "code": exc.code, "reason": str(exc)}
    except Exception as exc:
        result["error"] = {"stage": stage, "reason": f"{type(exc).__name__}: {exc}"}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--optimization-level", type=int, required=True, choices=(2, 3))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if os.getenv("QISKIT_SABRE_ALL_THREADS") or user_config.get_config().get("sabre_all_threads"):
        parser.error("Clear QISKIT_SABRE_ALL_THREADS and sabre_all_threads to use default SABRE trial counts")
    adapter = GENERATOR_ADAPTERS["DeCross"]()
    settings = RoutingSettings(optimization_level=args.optimization_level)
    manifest = MANIFEST.read_bytes()
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, manifest)}
    cohort = [*COHORT, *CONTROLS]
    report = {"schema": "aster/decross-pilot-v1", "experiment": "EXP-040", "cohort": cohort,
              "manifest_sha256": sha256(manifest).hexdigest(), "generator": adapter.provenance, "mode": "default",
              "common_protocol": {"router": settings.to_dict(), "topology": "bidirectional line",
                                  "physical_budget": "max(2, initial full reuse width)", "routing_seed": SEED,
                                  "supplied_initial_layout": None, "supplied_basis_gates": None,
                                  "sabre_trials": "Qiskit defaults", "search": asdict(REPAIR), "limits": asdict(LIMITS),
                                  "require_terminal_measurement": True},
              "semantic_protocol": {"input": "all_zero", "atol": ATOL, "max_qubits": MAX_QUBITS,
                                    "max_branches": MAX_BRANCHES, "max_dynamic_classical_qubits": MAX_DYNAMIC_QUBITS},
              "cases": []}
    for name in cohort:
        case = run_case(adapter, args.dataset.resolve(), name, rows.get(name), settings)
        report["cases"].append(case)
        print(name, case["status"], case.get("error", ""), flush=True)
    write_json(args.out, report)
    return int(any(case["status"] == "failed" for case in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
