#!/usr/bin/env python3
"""Task T-01: Non-invasive search speed profiler for ASTER (v1-baseline).

Measures SearchEngine.run() across 6 pilot_cases/CaQR_162 circuits using two passes:
  Pass 1: Exclusive stack-aware wrapper timing (time.perf_counter_ns) across 4 buckets:
    1. neighbor_gen_and_allowed: iter_mutation_deltas, dedup, Mutation.materialize,
       and CompatibilityIndex.legal_boundary (allowed[a][b] checks).
    2. cycle_and_validity: PreparedPlan.__init__, closure_of, candidate_allowed,
       and ReuseValidityChecker.validate (outside StaticPlanMaterializer).
    3. materialization_and_depth: StaticPlanMaterializer.materialize,
       normalize_reset_for_depth, and QuantumCircuit.depth().
    4. features_and_scoring: StructuralFeatureExtractor.extract,
       MaterializerRawFeatureProvider.__call__ (non-materialization overhead),
       and MaterializerDeltaRidge.score.
    (Residual SearchEngine.run time is tracked as search_loop_overhead.)
  Pass 2: Clean cProfile hotspot pass on gcm_h6 (unwrapped SearchEngine.run).

Strictly read-only with respect to src/qubit_reuse_repair/ and tests/.
"""
from __future__ import annotations

import argparse
import cProfile
from collections import defaultdict
import functools
import io
import json
from pathlib import Path
import pstats
import sys
import time
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

CIRCUITS: list[tuple[str, str]] = [
    ("gcm_h6", "ex_qasmbench_medium_gcm_h6_2519fdb644"),
    ("swap_test_n25", "ex_qasmbench_medium_swap_test_n25_45649f6f4a"),
    ("dnn_n16", "ex_qasmbench_medium_dnn_n16_c194be8740"),
    ("multiply_n13", "multiply_n13"),
    ("rd84_142", "rd84_142"),
    ("bigadder_n18", "ex_qasmbench_medium_bigadder_n18_097ac44672"),
]

DEFAULT_CHECKPOINT = ROOT / "pilot_models" / "swap_count_one_step_MATERIALIZER.json"
CASE_DIR = ROOT / "pilot_cases" / "CaQR_162"

BUCKET_ORDER = (
    "neighbor_gen_and_allowed",
    "cycle_and_validity",
    "materialization_and_depth",
    "features_and_scoring",
    "search_loop_overhead",
)


class ExclusiveBucketTimer:
    """Stack-based exclusive nanosecond timer to eliminate nested double-counting."""

    def __init__(self) -> None:
        self.totals_ns: dict[str, int] = defaultdict(int)
        self.call_counts: dict[str, int] = defaultdict(int)
        self.sub_totals_ns: dict[str, int] = defaultdict(int)
        self.sub_counts: dict[str, int] = defaultdict(int)
        self._stack: list[tuple[str, int]] = []

    def enter(self, bucket: str) -> None:
        now = time.perf_counter_ns()
        if self._stack:
            parent_bucket, parent_start = self._stack[-1]
            self.totals_ns[parent_bucket] += now - parent_start
        self.call_counts[bucket] += 1
        self._stack.append((bucket, now))

    def exit(self, bucket: str) -> None:
        now = time.perf_counter_ns()
        top_bucket, start = self._stack.pop()
        if top_bucket != bucket:
            raise RuntimeError(f"Bucket stack mismatch: expected {bucket}, got {top_bucket}")
        self.totals_ns[bucket] += now - start
        if self._stack:
            parent_bucket, _ = self._stack[-1]
            self._stack[-1] = (parent_bucket, now)

    def current_bucket(self) -> str | None:
        return self._stack[-1][0] if self._stack else None

    def record_sub_ns(self, name: str, elapsed_ns: int) -> None:
        self.sub_totals_ns[name] += elapsed_ns
        self.sub_counts[name] += 1


class PatchRegistry:
    """Temporarily monkey-patches target callables and always restores originals."""

    def __init__(self) -> None:
        self._restores: list[tuple[Any, str, Any]] = []

    def wrap(self, target: Any, attr: str, wrapper_factory: Callable[[Callable[..., Any]], Callable[..., Any]]) -> None:
        orig = getattr(target, attr)
        self._restores.append((target, attr, orig))
        setattr(target, attr, wrapper_factory(orig))

    def restore_all(self) -> None:
        for target, attr, orig in reversed(self._restores):
            setattr(target, attr, orig)
        self._restores.clear()


def _wrap_bucket(timer: ExclusiveBucketTimer, bucket: str, sub_name: str | None = None):
    def factory(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            timer.enter(bucket)
            t0 = time.perf_counter_ns() if sub_name is not None else 0
            try:
                return fn(*args, **kwargs)
            finally:
                if sub_name is not None:
                    timer.record_sub_ns(sub_name, time.perf_counter_ns() - t0)
                timer.exit(bucket)
        return wrapped
    return factory


def _build_search_components(qasm_path: Path, plan_path: Path, checkpoint_path: Path):
    from qiskit import QuantumCircuit
    from qubit_reuse_repair import (
        Objective,
        RepairConfig,
        ReusePlan,
        SearchEngine,
        SearchLimits,
        SearchPolicy,
        StaticPlanMaterializer,
        StructuralFeatureExtractor,
        ValidityAwareEngine,
    )
    from qubit_reuse_repair.features.materializer_raw import MaterializerRawFeatureProvider
    from qubit_reuse_repair.search.materializer_ridge import MaterializerDeltaRidge

    source = QuantumCircuit.from_qasm_file(str(qasm_path))
    original = ReusePlan.from_json(plan_path.read_text(encoding="utf-8-sig"))

    t_setup0 = time.perf_counter_ns()
    validator = ValidityAwareEngine.from_circuit(source)
    materializer = StaticPlanMaterializer(source, checker=validator.checker)
    extractor = StructuralFeatureExtractor(source)
    provider = MaterializerRawFeatureProvider(source, materializer=materializer, extractor=extractor)
    scorer = MaterializerDeltaRidge.from_file(checkpoint_path, provider, objective="swap_count")
    cfg = RepairConfig(
        objective=Objective.SWAP_COUNT,
        search_policy=SearchPolicy.RANDOM_BEAM,
        model="ridge",
        max_depth=5,
        budget=120,
        beam_width=5,
        search_seed=2026,
    )
    limits = SearchLimits(
        per_parent_keep=40,
        max_attempts_per_operator=180,
        raw_attempt_budget=2400,
    )
    engine = SearchEngine(validator, cfg, scorer, limits=limits)
    setup_ns = time.perf_counter_ns() - t_setup0
    return source, original, engine, setup_ns


def run_pass1_circuit(label: str, stem: str, checkpoint_path: Path) -> dict[str, Any]:
    from qiskit import QuantumCircuit
    from qubit_reuse_repair.compiler.static import StaticPlanMaterializer
    from qubit_reuse_repair.features import legacy_reset, materializer_raw
    from qubit_reuse_repair.features.materializer_raw import MaterializerRawFeatureProvider
    from qubit_reuse_repair.features.structural import StructuralFeatureExtractor
    from qubit_reuse_repair.search.materializer_ridge import MaterializerDeltaRidge
    from qubit_reuse_repair.validity.checker import ReuseValidityChecker
    from qubit_reuse_repair.validity.closure import CompatibilityIndex
    from qubit_reuse_repair.validity.mutations import Mutation
    from qubit_reuse_repair.validity.neighbors import PreparedPlan

    qasm_path = CASE_DIR / f"{stem}.qasm"
    plan_path = CASE_DIR / f"{stem}.plan.json"
    source, original, engine, setup_ns = _build_search_components(qasm_path, plan_path, checkpoint_path)

    timer = ExclusiveBucketTimer()
    patches = PatchRegistry()

    # Bucket 1: neighbor_gen_and_allowed
    patches.wrap(PreparedPlan, "scan", _wrap_bucket(timer, "neighbor_gen_and_allowed"))
    patches.wrap(CompatibilityIndex, "legal_boundary", _wrap_bucket(timer, "neighbor_gen_and_allowed", "legal_boundary_incl"))
    patches.wrap(Mutation, "materialize", _wrap_bucket(timer, "neighbor_gen_and_allowed", "mutation_materialize_incl"))

    # Bucket 2: cycle_and_validity
    patches.wrap(PreparedPlan, "__init__", _wrap_bucket(timer, "cycle_and_validity", "prepared_init_incl"))
    patches.wrap(CompatibilityIndex, "closure_of", _wrap_bucket(timer, "cycle_and_validity", "closure_of_incl"))
    patches.wrap(CompatibilityIndex, "candidate_allowed", _wrap_bucket(timer, "cycle_and_validity", "candidate_allowed_incl"))

    def wrap_validate(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            if timer.current_bucket() == "materialization_and_depth":
                t0 = time.perf_counter_ns()
                try:
                    return fn(*args, **kwargs)
                finally:
                    timer.record_sub_ns("mat_internal_validate_incl", time.perf_counter_ns() - t0)
            timer.enter("cycle_and_validity")
            t0 = time.perf_counter_ns()
            try:
                return fn(*args, **kwargs)
            finally:
                timer.record_sub_ns("outer_checker_validate_incl", time.perf_counter_ns() - t0)
                timer.exit("cycle_and_validity")
        return wrapped

    patches.wrap(ReuseValidityChecker, "validate", wrap_validate)

    # Bucket 3: materialization_and_depth
    patches.wrap(StaticPlanMaterializer, "materialize", _wrap_bucket(timer, "materialization_and_depth", "static_materialize_incl"))
    patches.wrap(materializer_raw, "normalize_reset_for_depth", _wrap_bucket(timer, "materialization_and_depth", "normalize_reset_incl"))
    patches.wrap(legacy_reset, "normalize_reset_for_depth", _wrap_bucket(timer, "materialization_and_depth"))

    def wrap_depth(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            if timer.current_bucket() == "features_and_scoring":
                timer.enter("materialization_and_depth")
                t0 = time.perf_counter_ns()
                try:
                    return fn(*args, **kwargs)
                finally:
                    timer.record_sub_ns("qc_depth_incl", time.perf_counter_ns() - t0)
                    timer.exit("materialization_and_depth")
            return fn(*args, **kwargs)
        return wrapped

    patches.wrap(QuantumCircuit, "depth", wrap_depth)

    # Bucket 4: features_and_scoring
    patches.wrap(MaterializerDeltaRidge, "score", _wrap_bucket(timer, "features_and_scoring"))
    patches.wrap(MaterializerRawFeatureProvider, "__call__", _wrap_bucket(timer, "features_and_scoring"))
    patches.wrap(StructuralFeatureExtractor, "extract", _wrap_bucket(timer, "features_and_scoring", "structural_extract_incl"))

    try:
        timer.enter("search_loop_overhead")
        t_run0 = time.perf_counter_ns()
        res = engine.run(original)
        total_search_ns = time.perf_counter_ns() - t_run0
        timer.exit("search_loop_overhead")
    finally:
        patches.restore_all()

    accounted_ns = sum(timer.totals_ns[b] for b in BUCKET_ORDER)
    buckets_ms = {b: timer.totals_ns[b] / 1e6 for b in BUCKET_ORDER}
    buckets_pct = {b: (100.0 * timer.totals_ns[b] / accounted_ns if accounted_ns else 0.0) for b in BUCKET_ORDER}

    return {
        "circuit": label,
        "stem": stem,
        "qasm_path": str(qasm_path),
        "plan_path": str(plan_path),
        "declared_qubits": int(source.num_qubits),
        "active_qubits": int(original.n_active_qubits),
        "active_width": int(original.active_width),
        "reuse_edges": len(original.reuse_edges),
        "source_ops": len(source.data),
        "setup_ms": setup_ns / 1e6,
        "total_search_ms": total_search_ns / 1e6,
        "accounted_ms": accounted_ns / 1e6,
        "buckets_ms": buckets_ms,
        "buckets_pct": buckets_pct,
        "call_counts": {k: int(v) for k, v in timer.call_counts.items()},
        "sub_totals_ms": {k: v / 1e6 for k, v in timer.sub_totals_ns.items()},
        "sub_counts": {k: int(v) for k, v in timer.sub_counts.items()},
        "n_scored": int(res.n_scored),
        "n_valid_accepted": int(res.n_valid_accepted),
        "raw_attempts": int(res.raw_attempts),
        "reached_depth": int(res.reached_depth),
        "stop_reason": str(res.stop_reason),
        "changed": bool(res.changed),
        "selected_score": [float(x) for x in res.selected_score],
        "rejection_counts": dict(res.rejection_counts),
    }


def run_pass2_cprofile(label: str, stem: str, checkpoint_path: Path, top_n: int = 25) -> dict[str, Any]:
    qasm_path = CASE_DIR / f"{stem}.qasm"
    plan_path = CASE_DIR / f"{stem}.plan.json"
    _, original, engine, _ = _build_search_components(qasm_path, plan_path, checkpoint_path)

    pr = cProfile.Profile()
    t0 = time.perf_counter_ns()
    pr.enable()
    res = engine.run(original)
    pr.disable()
    elapsed_ms = (time.perf_counter_ns() - t0) / 1e6

    buf_tottime = io.StringIO()
    ps_tot = pstats.Stats(pr, stream=buf_tottime).sort_stats("tottime")
    ps_tot.print_stats(top_n)

    buf_cumtime = io.StringIO()
    ps_cum = pstats.Stats(pr, stream=buf_cumtime).sort_stats("cumtime")
    ps_cum.print_stats(top_n)

    return {
        "circuit": label,
        "cprofile_wall_ms": elapsed_ms,
        "n_scored": int(res.n_scored),
        "raw_attempts": int(res.raw_attempts),
        "tottime_table": buf_tottime.getvalue(),
        "cumtime_table": buf_cumtime.getvalue(),
    }


def format_summary_table(rows: list[dict[str, Any]]) -> str:
    header = (
        "| Circuit | Active Q / Width / Edges | Total Search (ms) | "
        "B1: Neighbor & `allowed` | B2: Cycle & Validity | "
        "B3: Materialization & Depth | B4: Features & Scoring | Loop Overhead | "
        "`n_scored` / `raw_attempts` | Stop Reason |"
    )
    sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"
    lines = [header, sep]
    for r in rows:
        bm = r["buckets_ms"]
        bp = r["buckets_pct"]
        lines.append(
            f"| `{r['circuit']}` "
            f"| {r['active_qubits']} / {r['active_width']} / {r['reuse_edges']} "
            f"| {r['total_search_ms']:.1f} "
            f"| {bm['neighbor_gen_and_allowed']:.1f} ({bp['neighbor_gen_and_allowed']:.1f}%) "
            f"| {bm['cycle_and_validity']:.1f} ({bp['cycle_and_validity']:.1f}%) "
            f"| {bm['materialization_and_depth']:.1f} ({bp['materialization_and_depth']:.1f}%) "
            f"| {bm['features_and_scoring']:.1f} ({bp['features_and_scoring']:.1f}%) "
            f"| {bm['search_loop_overhead']:.1f} ({bp['search_loop_overhead']:.1f}%) "
            f"| {r['n_scored']} / {r['raw_attempts']} "
            f"| `{r['stop_reason']}` |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--cprofile-circuit", type=str, default="gcm_h6")
    parser.add_argument("--top-n", type=int, default=25)
    parser.add_argument("--json-out", type=Path, default=None,
                        help="Optional path to dump raw JSON profiling output.")
    args = parser.parse_args(argv)

    pass1_rows = []
    for label, stem in CIRCUITS:
        print(f"[Pass 1] Profiling {label} ({stem})...", flush=True)
        row = run_pass1_circuit(label, stem, args.checkpoint)
        pass1_rows.append(row)

    print("\n=== PASS 1: EXCLUSIVE BUCKET TIMING SUMMARY ===")
    print(format_summary_table(pass1_rows))

    print("\n=== PASS 1: DETAILED REJECTION & SUB-TIMING BREAKDOWN ===")
    for r in pass1_rows:
        print(
            f"- {r['circuit']}: setup={r['setup_ms']:.1f} ms, ops={r['source_ops']}, "
            f"depth={r['reached_depth']}, valid_accepted={r['n_valid_accepted']}, "
            f"rejections={r['rejection_counts']}, sub_ms={ {k: round(v, 2) for k, v in r['sub_totals_ms'].items()} }, "
            f"sub_counts={r['sub_counts']}"
        )

    cprof_target = next((pair for pair in CIRCUITS if pair[0] == args.cprofile_circuit), None)
    if cprof_target is None:
        raise ValueError(f"Unknown cProfile target: {args.cprofile_circuit}")
    print(f"\n[Pass 2] Running cProfile on {cprof_target[0]}...", flush=True)
    pass2 = run_pass2_cprofile(cprof_target[0], cprof_target[1], args.checkpoint, top_n=args.top_n)
    print(f"=== PASS 2: cProfile ({pass2['circuit']}, wall={pass2['cprofile_wall_ms']:.1f} ms) ===")
    print("--- Sorted by tottime ---")
    print(pass2["tottime_table"])
    print("--- Sorted by cumtime ---")
    print(pass2["cumtime_table"])

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps({"pass1": pass1_rows, "pass2": pass2}, indent=2),
            encoding="utf-8",
        )
        print(f"Wrote JSON output to {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
