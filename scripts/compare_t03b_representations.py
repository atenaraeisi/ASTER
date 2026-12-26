#!/usr/bin/env python3
"""Measure representation differences for explicitly selected variants of one circuit."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import importlib
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import networkx as nx

from qubit_reuse_repair import (CaQRChainsAdapter, QiskitSabreRouter, ReusePlan,
                                ReuseValidityChecker, RoutingSettings, StaticPlanMaterializer,
                                StructuralFeatureExtractor, make_coupling_map)
from qubit_reuse_repair.circuits import POLICY_VERSION, circuit_from_canonical, parse_qasm
from qubit_reuse_repair.circuits.normalization import circuit_metrics, check_static_source
from qubit_reuse_repair.compiler import lower_resets_to_measure_x
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


def describe_circuit(circuit):
    check_static_source(circuit)
    checker = ReuseValidityChecker(circuit)
    extractor = StructuralFeatureExtractor(circuit)
    dependencies = []
    for source, node in checker.candidate_inputs.items():
        reachable = nx.descendants(checker.candidate_graph, node)
        dependencies.extend((source, target) for target, output in checker.candidate_outputs.items()
                            if output in reachable)
    legal = [(a, b) for a in sorted(checker.active_qubits) for b in sorted(checker.active_qubits)
             if checker.is_boundary_legal(a, b)]
    interactions = Counter(extractor.twoq_pairs)
    result = dict(metrics=asdict(circuit_metrics(circuit)), active_qubits=sorted(checker.active_qubits),
                  dag_nodes=checker.original_graph.number_of_nodes(),
                  dag_edges=checker.original_graph.number_of_edges(),
                  logical_input_output_dependencies=sorted(dependencies), legal_reuse_boundaries=legal,
                  ordered_interactions=[[a, b, count] for (a, b), count in sorted(interactions.items())])
    return result, checker, extractor


def describe_plan(source, checker, extractor, plan, router, seed, audit_readout=False):
    import qiskit

    verdict = checker.validate(plan)
    stages = dict(plan_validation="passed" if verdict.is_valid else "invalid_plan",
                  materialization="not_run", routing="not_run")
    result = dict(chains=plan.chains, signature=plan.signature, validity=verdict.as_dict(), stages=stages)
    if not verdict.is_valid:
        return result
    try:
        features = extractor.extract(plan)
        result["structural_features"] = {name: value if math.isfinite(value) else None
                                         for name, value in features.items()}
    except Exception as exc:
        result["structural_feature_error"] = f"{type(exc).__name__}: {exc}"
    start = perf_counter()
    try:
        materializer = StaticPlanMaterializer(source, checker=checker)
        compiled = materializer.materialize(plan)
    except Exception as exc:
        stages["materialization"] = "failed"
        result["materialization_error"] = f"{type(exc).__name__}: {exc}"
        return result
    finally:
        result["materialization_seconds"] = perf_counter() - start
    stages["materialization"] = "passed"
    try:
        depth = compiled.circuit.depth()
        lowered_depth = None
        if qiskit.__version__ == "0.45.3" or not compiled.emitted_reset_count:
            lowered_depth = lower_resets_to_measure_x(compiled.circuit).depth()
        else:
            result["norm_depth_reason"] = "Legacy conditional reset lowering requires Qiskit 0.45.3"
        result["depth_features"] = dict(logical_depth=depth, norm_depth=lowered_depth)
        result["materialized_depth"] = depth
    except Exception as exc:
        result["depth_feature_error"] = f"{type(exc).__name__}: {exc}"
    result["materialized_width"] = compiled.full_width
    if audit_readout:
        result["materialized_readout"] = compare_readout(source, compiled.circuit)
    if router is not None:
        try:
            result["routing"] = router.route(compiled.circuit, seed=seed).to_dict()
            stages["routing"] = "passed"
        except Exception as exc:
            stages["routing"] = "failed"
            result["routing_error"] = f"{type(exc).__name__}: {exc}"
    else:
        stages["routing"] = "disabled"
    return result


def compare_readout(source, materialized):
    """Compare ideal |0…0> readout with bounded branching."""
    if (source.num_qubits > 8 or max(len(source.data), len(materialized.data)) > 512
            or not any(item.operation.name == "measure" for item in source.data)):
        return {"status": "unverified", "reason": "Outside the bounded readout check"}
    try:
        output_bits = tuple(range(source.num_clbits))
        before = exact_classical_distribution(source, output_bits=output_bits, max_branches=4096)
        after = exact_classical_distribution(materialized, output_bits=output_bits, max_branches=4096)
    except ValueError as exc:
        return {"status": "unverified", "reason": str(exc)}
    tvd = total_variation_distance(before, after)
    return {"status": "passed_ideal_readout" if tvd <= 1e-9 else "failed", "tvd": tvd}


def compare_to(reference, variant):
    result = {
        "semantic_equivalence": "not_assessed",
        "metric_deltas": {key: value - reference["metrics"][key]
                          for key, value in variant["metrics"].items()},
        "dag_node_delta": variant["dag_nodes"] - reference["dag_nodes"],
        "dag_edge_delta": variant["dag_edges"] - reference["dag_edges"],
    }
    for field in ("logical_input_output_dependencies", "legal_reuse_boundaries", "ordered_interactions"):
        before, after = {tuple(row) for row in reference[field]}, {tuple(row) for row in variant[field]}
        result[field] = dict(added=sorted(after - before), removed=sorted(before - after))
    if "plan" in reference and "plan" in variant:
        before, after = reference["plan"], variant["plan"]
        result["plan_signature_changed"] = before["signature"] != after["signature"]
        if "materialized_width" in before and "materialized_width" in after:
            result["width_delta"] = after["materialized_width"] - before["materialized_width"]
        if "structural_features" in before and "structural_features" in after:
            baseline_features = before["structural_features"]
            result["structural_feature_deltas"] = {
                name: (value - baseline_features[name]
                       if value is not None and baseline_features[name] is not None else None)
                for name, value in after["structural_features"].items()
            }
        if "depth_features" in before and "depth_features" in after:
            result["depth_feature_deltas"] = {
                name: (value - before["depth_features"][name]
                       if value is not None and before["depth_features"][name] is not None else None)
                for name, value in after["depth_features"].items()
            }
        if "routing" in before and "routing" in after:
            result["routing_deltas"] = {name: after["routing"][name] - before["routing"][name]
                                        for name in ("swap_count", "routed_depth", "routing_time_sec")}
    return result


def describe_variant(path, plan_path, include_dirs, qs, target_qubits, router, seed, audit_readout=False):
    start = perf_counter()
    stages = dict.fromkeys(("load", "describe", "plan_input", "plan_validation", "materialization", "routing"),
                           "not_run")
    record = {"path": str(path), "status": "ok", "stages": stages}
    stage = "load"
    try:
        raw = path.read_bytes()
        provenance = {"input_sha256": sha256(raw).hexdigest()}
        record["variant_provenance"] = provenance
        if path.suffix.lower() == ".json":
            source = circuit_from_canonical(raw)
            provenance.update(format="aster_canonical", policy=POLICY_VERSION,
                              normalized_sha256=provenance["input_sha256"])
        else:
            loaded = parse_qasm(raw, include_dirs=include_dirs)
            source = loaded.circuit
            provenance.update(format="openqasm", qasm_version=loaded.qasm_version,
                              parser=loaded.parser, parser_version=loaded.parser_version,
                              includes=[asdict(item) for item in loaded.includes])
        stages["load"] = "passed"
        record["load_seconds"] = perf_counter() - start
        stage = "describe"
        description, checker, extractor = describe_circuit(source)
        record.update(description)
        stages["describe"] = "passed"

        stage = "plan_input"
        plan_start = perf_counter()
        if plan_path is not None:
            record["plan_provenance"] = {"kind": "explicit", "path": str(plan_path)}
            plan_raw = plan_path.read_bytes()
            record["plan_provenance"]["input_sha256"] = sha256(plan_raw).hexdigest()
            try:
                plan = ReusePlan.from_json(plan_raw.decode("utf-8-sig"))
            except (TypeError, ValueError) as exc:
                stages["plan_input"] = "invalid_plan"
                record.update(status="invalid_plan", error=f"{type(exc).__name__}: {exc}")
                return record
        elif qs is not None:
            record["plan_provenance"] = {"kind": "caqr_qs", "target_qubits": target_qubits}
            plan = CaQRChainsAdapter().generate(source, qs, target_qubits=target_qubits)
        else:
            stages["plan_input"] = "disabled"
            return record
        stages["plan_input"] = "passed"
        record["plan_provenance"]["plan_sha256"] = plan.signature
        record["plan_seconds"] = perf_counter() - plan_start
        stage = "plan_validation"
        record["plan"] = describe_plan(source, checker, extractor, plan, router, seed, audit_readout)
        stages.update(record["plan"]["stages"])
        for checked_stage in ("plan_validation", "materialization", "routing"):
            if stages[checked_stage] == "invalid_plan":
                record["status"] = "invalid_plan"
                break
            if stages[checked_stage] == "failed":
                record["status"] = f"{checked_stage}_failed"
                break
    except Exception as exc:
        stages[stage] = "failed"
        record.update(status=f"{stage}_failed", error=f"{type(exc).__name__}: {exc}")
    finally:
        record["wall_seconds"] = perf_counter() - start
    return record


def named_paths(values, parser):
    result = {}
    for value in values:
        name, separator, path = value.partition("=")
        if not name or not separator or not path or name in result:
            parser.error(f"Expected a unique NAME=PATH: {value}")
        result[name] = Path(path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", action="append", required=True, help="NAME=QASM or canonical JSON")
    parser.add_argument("--plan", action="append", default=[], help="NAME=explicit plan JSON for that variant")
    parser.add_argument("--include-dir", type=Path, action="append", default=[])
    parser.add_argument("--reference", required=True, help="Variant name for reported differences")
    parser.add_argument("--caqr-root", type=Path, help="Reference repository, requires Qiskit 0.45.3")
    parser.add_argument("--target-qubits", type=int, help="Common requested declared width for CaQR")
    parser.add_argument("--route-line-width", type=int, help="Enable the existing SABRE router on a fixed line")
    parser.add_argument("--seed", type=int, default=200)
    parser.add_argument("--audit-readout", action="store_true", help="Check bounded ideal materialized readout")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    variants, plans = named_paths(args.variant, parser), named_paths(args.plan, parser)
    if args.reference not in variants or plans.keys() - variants.keys():
        parser.error("Reference and plan names must match variant names")
    if args.out.resolve() in {path.resolve() for path in (*variants.values(), *plans.values())}:
        parser.error("Output must be separate from every input")
    if args.target_qubits is not None and not args.caqr_root:
        parser.error("--target-qubits requires --caqr-root")

    import qiskit
    qs = None
    generator_provenance = None
    if args.caqr_root:
        if qiskit.__version__ != "0.45.3":
            parser.error("Use Qiskit 0.45.3 with reference QS-CaQR")
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(args.caqr_root.resolve()))
        qs = importlib.import_module("caqr.modes.qs")
        # Record the reference source used by the in-memory bridge and QS.
        functions = (qs.run_qs_caqr, qs.find_qubit_reuse_pairs, qs.modify_circuit, qs.build_reuse_map)
        paths = {Path(function.__code__.co_filename).resolve() for function in functions}
        generator_provenance = {str(path): sha256(path.read_bytes()).hexdigest() for path in sorted(paths)}
    router = None
    if args.route_line_width is not None:
        router = QiskitSabreRouter(make_coupling_map("line", physical_qubits=args.route_line_width),
                                  RoutingSettings())

    records = {
        name: describe_variant(path, plans.get(name), args.include_dir, qs, args.target_qubits, router, args.seed,
                               args.audit_readout)
        for name, path in variants.items()
    }

    baseline = records[args.reference]
    differences = {name: compare_to(baseline, row) for name, row in records.items()
                   if name != args.reference and "metrics" in baseline and "metrics" in row}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(dict(reference=args.reference, variants=records, differences=differences,
                       semantic_equivalence="not_assessed", caqr_source_sha256=generator_provenance,
                       qiskit_version=qiskit.__version__, target_qubits=args.target_qubits,
                       routing=(None if router is None else dict(
                           topology="line", width=args.route_line_width, seed=args.seed,
                           settings=router.settings.to_dict()))),
                  stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
