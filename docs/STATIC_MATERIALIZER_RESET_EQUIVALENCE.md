# StaticPlanMaterializer revision: validity, reset, depth, and exact readout

## Scope and compatibility

This revision completes the implementation changes identified in the follow-up audit of the earlier materializer fix. It does not change Suffix Swap, Chain Transfer, beam parameters, SABRE settings, checkpoint weights, benchmark data, or existing experiment results. A separate diagnostic baseline snapshot is provided; it is not used in production.

### Common validity policy

Supported source circuits are static: gates, barriers and measurements that are terminal on each measured logical wire. Classical conditions and other nonunitary instructions in the source are not supported. Each predecessor of a reuse edge must have a terminal computational-basis measurement. This condition is now computed once by `ReuseValidityChecker` and shared by `is_boundary_legal`, `validate`, `CompatibilityIndex`, neighbor filtering and `StaticPlanMaterializer`. Invalid predecessors receive `reuse_predecessor_not_terminally_measured`. An unmeasured qubit may remain a chain tail (its output is not reset for reuse). `from_graphs` can be given explicit `terminally_measured` IDs; its default `None` intentionally retains the abstract, graph-only policy for Qiskit-free graph algorithms. Graph-only verdicts do not certify measurement safety.

The original shared compiler already implemented topological scheduling, classical output destinations, width accounting, multiple resets at a common first instruction, and generator-neutral compilation. Those behaviors remain. The compiler's executable circuit retains actual `reset` instructions; only the normalized depth feature uses lowering.

### Reset lowering

`compiler.reset_lowering.lower_resets_to_measure_x` is the canonical implementation. The old `features.legacy_reset.normalize_reset_for_depth` name delegates to it. It converts each reset to a computational-basis measurement and conditional X, reusing a preceding measurement only if the wire has not been acted upon and its result is not overwritten. A barrier does not invalidate a known measurement. Remeasurement clears stale reverse ownership; reset and gates invalidate cached results for affected wires. When no valid result remains, a distinct auxiliary bit is used. Register names are checked across **both** quantum and classical registers, and `copy_empty_like` preserves original bit order and loose bits. Unsupported classical-writing instructions and conditional measurement/reset are rejected rather than silently producing unsafe lowering. Simple conditioned gates are retained and conservatively invalidate their operands' known measurement state. The helper is deliberately not a general dynamic-circuit compiler.

### Depth definitions

`StaticPlanMaterializer.depth_metrics` is the sole shared depth provider used by `MaterializerRawFeatureProvider` and the legacy branch of `scripts/fast_ridge_pilot.py`:

- `logical_depth`: `QuantumCircuit.depth()` on the materialized circuit with actual resets.
- `norm_depth`: `QuantumCircuit.depth()` after canonical reset-to-measure+conditional-X lowering. Historical field name retained for checkpoint schema compatibility.
- `routed_depth`: `QuantumCircuit.depth()` after SABRE on a specified coupling map and seed. Not computed by the depth feature provider.

These are circuit-depth proxies, not hardware execution times. A changed reset-lowering implementation may change `norm_depth` even if `logical_depth` and the actual executable circuit are unchanged. Identical column names do not establish training feature parity.

## Exact semantic audit

`compiler.semantic_audit.exact_classical_distribution` branches over ideal measurements and resets from the all-zero initial state with floating-point statevectors, including simple classical gate conditions. It calculates final classical probabilities, with explicit qubit/branch limits. Auxiliary bits are marginalized by selecting the original classical-bit indices. Total variation distance (TVD) must be below `1e-10` in regression tests. This is **not** a proof of arbitrary quantum-channel equivalence, arbitrary-input behavior, or unmeasured quantum-output equivalence.

The new Qiskit regression module includes: reset without prior measurement, overwritten classical destinations, stale ownership after remeasurement, gates between measurement and reset, consecutive resets, barriers, auxiliary-register collisions, loose bits and conditioned gates. It exhaustively enumerates canonical four-qubit ordered-chain partitions on two asymmetric entangled circuits (one reuses a classical destination), validates each plan, compares every valid materialization and its lowering to the source, then compares every legal one-step repaired neighbor at fixed width. It also checks partial measurement filtering and negative controls for wrong output mappings and missing resets. The original shared-first-CX reset regression is preserved.

## Run the validation locally (required before reporting results)

Use a clean Python 3.10 or 3.11 environment, Qiskit **0.45.3**, and NumPy < 2. From the project root:

```bash
python -m pip install -e '.[qiskit045,test,legacy_parity]' 'numpy<2'
python -c 'import qiskit; assert qiskit.__version__ == "0.45.3"'
python -m pytest -q -rs
```

Run the matched depth/Ridge audit first on the sample circuit:

```bash
python scripts/audit_materializer_revision.py \
  --case-limit 1 --route-limit 1 --out-dir reports/materializer_revision_smoke
```

Then use all available bundled sources and plans, routing every processed case with the same heavy-hex-7 topology and SABRE seed:

```bash
python scripts/audit_materializer_revision.py \
  --case-limit 0 --route-limit 0 --neighbors 2 --attempts 60 --seed 42 \
  --out-dir reports/materializer_revision_full
```

`--neighbors` is the maximum deterministic, signature-ordered neighbors selected **per revision** for matched comparison; `--attempts` limits raw attempts per operator. The union of the two selected sets and original plan is evaluated in both revisions. This diagnostic is not an exhaustive beam-search experiment or a gain-selected subset. No models are retrained. The default CLI routes only the first ten processed cases to bound runtime; `--route-limit 0` explicitly requests all cases. Exact classical simulations are limited by `--semantic-qubits` (default 6) and branch limits. Missing QASM files (including plan-only GidNET entries), rejected plans and runtime errors are reported, not silently substituted. The frozen original source snapshot is `scripts/audit_reference/original_source.zip`; its provenance is in the adjacent README.

The generated CSV/JSON outputs are:

- `cases.csv`: roster, source/plan hashes, original validity and neighbor counts, missing/error cases.
- `depth_comparison.csv`: matched before/after widths, resets, auxiliary measurements, logical/normalized/routed depths, SWAP counts, TVDs where measured, deltas and errors.
- `ridge_scores.csv`, `ridge_rankings.csv`: unchanged four checkpoints scored on the same common successfully compiled plan pool, comparing scores/ranks/top-1. The TRAIN_ONLY normalization uses this fixed matched pool, not the original training or live search pool. Candidate eligibility changes are reported separately. This isolates feature implementation drift but does not establish historical training parity or performance.
- `reset_regressions.csv`: directed old/new Reset-lowering comparisons.
- `summary.json`: counts, settings, hashes, mismatches and evidence gaps. Exit 1 indicates a new implementation or semantic failure, exit 2 indicates incomplete comparative evidence, and exit 0 indicates successful execution within the declared sample scope (not an equivalence proof). See individual CSV rows for untested or rejected plans.

## Evidence available at delivery

See `reports/materializer_revision/pytest_local.txt`, `checkpoint_static_audit.json` and `validation_status.json`. The available Python 3.13.5 environment lacks Qiskit; installation of the pinned version was unavailable. The Qiskit-independent suite passed (96 passed, 11 skipped, including skipped test modules). Four frozen checkpoint files were byte-identical to the original and their schemas/scale vectors passed the static checks. The recorded analytic score sensitivities quantify possible score changes, **not** measured feature or ranking parity. The new Qiskit regressions and actual matched numerical depth/Ridge/routing audit are implemented but not executed here. Their results must not be inferred from the passing graph tests. The original full training feature rows are not bundled, so independent training parity still requires that reference data. Do not treat this package as fully validated for final manuscript experiments until local Qiskit tests and comparison reports are inspected.
