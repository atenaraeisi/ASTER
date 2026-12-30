# DQCC MRV integration

**Recommendation.** GO for DQCC as a model-free initial-plan generator in the supported static domain. NO-GO for an ASTER routing-gain claim from EXP-038. The SWAP guard retained the initial plan on every row at both optimization levels. One repair proposal reduced routed depth by four layers while keeping the same SWAP count.

The [shared modern environment](MODERN_REUSE_GENERATORS.md) also runs this pilot alongside QR-Map and QS-CaQR.

## Reference and fidelity

The adapter calls `quantum.circuit.Circuit.reduce(method="minimum_remaining_values")` in DQCC commit `88e39cf39ec6169fdacebb38faf076c9166209a0`. The user-supplied paper is Fang et al., *Dynamic Quantum Circuit Compilation*, arXiv:2310.11021v2, 51 pages including Appendices A–F. The reviewed PDF SHA-256 is `c850d16938c54c35909083ebdeb5c16f89118007ac70cd060ad9f7ea3dc4d580`. The worker checks the pinned checkout and imports `quantum.circuit` from it in a fresh process using the evaluator's Python executable. Bytecode writing is disabled. The adapter and its outputs contain no vendored DQCC implementation. [DQCC repository](https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation/tree/88e39cf39ec6169fdacebb38faf076c9166209a0) · [Paper](https://arxiv.org/abs/2310.11021v2)

- Section 7.1 Algorithm 4 presents terminal-first MRV, and Remark 6 and Section 8.2 describe trying root-first too and taking the smaller circuit. The implementation tries root first, then terminal, keeps the larger edge count, and keeps root on equal counts. Within each strategy it takes the first native index when candidate counts tie. Figure 4 illustrates the correct candidate update but interchanges the set subscripts in its caption and example. For the illustrated edge from terminal 3 to root 1, the zero columns come from row 3 and the zero rows come from column 1.
- Algorithm 4 refers to the Boolean reachability construction in Algorithm 3. The pinned MRV method uses graph search over its `to_dag()` result. Proposition 10's bound uses the Boolean path, so that bound does not describe the pinned implementation's all-pairs graph-search preprocessing. Appendix A describes a depth-first topological sort, while the native converter uses NetworkX `topological_sort` and compacts the resulting physical indices. The worker uses the native path throughout.
- The paper assumes resets at the beginning and measurement on all outputs. The pinned `to_dag()` inserts zero-state resets on occupied wires. MRV disables reuse from unmeasured terminals, while an unmeasured wire can be the final lifetime in a chain. The adapter preserves source measurements exactly and assumes zero-state input for native dynamic-circuit validation. It supplies no commutation group tags. Consequently, the input gate sequence defines same-wire dependencies, including between commuting gates.
- The capture hook observes the ordered edge list passed to `_reorder_by_dag` before the superclass constructs the dynamic schedule or renumbers the wires. Optional reference audit compares the full resulting history and output IDs with a separate, uninstrumented `Circuit.reduce` call. It also runs the two forced MRV variants and records both edge lists. A tie fixture and a fixture where the terminal strategy wins test default selection independently of the pilot.

## Supported inputs and plan export

Use ASTER's static QASM2 or QASM3 loader and normalizer. `DQCCAdapter.generate` takes the normalized logical `QuantumCircuit`. The bridge uses circuit-wide integer qubit and classical-bit positions across registers. It maps occupied logical IDs to increasing dense indices for DQCC, whose DAG indexes a length-`width` array directly by qubit ID. Dense order preserves the ordering used in native ties. The capture restores original IDs before conversion to ASTER's `ReusePlan`.

- Supported single-qubit gates are `id`, `h`, `x`, `y`, `z`, `s`, `sdg`, `t`, `tdg`, `sx`, `sxdg`, `p`, `r`, `rx`, `ry`, `rz`, `u`, `u1`, `u2` and `u3`. Qiskit's `u` family uses DQCC's Y-axis `u3` convention with a tracked global-phase correction. DQCC's X-axis `u` has a different matrix. Phase gates use equivalent native rotations. The `r` bridge uses three same-wire rotations. The worker retains the circuit phase when decoding native output.
- Supported two-qubit gates are `ch`, `cx`, `cy`, `cz`, `crx`, `cry`, `crz` and `swap`. DQCC encodes `swap` with three CXs. Other normalized two-qubit gates, including `cp`, `cs`, `csdg`, `csx`, `cu`, `cu1`, `cu3`, `dcx`, `ecr`, `iswap`, `rxx`, `ryy`, `rzz` and `rzx`, fail explicitly. A composite source instruction is eligible when ASTER normalization expands it into supported primitives. There is no automatic generator-specific basis translation.
- Measurements must be computational-basis, terminal on their own wire and single-write to distinct classical destinations. Barriers are scheduling directives under the shared ASTER policy. Their source positions appear in the export and they add no dependencies in the DQCC conversion. Source resets, gates after measurement on the same wire, classical control and storage, loops, delays, opaque or unbound operations, calibration, and transpiled input layouts are out of scope. A completely unmeasured input retains every active lifetime and emits zero measurements.
- A declared wire with neither a gate nor a measurement gets a dedicated full-width slot. DQCC sees and can reuse measurement-only wires. ASTER's active chains contain only gate-active logical IDs. A measurement-only singleton can remain in the full layout. Any selected edge touching such a wire makes the native plan unsupported by ASTER. The adapter returns the complete native plan and circuit with the reason `measurement_only_reuse_boundary`. Circuits with no gate-active wires can similarly export a native plan but have no common `ReusePlan`.

The JSON envelope is `aster/dqcc-reuse-plan`, schema version 1. Use `native_record()` for the parsed export or `import_plan` and `to_common` to recover a checked plan for the same normalized circuit. The envelope retains the normalized and native-input hashes, source measurement map, dependency versions, original logical index map, ordered full chains, actual directed edges in native selection order, native logical-to-slot map after compaction, and the ASTER plan signature. The native-input hash includes the gate history, output IDs and converted global phase. `native.occupied_width` counts DQCC slots before accounting for entirely idle declared wires. `native.gate_active_width` counts full chains containing any gate-active wire. `native.full_width` counts all slots. The `aster` section records the validated active and full widths or the precise import restriction. Pilot rows additionally record raw QASM and include digests.

The independent ASTER validator checks logical-ID coverage, reuse dimensions and acyclicity against original dependencies. Both the initial and repaired plan use the existing terminal-measurement requirement during common search and materialization. A materialized pair uses the same initial full-width budget for routing. Existing explicit-chain ingestion remains available through `DQCCChainsAdapter`.

## Installation and reproduction

Use one environment for DQCC, ASTER, and Qiskit. The lock was exercised on Windows x64 with CPython **3.12.10**, Qiskit **2.6.3**, NumPy **2.6.0**, pandas **3.0.5**, NetworkX **3.3**, and Matplotlib **3.11.1**. `requirements-dqcc-pilot.txt` pins the QASM3, routing, native import and test dependencies. The nominal versions in the upstream README are older. The pinned `quantum` package does not import Qiskit or GidNET. [Dependency lock](../requirements-dqcc-pilot.txt) · [Qiskit 2.6.3 release](https://pypi.org/project/qiskit/2.6.3/)

From the ASTER repository in PowerShell:

```powershell
py -3.12 --version
py -3.12 -m venv .venv/modern-dqcc
$python = (Resolve-Path .venv/modern-dqcc/Scripts/python.exe).Path
& $python -m pip install -r requirements-dqcc-pilot.txt
& $python -m pip check

git clone https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation.git ../DQCC-clean
git -C ../DQCC-clean checkout --detach 88e39cf39ec6169fdacebb38faf076c9166209a0
$env:ASTER_DQCC_ROOT = (Resolve-Path ../DQCC-clean).Path
& $python -B -m pytest -q tests/test_dqcc_adapter.py

& $python -B examples/repair_and_route_qasm.py examples/sample_static.qasm --generator DQCC `
  --dqcc-root $env:ASTER_DQCC_ROOT --optimization-level 3 --out-dir results/dqcc-example
& $python -B scripts/run_dqcc_reference.py --dqcc-root $env:ASTER_DQCC_ROOT --out results/dqcc-reference.json
foreach ($level in 2,3) {
  & $python -B scripts/run_dqcc_integration_pilot.py --dqcc-root $env:ASTER_DQCC_ROOT `
    --dataset results/t03_dataset_v2 --optimization-level $level --out "results/dqcc-pilot-opt$level.json"
}
```

Use the existing T-03 v2 dataset root or recover the six benchmark members and their QASM2 includes from the original archives using the QR-Map staging instructions. The runner verifies the selected files against their manifest hashes. The six controls are embedded in the runner. Use distinct output paths when comparing two checkouts. Compare the reports after excluding fields ending in `_sec`. The reported generation times include the worker startup and the reference parity audit. [Dataset staging](QR_MAP_INTEGRATION.md#run) · [Benchmark manifest](t03/v2/benchmark_manifest.csv) · [Pilot runner](../scripts/run_dqcc_integration_pilot.py)

For generation without routing, including native-only outcomes:

```python
from pathlib import Path
from qubit_reuse_repair import DQCCAdapter
from qubit_reuse_repair.circuits import load_qasm, normalize_circuit

source = normalize_circuit(load_qasm("examples/sample_static.qasm").circuit).circuit
adapter = DQCCAdapter(Path("../DQCC-clean"))
result = adapter.generate(source, verify_reference=True)
Path("dqcc-plan.json").write_text(result.native_json + "\n", encoding="utf-8")
```

## EXP-038 evidence

The cohort was fixed from the six EXP-035/036 cases and the four EXP-037 controls, with two unsupported-input probes. Both arms at each level used `max(2, initial full width)` sites on the same bidirectional line, seed 200, the default SABRE trial policy, and no supplied initial layout or basis. The common repair uses the existing model-free structural beam (seed 2026, depth 3, beam width 5, budget 120 scored candidates) and SWAP guard. When the plans are identical, the two arms share one routing observation. SWAP count is the number of explicit `swap` operations and depth is Qiskit's `depth()`. The proposed differences use initial minus proposal before the guard. [Level 2 results](../reports/dqcc-pilot-opt2.json) · [Level 3 results](../reports/dqcc-pilot-opt3.json)

| Case | Declared → DQCC full width | Level 2 SWAP / depth, initial → proposal | Level 3 SWAP / depth, initial → proposal |
|---|---:|---|---|
| Deutsch | 2 → 2 | 0 / 4 → 0 / 4 | 0 / 4 → 0 / 4 |
| Bell | 4 → 3 | 0 / 8 → 0 / 8 | 0 / 8 → 0 / 8 |
| W state | 3 → 3 | 2 / 13 → 2 / 13 | 2 / 13 → 2 / 13 |
| Adder | 10 → 10 | 15 / 116 → 15 / 116 | 15 / 116 → 15 / 116 |
| Bernstein–Vazirani | 14 → 2 | 0 / 64 → 0 / 64 | 0 / 64 → 0 / 64 |
| Graph state | 8 → 5 | 1 / 18 → 1 / 14 | 1 / 18 → 1 / 14 |
| Sparse QASM3 | 7 → 6 | 0 / 6 → 0 / 6 | 0 / 6 → 0 / 6 |
| Measurement-only control | 3 → 2 | Unsupported import | Unsupported import |
| Unmeasured | 3 → 3 | 0 / 2 → 0 / 2 | 0 / 2 → 0 / 2 |
| CaQR SR routing control | 4 → 3 | 0 / 7 → 0 / 7 | 0 / 7 → 0 / 7 |
| Unsupported `cp` | 2 → — | Unsupported conversion | Unsupported conversion |
| Gate after same-wire measurement | 1 → — | Unsupported input | Unsupported input |

Nine cases reached matched routing at each level and preserved active and full reuse width. Eight case pairs per level had classical outputs and passed exact readout at each stage, including native DQCC, both ASTER materializations, and both routed outputs. The native-only measurement control also passed readout. Audit methods use a terminal statevector, bounded exact measurement/reset branching, or unnormalized density matrices indexed by readout bits for narrow dynamic circuits. Measurement destinations are checked for coverage and uniqueness. The classical total variation threshold is `1e-9`.

The separate quantum audit compares the joint reduced density matrix of the unmeasured logical outputs after averaging over classical outcomes, with the routed final layout applied. All four applicable common cases passed at both levels, and the native-only control passed. This is an ideal all-zero-input test with maximum elementwise error `1e-9`. Quantum-state evidence is limited to these output marginals. General input channels, joint classical–quantum correlations, full-device execution, shot noise, and wider unverified cases are outside this experiment.

The reference audit executed seven pinned analytical fixtures without copying their implementation. Six MRV widths matched the paper's analytical widths, including the 7-to-4 ripple-carry adder from the family shown in Figure 7(a). MRV produced width 5 for the six-wire diamond fixture, whose analytical optimum is width 4. The adapter matched all seven actual MRV widths and directed edge lists, and all seven native readout checks passed. EXP-019/024/025 historical campaign reports lack the raw matched input, plan, version and run records needed to reproduce their aggregate claims. [Historical fixture audit](../reports/dqcc-mrv-reference.json)

## Reproducibility and regression checks

The integration code is `cea776ad0c4b79b64c1a10912b58efdcc65ad225`. A fresh clone from the upstream DQCC repository was checked out detached at the pinned revision. The supplied and clean checkouts produced byte-identical historical reports. Independent pilot runs matched all status, plan, width, placement, routing and semantic fields at each level after removing timings.

The 18 DQCC tests passed against the clean checkout. With the pinned QR-Map checkout also enabled, the full modern suite reported 219 passed, 1 skipped and 16 failed. The clean ASTER main checkout at `4987cf1` reported 200 passed, 2 skipped and the same 16 failure IDs. These exercise Qiskit's removed `InstructionSet.c_if` API in the legacy reset-lowering and Ridge paths. The cross-environment canonicalization test was skipped in both runs, and ASTER main's clean checkout also skipped a test requiring optional local benchmark data. `pip check` passed in the shared environment.
