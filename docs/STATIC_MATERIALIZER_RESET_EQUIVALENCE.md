# StaticPlanMaterializer validity, resets, depth, and readout

## Scope and compatibility

The materializer targets Qiskit **0.45.3**. Supported sources contain gates, barriers, and terminal measurements on measured wires, with no classical conditions.

### Common validity policy

By default, `ReuseValidityChecker` and `StaticPlanMaterializer` allow reuse of an unmeasured predecessor when the dependency graph permits it. The materializer schedules the predecessor's last operation before the successor's first operation and inserts a reset immediately before the successor begins. This preserves any terminal measurement of the predecessor and its classical destination. Resetting an unmeasured predecessor discards its quantum state while preserving the classical readout distribution on other logical qubits, including when they were entangled with the predecessor.

Set `require_terminal_measurement=True` on the checker or materializer to reject unmeasured predecessors with `reuse_predecessor_not_terminally_measured`. A supplied checker determines the materializer's policy. Requesting strict mode with a permissive checker raises `ValueError`. Materialization metadata records the effective policy in `reuse_predecessors_require_terminal_measurement`. For `ReuseValidityChecker.from_graphs`, explicit `terminally_measured` IDs enable strict mode and `None` selects graph-only validation.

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

The Qiskit regressions cover measurement-free reuse, both policies on partially measured circuits, and readout preservation when reusing an unmeasured entangled ancilla. They compare valid materializations and their reset-lowered forms against the source, including all valid ordered-chain partitions of two small entangled circuits.

## Run the validation locally

Use a clean Python 3.10 or 3.11 environment, Qiskit **0.45.3**, and NumPy < 2. From the project root:

```bash
python -m pip install -e '.[qiskit045,test,legacy_parity]' 'numpy<2'
python -c 'import qiskit; assert qiskit.__version__ == "0.45.3"'
python -m pytest -q -rs
```
