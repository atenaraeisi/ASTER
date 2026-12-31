# DeCross integration

**Recommendation.** GO for DeCross in the common model-free registry on the supported static input domain. The admission decision rests on trace validity, deterministic replay, fixed width, and exact readout. Six of the twelve frozen inputs are eligible. Wider or partially measured capacity studies must report that coverage restriction explicitly.

## Pinned adaptation and interface

ASTER uses the byte-identical T-04 wheel `qiskit-qubit-reuse==0.0.2+aster.1` from `c36888a3398a68bdd0eceb342ad3e38bf005acc0`. The adaptation derives from community commit `57231666d8870083ef41bc341e8d5fd708d2cded`, which implements the qubit-reuse compiler described by DeCross et al. The wheel preserves Apache-2.0 licensing, IBM copyright notices, and the notices marking altered files. SHA-256 is `5a020669246992acb013a4ee822bed59278b1de15437fa2537b0a92b2989f3c6`. The other generators retain their own repository pins and licensing limits. [Wheel provenance and attribution](../wheels/README.md) · [T-04A compatibility report](https://github.com/atenaraeisi/ASTER/blob/c36888a3398a68bdd0eceb342ad3e38bf005acc0/reports/t04a/ASTER-T04A-Report.md)

`GENERATOR_ADAPTERS["DeCross"]` runs the adapted `QubitReuse(None, mode)` directly in a `PassManager`. It reads the same `reuse_chains` property used by the historical bridge. The native pass keeps its causal-cone ordering, FIFO slot reuse, and dual-chain reversal. Its `default` runs normal and dual and selects the narrower circuit. Equal widths select normal. There is no generator seed or topology. The adapter passes the trace to the common validity checker and retains the native slot order and achieved width. The common evaluator uses ASTER's existing structural search, actual-reset materializer, SABRE router, and route guard. T-04's custom router, reset-lowering changes, legacy exporters, and environments stay in the historical branch.

The export is `aster/decross-reuse-plan` version 1. It binds the plan to the canonical normalized circuit hash and records the original circuit-wide logical and classical IDs, measurements, barrier positions, ordered native slots, inverse slot map, directed edges, active and full width, and the canonical ASTER plan signature. `import_plan` checks the source, provenance, and trace against the same contract. Native circuit verification checks classical destinations and slot assignments against the trace, plus the number of resets. Equal active and full widths follow from the all-active input restriction.

## Input and semantic limits

- Use normalized static QASM2 or QASM3 with every declared qubit gate-active and measured exactly once at the end of its own lifetime. Measurement destinations must be distinct. Unused classical bits can remain declared. Partial or absent readout, measurement-only or idle wires, overwritten readout, input resets, mid-wire gates after measurement, control flow, and prelaid or noncanonical inputs are outside this adapter's contract.
- The adapted pass drops barriers from its emitted circuit. The original normalized barriers still reach the pass and can affect native dependency analysis or reuse choices. Treat them as scheduling directives in the common evaluator. The audit does not preserve timing-fence semantics.
- The semantic evidence is exact ideal classical readout from the all-zero state, with TVD at most `1e-9`. The audit covers direct native output and both ASTER arms before and after routing. This scope gives no evidence about unmeasured quantum outputs, arbitrary input channels, hardware, or recursion limits on wider and deeper circuits.

## EXP-040 matched pilot

The cohort is exactly the twelve EXP-038 rows, including the six EXP-036 cases and six existing controls. Both levels evaluate the exact default initial plan and the frozen ASTER proposal with the same bidirectional line, `max(2, initial full reuse width)` sites, seed 200, default SABRE trials, and no supplied basis or initial layout. The structural beam settings remain seed 2026, depth 3, width 5, and a budget of 120 scored candidates. Identical plans share one observation. SWAP means explicit routed `swap` count and depth is Qiskit's `depth()`. [Level 2](../reports/decross-pilot-opt2.json) · [Level 3](../reports/decross-pilot-opt3.json)

| Input | Declared → initial full width | Level 2 SWAP / depth, initial → proposal | Level 3 SWAP / depth, initial → proposal |
| --- | ---: | --- | --- |
| Deutsch | 2 → 2 | 0 / 4 → 0 / 4 | 0 / 4 → 0 / 4 |
| Bell | 4 → 3 | 0 / 7 → 0 / 7 | 0 / 7 → 0 / 7 |
| W state | 3 → 3 | 2 / 13 → 2 / 13 | 2 / 13 → 2 / 13 |
| Adder | 10 → — | Partial readout | Partial readout |
| Bernstein–Vazirani | 14 → — | Partial readout | Partial readout |
| Graph state | 8 → 5 | 2 / 18 → 1 / 14 | 2 / 18 → 1 / 14 |
| Sparse QASM3 | 7 → — | Inactive wires | Inactive wires |
| Measurement-only control | 3 → — | Inactive wires | Inactive wires |
| Unmeasured control | 3 → — | No readout | No readout |
| CaQR SR routing control | 4 → 3 | 0 / 7 → 0 / 7 | 0 / 7 → 0 / 7 |
| `cp` control (historical ID `unsupported_gate`) | 2 → 2 | 0 / 2 → 0 / 2 | 0 / 2 → 0 / 2 |
| Gate after same-wire measurement | 1 → — | Outside static contract | Outside static contract |

All six admitted cases passed native and common readout checks and preserved their initial reuse width. The graph-state proposal passed the SWAP guard. Five pairs tied at each level, and no eligible row regressed on either reported metric. This single-seed result is descriptive. The cohort, mode, and admission criteria are independent of the observed gains. Independent processes with different Python hash seeds reproduced the reports apart from wall-clock fields. [Verification record](../reports/decross-validation.json)

The shared environment reproduced all 49 T-04 compatibility tests and passed 12 new DeCross tests. All 66 existing QR-Map, QS-CaQR/SR, and DQCC tests passed. The full suite reported 245 passes, one skip for the optional cross-SDK peer, and the same 16 legacy `InstructionSet.c_if()` failures recorded in EXP-039. Those failures still block reset-lowered depth and its Ridge consumers. `pip check` passed, and the environment contained neither GidNET nor legacy `qiskit-terra`. [Regression evidence](../reports/decross-validation.json) · [Legacy failure impact](MODERN_REUSE_GENERATORS.md#exp-039-consolidation-verification)

## Reproduce

From the ASTER root, use the [shared setup](MODERN_REUSE_GENERATORS.md#shared-setup) on Python 3.12.10. The dependency lock installs the preserved wheel into the same Qiskit 2.6.3 environment as the other generators. From that setup, `$modern` is the resolved Python executable.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'wheels/qiskit_qubit_reuse-0.0.2+aster.1-py3-none-any.whl'
& $modern -m pip install -r requirements-modern-reuse-generators.txt
& $modern -m pip check
& $modern -B -m pytest -q tests/test_decross_adapter.py
& $modern -B examples/repair_and_route_qasm.py examples/sample_static.qasm `
  --generator DeCross --optimization-level 3 --out-dir results/decross-demo

foreach ($level in 2,3) {
  & $modern -B scripts/run_decross_integration_pilot.py --dataset results/t03_dataset_v2 `
    --optimization-level $level --out "results/decross-pilot-opt$level.json"
}
```

`--decross-mode normal` or `dual` exposes the historical modes for diagnosis. The pilot always uses `default`. Stage the same raw T-03 inputs and includes described in the [QR-Map dataset instructions](QR_MAP_INTEGRATION.md#run).

To reproduce the 49 historical compatibility tests, use a fresh snapshot of the old ASTER source, the historical tests and probe files, and the same shared interpreter with the pinned wheel already installed. The scoped `PYTHONPATH` selects historical ASTER code only for this replay.

```powershell
$out = 'results/decross-history-replay'
New-Item -ItemType Directory -Path $out | Out-Null
git archive --format=zip --output="$out/t04.zip" c36888a3398a68bdd0eceb342ad3e38bf005acc0 `
  src tests examples/t04a pyproject.toml
Expand-Archive -LiteralPath "$out/t04.zip" -DestinationPath "$out/snapshot"
$snapshot = (Resolve-Path "$out/snapshot").Path
$savedPath = $env:PYTHONPATH
Push-Location $snapshot
try {
  $env:PYTHONPATH = Join-Path $snapshot src
  & $modern -B -m pytest -q tests/test_community_reuse.py tests/test_modern_reuse.py
} finally {
  $env:PYTHONPATH = $savedPath
  Pop-Location
}
```
