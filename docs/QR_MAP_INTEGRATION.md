# QR-Map integration

ASTER can generate a plan with QR-Map, check it against the logical circuit, and run the existing fixed-width repair and routing pipeline. QR-Map runs from its standalone checkout through the supported `python -m qr_map` CLI. The QR-Map adapter is available through the Python API and the `--generator QR-Map` option in `examples/repair_and_route_qasm.py`.

For the consolidated setup, point both ASTER and the QR-Map worker at the Python executable in the [shared modern environment](MODERN_REUSE_GENERATORS.md). The separate environments below reproduce the historical audit.

## Final integration audit (EXP-036)

**Recommendation: GO for the QR-Map adapter and model-free evaluation.** At Qiskit 2.6.3, both optimization levels ran all six predetermined cases end to end. All kept their initial full reuse width and passed exact ideal classical readout checks. The full modern test suite has the same 16 pre-existing failures as `main`. Those failures block modern use of reset-lowered depth features and their Ridge consumers. The common model-free evaluator materializes actual `reset` instructions and runs the structural scorer, SABRE and routing guard directly.

### Why EXP-035 used 2.5.2

The integration at `6888012` reused T-03B's existing `qcompile-env`. That environment imports Qiskit 2.5.2, and the original runner explicitly enforced 2.5.2 for ASTER evaluation. Only the standalone worker used 2.6.3. The audit follows the T-04 modern configuration by using 2.6.3 in both interpreters and reporting optimization levels 2 and 3 independently. The 2.5.2 level-1 evidence remains available as EXP-035. [T-03B environments](t03b/implementation.md#software-checks-and-registry-compatibility) · [T-04 compatibility report](https://github.com/atenaraeisi/ASTER/blob/c36888a3398a68bdd0eceb342ad3e38bf005acc0/reports/t04a/ASTER-T04A-Report.md)

### Matched Qiskit 2.6.3 results

SWAP and depth columns show the initial common route followed by the frozen, unguarded repair proposal. The results files also record the guard's decision and selected output, native QR-Map routing, runtimes, and each readout comparison.

| Case | Original → initial → repaired width | Level 2 SWAPs | Level 2 depth | Level 3 SWAPs | Level 3 depth | Exact readout at both levels |
|---|---:|---:|---:|---:|---:|---|
| Deutsch | 2 → 2 → 2 | 0 → 0 | 4 → 4 | 0 → 0 | 4 → 4 | Passed |
| Bell | 4 → 3 → 3 | 0 → 0 | 8 → 8 | 0 → 0 | 8 → 8 | Passed |
| W state | 3 → 3 → 3 | 2 → 2 | 13 → 13 | 2 → 2 | 13 → 13 | Passed |
| Adder | 10 → 10 → 10 | 15 → 15 | 116 → 116 | 15 → 15 | 116 → 116 | Passed |
| Bernstein–Vazirani | 14 → 2 → 2 | 0 → 0 | 64 → 64 | 0 → 0 | 64 → 64 | Passed |
| Graph state | 8 → 5 → 5 | 1 → 0 | 13 → 9 | 1 → 0 | 13 → 9 | Passed |

Both levels retained five ties and had the same changed proposal on graph state. The SWAP guard selected the graph-state proposal at each level. The cohort, normalized circuit hashes and initial and proposal plan signatures match EXP-035. Clean-checkout reruns reproduced the audit's routing metrics, placements, and semantic outcomes for both levels. These are single-seed observations. [Level 2 JSON](../reports/qr-map-pilot-qiskit263-opt2.json) · [Level 3 JSON](../reports/qr-map-pilot-qiskit263-opt3.json)

The initial and proposal arms use the same materializer, Qiskit version, optimization level, router instance, directed edges, physical budget, SABRE trial policy and route seed 200. Neither arm supplies a layout or basis. The audit checks that both router inputs are layout-free, both routed widths equal the budget, and each routed two-qubit operation follows a coupling edge. The report retains the actual initial and final Qiskit placements for both arms. SWAPs are explicit `swap` operations left in the final circuit, and depth is `QuantumCircuit.depth()`.

Native QR-Map still uses basic routing at level 0 with its own identity slot placement and width-sized path. For each native run, the audit verified that the full taper-only envelope, including slot order and inverse map, matched the native routed export apart from its added `routing` object. The latter preserves both native slot-to-site maps. Neither native placement enters a common routing call.

### Exact Bernstein–Vazirani readout

The original branch simulator reached its limit on the 14-qubit source in EXP-035. The audit evolved one `2^14` statevector for the static source and calculated the full marginal over 13 terminal classical bits. The source returned thirteen ones with probability 1 to numerical precision. For each width-two circuit, the audit propagated unnormalized density matrices over all `2^13` selected outcomes. It summed unobserved measurement branches by dephasing and applied reset by adding the two diagonal blocks into the zero block. The comparison uses full distributions and no shots or probability pruning. The largest total variation distance for Bernstein–Vazirani was `3.33e-16` across native, materialized and routed outputs. The pass criterion was `1e-9`. This establishes classical readout agreement for the ideal all-zero initialization.

### Suite and component scope

The unrestricted Qiskit 2.6.3 suite reported 202 passes and 16 failures on the integration code, compared with 168 passes and 16 failures on `main`. Both runs used the optional T-03 fixture and executed the same 16 failing test IDs. Fifteen failures reach `lower_resets_to_measure_x()`, whose `InstructionSet.c_if()` call is unavailable in this SDK. The remaining failure calls the removed API in its conditional-gate test fixture. The failing Ridge end-to-end and raw-feature tests demonstrate the production limitation. `StaticPlanMaterializer.depth_metrics()` and callers that require its reset-lowered `norm_depth` need the separate modern compatibility work. The audit kept all existing tests and added cross-checks for the exact readout method. The Qiskit 0.45.3 suite passed 186 and reported 32 skips for optional or modern-only cases. [Separate compatibility branch](https://github.com/atenaraeisi/ASTER/tree/c36888a3398a68bdd0eceb342ad3e38bf005acc0)

The audit code changes are limited to the QR-Map adapter's worker import check, the pilot runner, its numerical audit and new tests. The ASTER repair, routing, materializer, Ridge and existing test implementations are identical to `6888012`. The workspace QR-Map checkout and the freshly cloned pinned checkout both report clean tracked and untracked status.

## Set up the two environments

The external repository is pinned at `0f3df5be9b26e4704079538ffff089027fcc29f3` (QR-Map 0.1.0). On the audit run, both interpreters used CPython 3.12.10 and Qiskit 2.6.3. The runner records the imported versions, QR-Map's schema digest, and the numerical and schema-validation dependency versions. The adapter verifies the worker's imported package path against the pinned checkout. [QR-Map checkout](https://github.com/atenaraeisi/QR-Map/tree/0f3df5be9b26e4704079538ffff089027fcc29f3)

With an existing checkout, set `$qrRoot` to it. For a fresh checkout, use the commands below from the ASTER root. The worker environment can live outside the QR-Map checkout. The adapter loads the package directly from the pinned `src` directory and disables bytecode writes.

```powershell
# Only needed if you do not already have the pinned checkout.
git clone https://github.com/atenaraeisi/QR-Map.git ../QR-Map
git -C ../QR-Map switch --detach 0f3df5be9b26e4704079538ffff089027fcc29f3
$qrRoot = (Resolve-Path ../QR-Map).Path

# Use an existing worker Python if it already runs Qiskit 2.6.3.
py -3.12 -m venv .venv/qr-map-worker
$qrPython = (Resolve-Path .venv/qr-map-worker/Scripts/python.exe).Path
& $qrPython -m pip install -c "$qrRoot/requirements-validation.txt" 'qiskit==2.6.3'

# Create an isolated ASTER evaluation environment.
py -3.12 -m venv .venv/qr-map-eval
$modern = (Resolve-Path .venv/qr-map-eval/Scripts/python.exe).Path
& $modern -m pip install -c "$qrRoot/requirements-validation.txt" -e '.[test,qasm3,qr_map]' 'qiskit==2.6.3' 'networkx==3.6.1' 'pandas==3.0.5'
& $modern -m pip check
```

Clean reproduction used a local ASTER clone at audit code commit `7752ef379317a9d8b8c3b8471ddc22b246e4b7ff`, a fresh GitHub clone of the pinned QR-Map revision, and fresh evaluation and worker environments. The six benchmark files and two includes were recovered byte-for-byte from their SHA-256-verified T-03 archives. All 34 QR-Map adapter and readout tests passed in the clean evaluation environment. Git blob `54a64c24d93483c242d4f71af3bd5536c6620c87` identifies the same schema in both QR-Map checkouts. Raw schema hashes differ because the existing checkout has LF and the clean checkout has CRLF. The audit verified byte equality after line-ending normalization and identical parsed JSON.

The older evidence used the documented `qcompile-env` and an external 2.6.3 worker. To replay it, run the original `6888012` runner in that 2.5.2 evaluation environment. [Historical pilot JSON](../reports/qr-map-pilot.json)

## Run

```powershell
& $modern -B examples/repair_and_route_qasm.py examples/sample_static.qasm --generator QR-Map --optimization-level 2 --qr-map-root $qrRoot --qr-map-python $qrPython --out-dir results/qr-map-example

$env:ASTER_QR_MAP_ROOT = $qrRoot
$env:ASTER_QR_MAP_PYTHON = $qrPython
& $modern -B -m pytest -q --tb=short

foreach ($level in 2,3) {
    & $modern -B scripts/run_qr_map_pilot.py --optimization-level $level --qr-map-root $qrRoot --qr-map-python $qrPython --dataset results/t03_dataset_v2 --out "results/qr-map-pilot-qiskit263-opt$level.json"
}
```

The pilot takes the existing T-03 v2 dataset root. Select the six `COHORT` IDs from the benchmark manifest to stage just the required archive members. Copy the `archive_member` bytes for each row to its `dataset_relative_path`. Use `QASMBench-master.zip` for the five QASMBench members and `results.zip` for the MQT graph-state member. Copy the two `qelib1.inc` members from QASMBench using the same columns of the support-file manifest. The loader checks the raw files and includes against their manifest hashes. [Cohort](../scripts/run_qr_map_pilot.py) · [Benchmark manifest](t03/v2/benchmark_manifest.csv) · [Support-file manifest](t03/v2/support_files.csv) · [Archive provenance](EXTERNAL_BENCHMARKS_README.md#4-provenance-and-reproducibility)

For native execution on a raw QR-Map example, the pinned package can also be run directly. Run from ASTER so the output paths stay there.

```powershell
$savedPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $qrRoot src
    & $qrPython -B -m qr_map "$qrRoot/examples/figure5.qasm" --seed 200 --routed results/qr-map-native.qasm3 -o results/qr-map-native.json
} finally {
    $env:PYTHONPATH = $savedPythonPath
}
```

## Adapter and scope

- The adapter hands the same logical circuit to the worker in QPY and checks the exported input digest. ASTER's example and pilot normalize before generation. The original logical and classical indices survive normalization and QPY serialization. ASTER reads only the JSON handoff for plan conversion.
- The pinned upstream v1 JSON Schema validates the envelope. Additional checks establish slot coverage, edge direction and order, both widths, the inverse slot map, the reuse cap, and optional physical placements. ASTER checks that local qubit dependencies allow each boundary and that the combined graph is acyclic.
- `QRMapAdapter.generate(circuit)` returns a `QRMapPlan` with a canonical `plan`, the total `full_width`, and the complete native JSON. `native_record()` returns the envelope as a dictionary. Use `import_plan(circuit, text, source_sha256=...)` for a matched export. For CLI exports, give the digest of the bytes the QR-Map CLI read, and verify any relevant QASM includes separately. API exports with a null source digest can omit that argument.
- Inactive and measurement-only wires stay as singleton slots and contribute to full width. ASTER canonicalizes the order between chains while preserving direction within a chain. QR-Map's slot order and any routed placement remain traceable in the native JSON. Both ASTER arms derive placement through the same common router.
- Supported input is static, bound, and uses one- and two-qubit gates with optional terminal per-wire readout into distinct classical bits. ASTER rejects all-inactive inputs, duplicate measurements, overwritten readout destinations, dynamic or prelaid circuits, and QR-Map basis-translated envelopes. To evaluate wider composite gates, normalize the logical circuit in ASTER before generation. Unmeasured predecessors use ASTER's standard reset behavior. Native QR-Map can expose scratch readout bits, which the readout audit marginalizes.
- The integration uses the existing validity checker, structural search, materializer, and router. The demo's QASM2 export moved to the Qiskit function supported by both tested environments. The historical Ridge feature path still depends on Qiskit 0.45.3's conditional-reset API. The pilot uses model-free search.

## EXP-035 validation

The cohort was fixed before measuring repair outcomes. It uses all five OpenQASM 2 cases from the T-03B representation pilot plus its MQT graph-state case, spanning six families and declared widths from 2 to 14. Three initial plans reduced width and three kept the declared width. Every row appears in the results. [T-03B pilot](t03b/completion.md#ten-circuit-representation-pilot) · [Machine-readable results](../reports/qr-map-pilot.json)

1. **Native QR-Map.** Qiskit 2.6.3 runs the standalone restore and basic router, optimization level 0, on its own width-sized bidirectional path with identity slot placement and seed 200. Native metrics and placement are recorded independently.
2. **QR-Map initial plan with ASTER.** ASTER materializes the imported chain plan and routes it with Qiskit 2.5.2 using the existing default level-1 SABRE configuration.
3. **QR-Map with ASTER repair.** Structural beam search uses seed 2026 and a 120-candidate budget over up to three steps. The frozen proposal goes through the same ASTER materializer and router as the initial plan. Both arms use seed 200, the same bidirectional line with `max(2, initial full width)` sites, identical default SABRE trial policy and no supplied placement or basis. SWAP count is the number of explicit `swap` operations in the returned circuit. Depth is Qiskit's `circuit.depth()`. The JSON records both the proposal and the SWAP guard's selected output. Positive, zero and negative paired differences all use initial minus proposal.

ASTER checked the exact ideal classical marginal on the source readout bits from the all-zero input before and after routing and compared it with the original circuit. The limit was 14 qubits, 256 measurement/reset branches and total variation distance `1e-9`.

| Case | Original width | QR-Map width | Repaired width | ASTER SWAPs before → proposal | ASTER depth before → proposal | Native SWAPs / depth | Exact readout |
|---|---:|---:|---:|---:|---:|---:|---|
| Deutsch | 2 | 2 | 2 | 0 → 0 | 4 → 4 | 0 / 5 | Passed |
| Bell | 4 | 3 | 3 | 0 → 0 | 18 → 18 | 0 / 26 | Passed |
| W state | 3 | 3 | 3 | 2 → 2 | 21 → 21 | 4 / 24 | Passed |
| Adder | 10 | 10 | 10 | 15 → 15 | 116 → 116 | 63 / 123 | Passed |
| Bernstein–Vazirani | 14 | 2 | 2 | 0 → 0 | 64 → 64 | 0 / 65 | Unverified: original circuit exceeded branch limit |
| Graph state | 8 | 5 | 5 | 3 → 0 | 17 → 10 | 4 / 16 | Passed |

All six sources reached routing and both common arms preserved full width. The graph-state repair changed chains and the SWAP guard selected the proposal. Five cases tied, including the case with unverified readout. The data are descriptive for these circuits and this seed. A second execution reproduced the plan records, widths, routing metrics, guard decisions and semantic outcomes for all six cases. The JSON includes generation, search, pair materialization, routing, semantic-audit and elapsed times. If the plans match, both arms reference the same routing observation.

The focused modern suite passed 93 tests, including the cross-environment canonical gate registry test. The Qiskit 0.45.3 suite passed 182 tests and skipped 32. The modern full suite passed 198 tests and reproduced the same 16 failures as ASTER main. All 16 use Qiskit's removed `InstructionSet.c_if` API. The QR-Map tests exercise a changed plan through the modern common pipeline and check readout before and after routing. CaQR, DQCC and GidNET regression coverage is at the explicit-plan adapter interface.
