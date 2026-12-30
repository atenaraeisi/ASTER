#!/usr/bin/env python3
"""Reproduce the fixed EXP-035 QR-Map pilot from ASTER's T-03 v2 dataset."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from time import perf_counter

from qiskit import qasm3, user_config

from audit_t03b_qasm import include_policy, read_manifest
from run_t03b_dataset import DATASET, MANIFEST
from qubit_reuse_repair import (
    QiskitSabreRouter, RepairConfig, RoutingSettings, SearchLimits, StaticPlanMaterializer,
    StructuralScorer, make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.adapters import GENERATOR_ADAPTERS
from qubit_reuse_repair.circuits import canonical_bytes, normalize_circuit, parse_qasm
from qubit_reuse_repair.compiler.semantic_audit import (
    SemanticLimits, exact_classical_distribution, total_variation_distance, validate_normalization,
)

# The five existing T-03B QASM2 pilot cases plus its graph-state control.
COHORT = (
    "qasmbench__deutsch_n2__6e8b9b278d17",
    "qasmbench__bell_n4__9cd82db3c7f1",
    "qasmbench__wstate_n3__301fb3f3ce83",
    "qasmbench__adder_n10__485a03faa769",
    "qasmbench__bv_n14__fc9f8de911f6",
    "mqtbench__graphstate_indep_opt0_8__55b1f3bd5dab",
)
REPAIR = RepairConfig(search_policy="structural_beam", model="none", max_depth=3, budget=120,
                      beam_width=5, search_seed=2026, final_selection="route_guarded")
LIMITS = SearchLimits()
SETTINGS = RoutingSettings(optimization_level=1)
SEED = 200
QISKIT_VERSION = "2.5.2"
MAX_QUBITS = 14
MAX_BRANCHES = 256
ATOL = 1e-9


def exact(circuit, bits):
    return exact_classical_distribution(circuit, output_bits=bits, max_qubits=MAX_QUBITS,
                                        max_branches=MAX_BRANCHES)


def readout(circuit, reference, bits):
    if reference is None:
        return {"status": "unverified", "reason": "No reference readout distribution"}
    try:
        distance = total_variation_distance(reference, exact(circuit, bits))
    except ValueError as exc:
        return {"status": "unverified", "reason": str(exc)}
    return {"status": "passed" if distance <= ATOL else "failed", "total_variation_distance": distance}


def native_run(adapter, source, initial, reference, bits):
    start = perf_counter()
    result = {}
    try:
        native = adapter.generate(source, native_routing_seed=SEED)
        record = native.native_record()
        result["qr_map_plan"] = record
        if native.plan != initial.plan or native.full_width != initial.full_width:
            raise ValueError("native run changed the initial plan or width")
        # Native QR-Map uses basic routing at level zero on its own linear slots.
        result["native_pipeline_sec"] = perf_counter() - start
        routed = qasm3.loads(native.native_routed_qasm3)
        observed_swaps = int(routed.count_ops().get("swap", 0))
        if observed_swaps != record["routing"]["explicit_swap_count"]:
            raise ValueError("reloaded native QASM3 SWAP count differs from QR-Map metadata")
        result.update(status="ok", width=native.full_width, swap_count=observed_swaps,
                      routed_depth=routed.depth(), semantic=readout(routed, reference, bits))
    except Exception as exc:
        result.update(status="failed", error=f"{type(exc).__name__}: {exc}")
    result["elapsed_sec"] = perf_counter() - start
    return result


def common_arm(materialized, observation, reference, bits, budget):
    if observation.circuit.num_qubits != budget:
        raise ValueError("routed circuit width differs from the declared physical budget")
    return {
        "width": materialized.full_width,
        "routed_physical_width": observation.circuit.num_qubits,
        "materialized_semantic": readout(materialized.circuit, reference, bits),
        "routed_semantic": readout(observation.circuit, reference, bits),
        **observation.to_dict(),
    }


def run_case(adapter, dataset, row):
    start = perf_counter()
    stage = "load"
    result = {"benchmark_id": row["benchmark_id"], "family": row["family_id"], "status": "failed",
              "original_width": int(row["num_qubits"]), "dataset_relative_path": row["dataset_relative_path"]}
    try:
        raw = (dataset / row["dataset_relative_path"]).read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != row["sha256"]:
            raise ValueError("raw SHA-256 differs from T-03 manifest")
        includes = include_policy(dataset, row, "small")
        loaded = parse_qasm(raw, include_files=includes)
        original = loaded.circuit
        if original.num_qubits != result["original_width"]:
            raise ValueError("parsed width differs from T-03 manifest")
        result.update(raw_sha256=digest, includes=[asdict(item) for item in loaded.includes])

        stage = "normalize"
        normalized = normalize_circuit(original)
        source = normalized.circuit
        result["normalized_sha256"] = sha256(canonical_bytes(source)).hexdigest()
        limits = SemanticLimits(max_work=50000, local_checks=512, probe_qubits=14)
        result["normalization_semantic"] = asdict(validate_normalization(original, normalized, limits))
        if result["normalization_semantic"]["status"] == "failed":
            raise ValueError("source normalization failed semantic validation")
        bits = tuple(range(original.num_clbits))
        reference = None
        try:
            if not any(item.operation.name == "measure" for item in original.data):
                raise ValueError("Source has no measured outputs")
            reference = exact(original, bits)
            result["reference_readout"] = {"status": "computed", "outcomes": len(reference)}
        except ValueError as exc:
            result["reference_readout"] = {"status": "unverified", "reason": str(exc)}

        stage = "generate"
        t0 = perf_counter()
        initial = adapter.generate(source)
        result.update(initial_qr_map_width=initial.full_width, initial_plan_signature=initial.plan.signature,
                      qr_map_plan=initial.native_record(), generation_sec=perf_counter() - t0)

        stage = "repair_materialize_route"
        budget = max(2, initial.full_width)
        coupling = make_coupling_map("line", physical_qubits=budget)
        result["common_hardware"] = {"physical_qubits": budget, "directed_edges": sorted(coupling.get_edges())}
        pipeline = repair_and_route(
            source, initial.plan, config=REPAIR, backend=QiskitSabreRouter(coupling, SETTINGS),
            scorer=StructuralScorer.from_circuit(source), limits=LIMITS, evaluation_seed=SEED,
        )
        chosen = pipeline.physical
        result["pipeline_timing"] = {
            "search_time_sec": pipeline.search_time_sec,
            "materialization_time_sec": pipeline.materialization_time_sec,
            "physical_selection_time_sec": pipeline.physical_selection_time_sec,
        }
        result["repair"] = {"stop": pipeline.search.stop_reason, "scored": pipeline.search.n_scored,
                            "changed": pipeline.search.changed, "guard_selection": chosen.selected_source,
                            "candidate_signature": chosen.candidate_plan.signature,
                            "candidate_plan": chosen.candidate_plan.to_dict()}

        stage = "verify_width_and_readout"
        t0 = perf_counter()
        pair = StaticPlanMaterializer(source).materialize_pair(initial.plan, chosen.candidate_plan)
        if pair.full_width != initial.full_width:
            raise ValueError("ASTER materializer changed the QR-Map full width")
        result["repaired_width"] = pair.repaired.full_width
        before = common_arm(pair.original, chosen.original_route, reference, bits, budget)
        after = common_arm(pair.repaired, chosen.repaired_route, reference, bits, budget)
        result.update(
            common_initial=before, common_repair_proposal=after,
            common_guard_selected={"width": pair.full_width, **chosen.selected_route.to_dict(),
                                   "plan_signature": chosen.selected_plan.signature},
            proposed_gain={key: before[key] - after[key] for key in ("swap_count", "routed_depth")},
            semantic_audit_sec=perf_counter() - t0,
        )
        statuses = [arm[key]["status"] for arm in (before, after)
                    for key in ("materialized_semantic", "routed_semantic")]
        if "failed" in statuses:
            raise ValueError("ASTER common arm failed exact readout comparison")
        result["status"] = "ok" if all(status == "passed" for status in statuses) else "unverified"
    except Exception as exc:
        result["error"] = {"stage": stage, "reason": f"{type(exc).__name__}: {exc}"}
    result["aster_elapsed_sec"] = perf_counter() - start
    if "qr_map_plan" in result:
        result["native_qr_map"] = native_run(adapter, source, initial, reference, bits)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qr-map-root", type=Path, required=True)
    parser.add_argument("--qr-map-python", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if version("qiskit") != QISKIT_VERSION:
        parser.error(f"EXP-035 is pinned to Qiskit {QISKIT_VERSION}")
    if os.getenv("QISKIT_SABRE_ALL_THREADS") or user_config.get_config().get("sabre_all_threads"):
        parser.error("EXP-035 uses default SABRE trial counts. Clear QISKIT_SABRE_ALL_THREADS and sabre_all_threads.")
    adapter = GENERATOR_ADAPTERS["QR-Map"](args.qr_map_root, args.qr_map_python)
    manifest = MANIFEST.read_bytes()
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, manifest)}
    report = {
        "schema": "aster/qr-map-pilot-v1",
        "cohort": list(COHORT),
        "manifest_sha256": sha256(manifest).hexdigest(),
        "generator": adapter.provenance,
        "aster_python": platform.python_version(),
        "aster_dependencies": {name: version(name) for name in (
            "qiskit", "qiskit-qasm3-import", "networkx", "jsonschema", "numpy", "scipy", "rustworkx",
            "dill", "stevedore", "typing-extensions", "openqasm3", "antlr4-python3-runtime",
            "attrs", "jsonschema-specifications", "referencing", "rpds-py",
        )},
        "common_protocol": {
            "materializer": "StaticPlanMaterializer", "router": SETTINGS.to_dict(),
            "topology": "bidirectional line", "physical_budget": "max(2, initial QR-Map full width)",
            "initial_layout": "Qiskit level-1 layout pipeline with no supplied placement",
            "sabre_trials": "Qiskit 2.5.2 defaults with sabre_all_threads disabled",
            "paired_routing_seed": SEED, "repair": asdict(REPAIR), "search_limits": asdict(LIMITS),
        },
        "native_protocol": {"routing_method": "basic", "optimization_level": 0, "seed": SEED,
                            "placement": "identity slot order on a width-sized line"},
        "semantic_protocol": {"inputs": "ideal all-zero and original classical output marginal",
                              "max_qubits": MAX_QUBITS, "max_branches": MAX_BRANCHES, "tvd_limit": ATOL},
        "cases": [],
    }
    for name in COHORT:
        case = run_case(adapter, args.dataset.resolve(), rows[name])
        report["cases"].append(case)
        print(name, case["status"], case.get("error", ""), flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return int(any(case["status"] == "failed"
                   or case.get("native_qr_map", {}).get("status") == "failed"
                   or case.get("native_qr_map", {}).get("semantic", {}).get("status") == "failed"
                   for case in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
