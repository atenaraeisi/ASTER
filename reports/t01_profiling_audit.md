# Task T-01: Code Audit & Search Speed Profiling Report

- **Branch:** `audit/t01-profiling` (baseline `v1-baseline`, no modifications to `src/` or `tests/`)
- **Environment:** Python `3.12.10`, Qiskit `0.45.3`, NetworkX `3.6.1` (`caqr-qiskit045-env`)
- **Profiling Script:** [`scripts/profile_t01_search.py`](../scripts/profile_t01_search.py)
- **Search Configuration:** `RepairConfig(objective=swap_count, search_policy=random_beam, model="ridge", max_depth=5, budget=120, beam_width=5, search_seed=2026)`, `SearchLimits(per_parent_keep=40, max_attempts_per_operator=180, raw_attempt_budget=2400)`, checkpoint [`pilot_models/swap_count_one_step_MATERIALIZER.json`](../pilot_models/swap_count_one_step_MATERIALIZER.json)

---

## Executive Summary

1. **Part 1 (Bitset Reachability Cache on Edge Deletion): Safe — No Stale-Reachability Bug.**
   `PreparedPlan._fast_status` does not attempt incremental edge deletion on a cached parent closure. Instead, on each distinct `mutation.removed` set, it calls `CompatibilityIndex.closure_of(self.base_edges - mutation.removed)`, which rebuilds the bitset closure from the immutable zero-reuse baseline `self.reach0` and returns new tuples without mutating cached bitsets.
2. **Part 2 (`allowed[a][b]` Matrix Usage): Blind Deterministic Enumeration + Post-Hoc Rejection.**
   `CompatibilityIndex.__init__` precomputes `self.allowed` and `self.allowed_mask`, but `self.allowed_mask` is completely unused across the repository. `iter_mutation_deltas` enumerates `(i, j, a, b)` cuts/insertions blindly in fixed lexicographic order, and `PreparedPlan.scan` checks `legal_boundary` post-hoc after incrementing `stats["attempted"]`. Across the 6 benchmark circuits, **62.6%–75.3%** of raw attempts are rejected post-hoc as `fast_reject_illegal_boundary` (up to **90.9%** total rejections when including `same_plan`, `duplicate`, and `dependency_cycle`), starving sparse/dense plans such as `dnn_n16` (`n_scored = 3`, `no_new_candidates`) and exhausting `raw_attempt_budget` on `gcm_h6` (`n_scored = 103 / 120`).
3. **Part 3 (Runtime Bottleneck): Circuit Materialization (`StaticPlanMaterializer` + Reset Lowering) Dominates (58.9%–78.9%), Followed by Full-DAG `nx.DiGraph.copy()` Validation (9.5%–32.6%).**
   On `gcm_h6`, `SearchEngine.run` takes **22,589.0 ms**:
   - **17,818.5 ms (78.9%)** is spent in **Bucket 3 (Materialization & Depth)** purely to compute 2 scalar depth features (`logical_depth`, `norm_depth`) for 104 distinct plans (`~171.3 ms/plan`), including **2,812.1 ms** of redundant internal `checker.validate()` calls inside `StaticPlanMaterializer.materialize`.
   - **4,495.8 ms (19.9%)** is spent in **Bucket 2 (Cycle & Validity)**, **99.8%** of which (`4,486.3 ms`) is `ReuseValidityChecker.validate()` copying the 3,149-node `original_graph` (`nx.DiGraph.copy()`) and running `nx.is_directed_acyclic_graph()` on already-checked survivors (`full_reject = 0` across all 6 circuits). By contrast, the bitset cycle check (`closure_of` + `candidate_allowed`) takes only **8.15 ms** total on `gcm_h6` (**0.036%** of search time).

---

## Part 1: Code Audit — Bitset Reachability Cache on Edge Deletion

**Verdict: Safe (No stale-reachability false positives on edge deletion).**

### Exact Code Trace
1. **Immutable zero-edge reachability (`self.reach0`):**
   In `src/qubit_reuse_repair/validity/closure.py`, `CompatibilityIndex.__init__` (lines 19–40) computes `self.reach0` once from `checker.original_graph` with zero reuse edges and stores it as an immutable `tuple[int, ...]`.
2. **Non-mutating edge addition (`_add_edge`):**
   `CompatibilityIndex._add_edge(reach, a, b)` (`src/qubit_reuse_repair/validity/closure.py`, lines 50–61) creates a fresh list `nxt = list(reach)` (line 57), updates bitmasks, and returns `tuple(nxt)` (line 61). Input tuples are never mutated.
3. **Full recomputation on surviving edges (`closure_of`):**
   `CompatibilityIndex.closure_of(edges)` (`src/qubit_reuse_repair/validity/closure.py`, lines 63–71) always resets `state = self.reach0` (line 64) and adds only the edges present in `edges` via `_add_edge` (lines 65–71).
4. **Per-parent, per-`removed`-set caching (`PreparedPlan`):**
   - `PreparedPlan.__init__` (`src/qubit_reuse_repair/validity/neighbors.py`, lines 39–51) allocates a fresh `self._closure_without: dict[frozenset, tuple[int, ...]] = {}` (line 50) per parent plan. Because `self.base_edges` is fixed for a `PreparedPlan` instance and `_fast_status` asserts `mutation.removed.issubset(self.base_edges)` (line 54), the cache key `mutation.removed` uniquely determines `self.base_edges - mutation.removed`.
   - In `PreparedPlan._fast_status` (`src/qubit_reuse_repair/validity/neighbors.py`, lines 53–69), on a cache miss (`if mutation.removed not in self._closure_without:`, line 61), it calls `self.engine.index.closure_of(self.base_edges - mutation.removed)` (line 62) and stores the resulting immutable tuple in `self._closure_without[mutation.removed]` (line 65).
   - It then passes `closure_without=self._closure_without[mutation.removed]` to `CompatibilityIndex.candidate_allowed` (`src/qubit_reuse_repair/validity/closure.py`, lines 76–95, line 88), which adds only `mutation.added` onto that reduced-edge closure (lines 91–94).
5. **Runtime verification across all 6 circuits:**
   `PreparedPlan.scan` cross-checks every fast-surviving neighbor with `ReuseValidityChecker.validate` (`src/qubit_reuse_repair/validity/neighbors.py`, lines 105–108), raising `AssertionError` on any mismatch. Across all 6 profiled circuits, `full_reject == 0` with zero mismatches.

*(Note: Recomputing `closure_of(base_edges - mutation.removed)` from `reach0` on every distinct `removed` key is functionally safe, though on `gcm_h6` it is actually cheap — `4.91 ms` across 145 calls — compared to `ReuseValidityChecker.validate`.)*

---

## Part 2: Code Audit — `allowed[a][b]` Matrix Usage

**Verdict: Blind deterministic lexicographic enumeration + post-hoc `allowed` rejection.**

### Exact Code Trace
1. **Unused `allowed_mask`:**
   `CompatibilityIndex.__init__` (`src/qubit_reuse_repair/validity/closure.py`, lines 41–44) constructs both `self.allowed` (2D tuple of `bool`) and `self.allowed_mask` (per-row bitmask of legal successors, lines 43–44). Repo-wide search confirms `allowed_mask` is **never read anywhere** in `src/`, `tests/`, or `scripts/`.
2. **Blind move enumeration (`iter_mutation_deltas`):**
   - `SearchEngine.run` (`src/qubit_reuse_repair/search/beam.py`, lines 137–150) calls `prepared.scan(op, max_attempts=min(caps.max_attempts_per_operator, available))` (lines 146–147), where `SearchLimits` defaults to `max_attempts_per_operator=180` and `raw_attempt_budget=2400` (`src/qubit_reuse_repair/search/beam.py`, lines 23–28).
   - `PreparedPlan.scan` (`src/qubit_reuse_repair/validity/neighbors.py`, lines 71–111) iterates deterministically over `iter_mutation_deltas(self.parent, operator)` (`src/qubit_reuse_repair/validity/mutations.py`, lines 44–84) and breaks once `index >= max_attempts` (`neighbors.py`, line 84).
   - Neither `"suffix_swap"` (`mutations.py`, lines 47–59) nor `"chain_transfer"` (`mutations.py`, lines 60–82) consults `allowed` or `allowed_mask` to prune illegal `(predecessor, successor)` pairs or skip no-op cuts.
3. **Post-hoc rejection consumes the attempt budget:**
   - Every raw delta increments `stats["attempted"]` (`neighbors.py`, line 86) **before** filtering `same_plan` (lines 90–92), `_seen` duplicates (lines 93–95), or `_fast_status` (lines 97–100).
   - Inside `PreparedPlan._fast_status` (`neighbors.py`, lines 59–60), `self.engine.index.legal_boundary(a, b)` (`closure.py`, lines 46–47) checks `self.allowed[self.pos[a]][self.pos[b]]` post-hoc for every edge in `mutation.added` and rejects via `fast_reject_illegal_boundary`.

### Effect on Dense Reuse Plans (e.g., DQCC plans with `n_scored = 0`)
- In dense reuse plans (longer chains and tightly constrained dependency DAGs where most entries in `allowed` are `False`), `suffix_swap` requires up to 2 new edges and `chain_transfer` requires up to 3 new edges (`(src[a-1], src[a+1])`, `(dst[b-1], q)`, `(q, dst[b])`, `mutations.py`, lines 74–81) to be simultaneously legal and acyclic.
- Because `iter_mutation_deltas` scans deterministically in `(i, j, a, b)` order starting from chain `0`, `max_attempts_per_operator=180` is spent on `same_plan`, `duplicate`, and `illegal_boundary` rejections within the first few chain pairs (or even the first 1–2 qubits of chain `0` under `chain_transfer`).
- When all 360 root attempts fail post-hoc, `pool` and `layer` remain empty and `SearchEngine.run` terminates at depth 1 with `stop_reason="no_new_candidates"` and `n_scored = 0` (`beam.py`, lines 185–188), even when valid neighbors exist later in the enumeration order.
- This behavior is directly observed in the profiling data below on `dnn_n16` (`1,184` raw attempts -> `264` `same_plan`, `136` `duplicate`, `648` `illegal_boundary`, `128` `dependency_cycle` -> only `8` accepted neighbors, `n_scored = 3`, `stop_reason = "no_new_candidates"`) and `gcm_h6` (`1,806 / 2,400` = `75.3%` `illegal_boundary`, exhausting `raw_attempt_budget` before reaching `budget=120`).

---

## Part 3: Search Runtime Profiling

### Selected Circuits (`pilot_cases/CaQR_162/`)
1. **`gcm_h6`**: `ex_qasmbench_medium_gcm_h6_2519fdb644.qasm` / `.plan.json` (13 active qubits, width 7, 6 reuse edges, 3,149 ops)
2. **`swap_test_n25`**: `ex_qasmbench_medium_swap_test_n25_45649f6f4a.qasm` / `.plan.json` (25 active qubits, width 8, 17 reuse edges, 39 ops)
3. **`dnn_n16`**: `ex_qasmbench_medium_dnn_n16_c194be8740.qasm` / `.plan.json` (16 active qubits, width 12, 4 reuse edges, 2,032 ops)
4. **`multiply_n13`**: `multiply_n13.qasm` / `.plan.json` (13 active qubits, width 8, 5 reuse edges, 119 ops)
5. **`rd84_142`**: `rd84_142.qasm` / `.plan.json` (15 active qubits, width 9, 6 reuse edges, 343 ops)
6. **`bigadder_n18`**: `ex_qasmbench_medium_bigadder_n18_097ac44672.qasm` / `.plan.json` (18 active qubits, width 16, 2 reuse edges, 21 ops)

*(Note: `adr4_197.plan.json` and `misex1_241.plan.json` have singleton-only plans with 0 reuse edges, so `rd84_142` and `bigadder_n18` were selected as the 2 additional medium circuits with active reuse.)*

### Pass 1: Exclusive Timing Breakdown Across the 4 Buckets

Pass 1 uses a stack-based exclusive `time.perf_counter_ns()` wrapper in [`scripts/profile_t01_search.py`](../scripts/profile_t01_search.py) so nested calls pause outer buckets with zero double-counting:
- **B1 (`neighbor_gen_and_allowed`)**: `PreparedPlan.scan` (delta enumeration, `_seen` dedup, `Mutation.materialize`) + `CompatibilityIndex.legal_boundary`.
- **B2 (`cycle_and_validity`)**: `PreparedPlan.__init__`, `CompatibilityIndex.closure_of`, `CompatibilityIndex.candidate_allowed`, and `ReuseValidityChecker.validate` (called from `SearchEngine.run`, `PreparedPlan.__init__`, and `PreparedPlan.scan`).
- **B3 (`materialization_and_depth`)**: `StaticPlanMaterializer.materialize` (including its internal `self.checker.validate` call), `normalize_reset_for_depth`, and `QuantumCircuit.depth()`.
- **B4 (`features_and_scoring`)**: `StructuralFeatureExtractor.extract`, `MaterializerRawFeatureProvider.__call__` dict packaging, and `MaterializerDeltaRidge.score`.

| Circuit | Active Q / Width / Edges | Ops | Total Search (ms) | B1: Neighbor & `allowed` | B2: Cycle & Validity | B3: Materialization & Depth | B4: Features & Scoring | Loop Overhead | `n_scored` / `raw_attempts` | Stop Reason |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `gcm_h6` | 13 / 7 / 6 | 3,149 | 22,589.0 | 47.7 (0.2%) | 4,495.8 (19.9%) | 17,818.5 (78.9%) | 218.6 (1.0%) | 8.4 (0.0%) | 103 / 2400 | `raw_attempt_budget` |
| `swap_test_n25` | 25 / 8 / 17 | 39 | 661.9 | 37.5 (5.7%) | 161.3 (24.4%) | 390.0 (58.9%) | 68.1 (10.3%) | 5.0 (0.8%) | 120 / 1080 | `valid_candidate_budget` |
| `dnn_n16` | 16 / 12 / 4 | 2,032 | 665.5 | 11.5 (1.7%) | 217.1 (32.6%) | 429.5 (64.5%) | 6.4 (1.0%) | 1.0 (0.1%) | 3 / 1184 | `no_new_candidates` |
| `multiply_n13` | 13 / 8 / 5 | 119 | 1,048.0 | 30.1 (2.9%) | 238.1 (22.7%) | 667.3 (63.7%) | 105.8 (10.1%) | 6.8 (0.6%) | 120 / 1760 | `valid_candidate_budget` |
| `rd84_142` | 15 / 9 / 6 | 343 | 2,463.5 | 30.4 (1.2%) | 438.5 (17.8%) | 1,863.2 (75.6%) | 126.1 (5.1%) | 5.3 (0.2%) | 120 / 1385 | `valid_candidate_budget` |
| `bigadder_n18` | 18 / 16 / 2 | 21 | 712.0 | 24.7 (3.5%) | 67.5 (9.5%) | 560.2 (78.7%) | 54.0 (7.6%) | 5.5 (0.8%) | 120 / 1925 | `valid_candidate_budget` |

*(One-time setup before `SearchEngine.run`: `gcm_h6` = 326.0 ms, `dnn_n16` = 274.2 ms, `bigadder_n18` = 28.0 ms, `rd84_142` = 26.7 ms, `swap_test_n25` = 11.6 ms, `multiply_n13` = 11.5 ms.)*

### Rejection & Sub-Timing Breakdown

| Circuit | Accepted / Attempted | `same_plan` | `duplicate` | `illegal_boundary` | `dependency_cycle` | `global_duplicate` | `full_reject` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gcm_h6` | 135 / 2400 (5.6%) | 189 | 270 | 1,806 (75.3%) | 0 | 32 | 0 |
| `swap_test_n25` | 256 / 1080 (23.7%) | 51 | 14 | 759 (70.3%) | 0 | 1 | 0 |
| `dnn_n16` | 8 / 1184 (0.7%) | 264 | 136 | 648 (54.7%) | 128 | 5 | 0 |
| `multiply_n13` | 164 / 1760 (9.3%) | 224 | 196 | 1,101 (62.6%) | 75 | 37 | 0 |
| `rd84_142` | 150 / 1385 (10.8%) | 180 | 125 | 930 (67.1%) | 0 | 22 | 0 |
| `bigadder_n18` | 175 / 1925 (9.1%) | 840 | 210 | 700 (36.4%) | 0 | 43 | 0 |

Key sub-component inclusive times on **`gcm_h6`** (ms / call count):
- **Bucket 3 breakdown** (`17,818.5 ms` exclusive total across 104 evaluated plans):
  - `StaticPlanMaterializer.materialize`: `13,455.18 ms` (104 calls; `129.4 ms/call`), of which **`2,812.08 ms` (20.9%)** is its redundant internal `self.checker.validate()` call (`static.py:110`).
  - `normalize_reset_for_depth`: `3,499.39 ms` (104 calls; `33.6 ms/call`).
  - `QuantumCircuit.depth()`: `860.67 ms` (208 calls; `4.1 ms/call`).
- **Bucket 2 breakdown** (`4,495.8 ms` exclusive total):
  - `ReuseValidityChecker.validate` (outer calls from `beam.py:120`, `neighbors.py:44`, `neighbors.py:105`): `4,486.25 ms` (146 calls; `30.7 ms/call`).
  - `CompatibilityIndex.closure_of`: `4.91 ms` (145 calls; `0.034 ms/call`).
  - `CompatibilityIndex.candidate_allowed`: `3.24 ms` (135 calls; `0.024 ms/call`).
- **Bucket 1 & 4 sub-components**:
  - `CompatibilityIndex.legal_boundary`: `1.78 ms` (2,604 calls).
  - `Mutation.materialize`: `8.40 ms` (135 calls).
  - `StructuralFeatureExtractor.extract`: `118.82 ms` (104 calls; `1.14 ms/call`).

### Pass 2: Clean `cProfile` Hotspots on `gcm_h6`

Unwrapped `SearchEngine.run()` under `cProfile` (`84,008,478` function calls in `59.479 s` profiled wall time):

#### Top Functions by Cumulative Time (`cumtime`)
| Rank | `ncalls` | `tottime` (s) | `cumtime` (s) | `% cum` | Function |
|---:|---:|---:|---:|---:|---|
| 1 | 1 | 0.004 | 59.479 | 100.0% | `beam.py:118(run)` |
| 2 | 103 | 0.001 | 50.799 | 85.4% | `materializer_ridge.py:90(score)` |
| 3 | 104 | 0.049 | 50.706 | 85.3% | `materializer_raw.py:27(__call__)` |
| 4 | 104 | 3.696 | 33.887 | 57.0% | `static.py:105(materialize)` |
| 5 | 656,864 | 5.251 | 22.233 | 37.4% | `qiskit/circuit/quantumcircuit.py:1213(append)` |
| 6 | 250 | 0.013 | 13.739 | 23.1% | `checker.py:186(validate)` (146 outer + 104 inside `materialize`) |
| 7 | 104 | 1.136 | 13.473 | 22.7% | `legacy_reset.py:6(normalize_reset_for_depth)` |
| 8 | 250 | 0.005 | 10.211 | 17.2% | `networkx/classes/graph.py:1592(copy)` (inside `checker.validate`) |
| 9 | 19 | 0.015 | 7.897 | 13.3% | `neighbors.py:71(scan)` |
| 10 | 354 | 0.001 | 4.882 | 8.2% | `networkx/algorithms/dag.py:124(is_directed_acyclic_graph)` |
| 11 | 327,600 | 1.418 | 4.363 | 7.3% | `networkx/algorithms/dag.py:312(lexicographical_topological_sort)` |
| 12 | 208 | 1.683 | 3.049 | 5.1% | `qiskit/circuit/quantumcircuit.py:1846(depth)` |

#### Top Functions by Self/Internal Time (`tottime`)
| Rank | `ncalls` | `tottime` (s) | Function |
|---:|---:|---:|---|
| 1 | 656,864 | 5.251 | `qiskit/circuit/quantumcircuit.py:1213(append)` |
| 2 | 250 | 4.093 | `networkx/classes/digraph.py:500(add_nodes_from)` |
| 3 | 104 | 3.696 | `static.py:105(materialize)` |
| 4 | 250 | 3.000 | `networkx/classes/digraph.py:748(add_edges_from)` |
| 5 | 656,864 | 2.909 | `qiskit/circuit/quantumcircuit.py:1364(_update_parameter_table)` |
| 6 | 867,393 | 2.184 | `networkx/algorithms/dag.py:165(topological_generations)` |
| 7 | 407,516 | 1.765 | `networkx/classes/digraph.py:677(add_edge)` |
| 8 | 208 | 1.683 | `qiskit/circuit/quantumcircuit.py:1846(depth)` |
| 9 | 655,408 | 1.541 | `qiskit/circuit/gate.py:172(broadcast_arguments)` |
| 10 | 327,600 | 1.418 | `networkx/algorithms/dag.py:312(lexicographical_topological_sort)` |

---

## Diagnostic Conclusions for Phase 2 Redesign

1. **Eliminate full-circuit Qiskit materialization during search scoring (targets ~59%–79% of search runtime):**
   `StaticPlanMaterializer.materialize` + `normalize_reset_for_depth` + `QuantumCircuit.depth()` account for **17.8 s out of 22.6 s (78.9%)** on `gcm_h6`, solely to evaluate `logical_depth` and `norm_depth`. Computing schedule depth directly on a lightweight integer DAG (or dropping/replacing `norm_depth` in the Phase 2 scorer) avoids building 208 `QuantumCircuit` objects and `656,864` `.append()` calls.
2. **Eliminate redundant `nx.DiGraph.copy()` + `nx.is_directed_acyclic_graph()` calls in the inner loop (targets ~10%–33% of search runtime):**
   `CompatibilityIndex` bitset checks take `~0.06 ms/call`, whereas `ReuseValidityChecker.validate` takes `~30.7 ms/call` on `gcm_h6` (and is called **250 times**, including 104 redundant re-validations inside `StaticPlanMaterializer.materialize`). Retaining `ReuseValidityChecker.validate` only as an end-of-search verification (or testing once on the final selected plan) removes virtually all of the `4.49 s` Bucket 2 cost and `2.81 s` redundant Bucket 3 validation cost.
3. **Replace blind lexicographic enumeration with `allowed_mask`-guided move generation (targets 62%–91% attempt waste and `n_scored = 0` failures):**
   Using `CompatibilityIndex.allowed` / `allowed_mask` directly when proposing `suffix_swap` and `chain_transfer` cut/insert points eliminates the `36%–75%` `illegal_boundary` waste and prevents dense-plan starvation like `dnn_n16` (`n_scored = 3`).
