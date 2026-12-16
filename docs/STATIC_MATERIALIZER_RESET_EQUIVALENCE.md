# StaticPlanMaterializer: reset, depth, and small-circuit equivalence

This change consolidates the static materializer's reset handling and the
legacy reset-lowered depth feature.

## Materialization contract

- The source must be a supported static circuit: unitary gates, barriers, and
  terminal computational-basis measurements.
- A logical lifetime that is used as the predecessor of a reuse boundary must
  have a terminal measurement. Reusing an unmeasured predecessor is rejected,
  because resetting that wire would discard its final quantum output state.
- The source measurement's classical destination is preserved. The successor
  lifetime is reset immediately before its first scheduled operation.
- Original and repaired plans continue to be compiled by the same
  `StaticPlanMaterializer` instance through `materialize_pair`.

## One reset-lowering implementation

`compiler.reset_lowering.lower_resets_to_measure_x` is now the single
implementation used for reset-lowered depth. It converts each reset into a
measurement and a classically conditioned X. It reuses a previous measurement
only while that result is still valid (the qubit has not been acted on and the
classical bit has not been overwritten); otherwise it allocates a collision-
free auxiliary classical register and measures at the reset boundary.

`features.legacy_reset.normalize_reset_for_depth` remains as a compatibility
wrapper. The feature provider obtains both depth values from
`StaticPlanMaterializer.depth_metrics(plan)`:

- `logical_depth`: `QuantumCircuit.depth()` with explicit reset instructions.
- `norm_depth`: `QuantumCircuit.depth()` after canonical reset-to-measure+X
  lowering. The name is retained for checkpoint compatibility.

Neither value is routed depth or a hardware-time estimate.

## Semantic validation

The optional Qiskit tests compare exact classical-output distributions by
branching statevector simulation on small circuits, including entangled
logical-qubit pairs, reuse boundaries, multiple resets before a shared first
instruction, and the reset-lowered circuit. The materializer also has a
regression test that rejects reuse when a predecessor's quantum output is not
measured.

Run in the project's pinned Qiskit environment:

```bash
pip install -e '.[qiskit045,test]'
pytest -q tests/test_materializer_qiskit_optional.py tests/test_shared_first_instruction_reset.py tests/test_materializer_delta_ridge_qiskit_optional.py
```

The repository's Qiskit-free tests can still run with `pytest -q`; Qiskit
integration/equivalence tests are skipped if Qiskit is not installed.
