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

from qiskit import __version__ as qiskit_version, qasm3, user_config

from audit_t03b_qasm import include_policy, read_manifest
from qr_map_pilot_readout import (
    MAX_DYNAMIC_QUBITS, MAX_READOUT_BITS, MAX_TERMINAL_QUBITS, dynamic_distribution, terminal_distribution,
)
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
SEED = 200
PILOT_QISKIT = {1: "2.5.2", 2: "2.6.3", 3: "2.6.3"}
BV = "qasmbench__bv_n14__fc9f8de911f6"
MAX_QUBITS = 14
MAX_BRANCHES = 256
ATOL = 1e-9


def branch_distribution(circuit, bits):
    return exact_classical_distribution(circuit, output_bits=bits, max_qubits=MAX_QUBITS,
                                        max_branches=MAX_BRANCHES)


def readout(circuit, reference, bits, distribution):
    if reference is None:
        return {"status": "unverified", "reason": "No reference readout distribution"}
    try:
        distance = total_variation_distance(reference, distribution(circuit, bits))
    except ValueError as exc:
        return {"status": "unverified", "reason": str(exc)}
    return {"status": "passed" if distance <= ATOL else "failed", "total_variation_distance": distance,
            "method": distribution.__name__}


def native_run(adapter, source, initial, reference, bits, distribution):
    start = perf_counter()
    result = {}
    try:
        native = adapter.generate(source, native_routing_seed=SEED)
        record = native.native_record()
        result["qr_map_plan"] = record
        if native.plan != initial.plan or {k: v for k, v in record.items() if k != "routing"} != initial.native_record():
            raise ValueError("native routing changed the exported initial plan or layout")
        routing = record["routing"]
        expected_edges = []
        if native.full_width >= 2:
            path = make_coupling_map("line", physical_qubits=native.full_width)
            expected_edges = [list(edge) for edge in sorted(path.get_edges())]
        if (routing["seed"] != SEED or routing["method"] != "basic"
                or routing["site_count"] != native.full_width
                or routing["initial_slot_to_site"] != list(range(native.full_width))
                or routing["coupling_edges"] != expected_edges):
            raise ValueError("native QR-Map routing differs from the declared diagnostic protocol")
        result["initial_envelope_matches_taper_only"] = True
        # Native QR-Map uses basic routing at level zero on its own linear slots.
        result["native_pipeline_sec"] = perf_counter() - start
        routed = qasm3.loads(native.native_routed_qasm3)
        observed_swaps = int(routed.count_ops().get("swap", 0))
        if observed_swaps != routing["explicit_swap_count"]:
            raise ValueError("reloaded native QASM3 SWAP count differs from QR-Map metadata")
        result.update(status="ok", width=native.full_width, swap_count=observed_swaps,
                      routed_depth=routed.depth(), semantic=readout(routed, reference, bits, distribution))
    except Exception as exc:
        result.update(status="failed", error=f"{type(exc).__name__}: {exc}")
    result["elapsed_sec"] = perf_counter() - start
    return result


def common_arm(materialized, observation, reference, bits, distribution, coupling):
    routed = observation.circuit
    if materialized.circuit.layout is not None:
        raise ValueError("common router input already carries a physical layout")
    if routed.num_qubits != coupling.size():
        raise ValueError("routed circuit width differs from the declared physical budget")
    edges = set(coupling.get_edges())
    if any(tuple(routed.find_bit(q).index for q in item.qubits) not in edges
           for item in routed.data if len(item.qubits) == 2 and item.operation.name != "barrier"):
        raise ValueError("common route contains a two-qubit operation off the coupling map")
    layout = routed.layout
    return {
        "width": materialized.full_width,
        "routed_physical_width": routed.num_qubits,
        "routed_layout": {"initial_virtual_to_physical": layout.initial_index_layout(filter_ancillas=True),
                          "final_virtual_to_physical": layout.final_index_layout(filter_ancillas=True)}
        if layout is not None else None,
        "materialized_semantic": readout(materialized.circuit, reference, bits, distribution),
        "routed_semantic": readout(routed, reference, bits, distribution),
        **observation.to_dict(),
    }


def run_case(adapter, dataset, row, settings):
    start = perf_counter()
    stage = "load"
    result = {"benchmark_id": row["benchmark_id"], "family": row["family_id"], "status": "failed",
              "original_width": int(row["num_qubits"]), "dataset_relative_path": row["dataset_relative_path"]}
    wide_audit = settings.optimization_level >= 2 and row["benchmark_id"] == BV
    reference_method = terminal_distribution if wide_audit else branch_distribution
    distribution = dynamic_distribution if wide_audit else branch_distribution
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
        include_records = []
        for item in loaded.includes:
            receipt = asdict(item)
            if item.name in includes:
                receipt["provider"] = includes[item.name].path.relative_to(dataset).as_posix()
            include_records.append(receipt)
        result.update(raw_sha256=digest, includes=include_records)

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
            reference = reference_method(original, bits)
            result["reference_readout"] = {"status": "computed", "method": reference_method.__name__,
                                           "outcomes": len(reference)}
            if wide_audit:
                most_likely = max(reference, key=reference.get)
                result["reference_readout"]["most_likely_output"] = {
                    "classical_index_order": most_likely, "probability": reference[most_likely],
                }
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
            source, initial.plan, config=REPAIR, backend=QiskitSabreRouter(coupling, settings),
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
        before = common_arm(pair.original, chosen.original_route, reference, bits, distribution, coupling)
        after = common_arm(pair.repaired, chosen.repaired_route, reference, bits, distribution, coupling)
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
        result["native_qr_map"] = native_run(adapter, source, initial, reference, bits, distribution)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qr-map-root", type=Path, required=True)
    parser.add_argument("--qr-map-python", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--optimization-level", type=int, choices=tuple(PILOT_QISKIT), default=1,
                        help="Historical level 1 on Qiskit 2.5.2, or audit levels 2 and 3 on Qiskit 2.6.3")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    expected_qiskit = PILOT_QISKIT[args.optimization_level]
    if qiskit_version != expected_qiskit or version("qiskit") != expected_qiskit:
        parser.error(f"Pilot level {args.optimization_level} requires Qiskit {expected_qiskit}, "
                     f"found imported version {qiskit_version}")
    if os.getenv("QISKIT_SABRE_ALL_THREADS") or user_config.get_config().get("sabre_all_threads"):
        parser.error("EXP-035 uses default SABRE trial counts. Clear QISKIT_SABRE_ALL_THREADS and sabre_all_threads.")
    adapter = GENERATOR_ADAPTERS["QR-Map"](args.qr_map_root, args.qr_map_python)
    settings = RoutingSettings(optimization_level=args.optimization_level)
    manifest = MANIFEST.read_bytes()
    rows = {row["benchmark_id"]: row for row in read_manifest(MANIFEST, manifest)}
    report = {
        "schema": "aster/qr-map-pilot-v2",
        "experiment": "EXP-035" if args.optimization_level == 1 else "EXP-036",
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
            "materializer": "StaticPlanMaterializer", "router": settings.to_dict(),
            "topology": "bidirectional line", "physical_budget": "max(2, initial QR-Map full width)",
            "supplied_initial_layout": None, "supplied_basis_gates": None,
            "sabre_trials": f"Qiskit {expected_qiskit} defaults with sabre_all_threads disabled",
            "paired_routing_seed": SEED, "repair": asdict(REPAIR), "search_limits": asdict(LIMITS),
        },
        "native_protocol": {"routing_method": "basic", "optimization_level": 0, "seed": SEED,
                            "placement": "identity slot order on a width-sized line"},
        "semantic_protocol": {"inputs": "ideal all-zero and original classical output marginal",
                              "max_qubits": MAX_QUBITS, "max_branches": MAX_BRANCHES, "tvd_limit": ATOL},
        "cases": [],
    }
    if args.optimization_level >= 2:
        report["semantic_protocol"]["bv_full_distribution"] = {
            "benchmark_id": BV, "source": "terminal statevector marginal",
            "native_and_common": "unnormalized density matrices grouped by selected readout",
            "max_terminal_qubits": MAX_TERMINAL_QUBITS, "max_dynamic_qubits": MAX_DYNAMIC_QUBITS,
            "max_output_bits": MAX_READOUT_BITS,
        }
    for name in COHORT:
        case = run_case(adapter, args.dataset.resolve(), rows[name], settings)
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
