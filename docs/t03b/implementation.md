# ASTER T-03B implementation report

This report describes the implementation checkpoint. The [completion report](completion.md) gives the final include decisions, dataset audit and representation pilot.

The static ingestion, normalization, interchange, and audit infrastructure is implemented. Full dataset coverage, algorithm comparisons, and routing impact remained open at this checkpoint.

## Targeted follow-up

- The representation comparison now normalizes interaction rows into hashable tuples before taking set differences. An interaction row gives the ordered operands and multiplicity. Gate identities remain in the input hash and canonical representation. The report records variant input SHA-256, parser and include provenance, explicit plan file SHA-256, canonical plan signature, and the relevant reference QS source file hashes when generating plans. Invalid plans, materialization failures, and routing failures have separate statuses. Representation differences carry `semantic_equivalence: not_assessed`.
- Audit reports use schema v2. Each run publishes an `in_progress` report with a run ID, manifest SHA-256, and expected IDs before processing. Each case is checkpointed under that ID. A `complete` report contains a terminal outcome for every selected row, including failures and timeouts. Comparisons reject incomplete reports, mixed-run rows, older reports without lifecycle metadata, changed manifests where accessible, and missing or hash-mismatched artifacts. Use separate output directories for concurrent audits.
- Each artifact must round-trip through the current Qiskit environment before the audit publishes it. Structural duplicate groups and cross-report hash matches include all published normalized hashes, regardless of semantic status. The separate `semantic_validation_eligible_ids` field requires exact structure, complete compositional verification, or full operator agreement. Probe-only, sampled-local-only, failed, unverified, timeout, and worker-error outcomes remain visible and are ineligible under this criterion. Parsed qubit and classical-bit counts, width mismatches, and manifest source and family provenance are recorded separately. Resolve manifest discrepancies before using those rows for width-based selection.

## Baseline and existing code

The clean starting branch was `feat/t03b-unified-qasm` at `3ec1c50`. Its parents contain the completed T-03 collection and the T-02 materializer fixes. The tracked T-03 v2 metadata records 250 raw candidates, 47 provisional families, 148 primary candidates at 10–40 qubits, zero exact raw-byte duplicate groups, one missing header, and six recovered Amplitude Estimation exports. The user supplied a 38-test T-02 baseline. It establishes regression coverage, while numerical, depth, routing, scalability, and ranking conclusions remain open.

| Existing component | Finding and use in T-03B |
| --- | --- |
| Loading and serialization | Legacy examples and campaigns use `QuantumCircuit.from_qasm_file` and QASM2 serialization. The T-03 scripts already use the modern QASM3 importer and a separate legacy parser for a conversion experiment. The new shared path uses Qiskit parsers directly. Historical entry points retain their historical behavior. |
| Plans and dependency graphs | `ReusePlan` stores ordered chains over gate-active logical IDs. `ReuseValidityChecker` builds Qiskit DAGs with and without terminal measurements, removes barriers for dependency checks, and enforces measured reuse predecessors and global acyclicity. The new code uses the same source-support checks and leaves the plan, graph, and validity rules intact. |
| T-02 compiler | `StaticPlanMaterializer` schedules dependencies and reuse boundaries, preserves readout, and inserts one reset per reuse edge before the successor lifetime. It preserves unused declared wires in full-width accounting. The new CaQR path uses this compiler unchanged. |
| Features and routing | `StructuralFeatureExtractor` counts exactly two-operand instructions as interactions. The existing `FrozenFeatureNormalizer` scales feature vectors. It has no circuit normalization role. The comparison tool reuses the feature extractor and existing optional SABRE router. |
| Semantic auditing | The existing compiler audit branches on measurements and resets for small materialized circuits. Its new static validation path compares unitary evolution and checks readout separately. The older conversion audit used phase-aligned probes. |
| External adapters | `CaQRChainsAdapter`, `GidNETChainsAdapter`, and `DQCCChainsAdapter` already accept a circuit and explicit chains, with optional ID remapping and a compiler callback. The new reference execution method extends only the CaQR adapter. |
| Existing coverage | Tests exercise chain adapters, plan validity, materialization, reset placement and semantics, features, search, and routing. The full legacy software suite was used for regression testing. |

## Static input and include contract

- `circuits.load_qasm(path)` and `parse_qasm(bytes)` preserve raw bytes, raw SHA-256, parser provenance, include provenance, and the original parsed circuit. The explicit header selects strict Qiskit OpenQASM 2.0 or the supported static subset of OpenQASM 3, 3.0, or 3.1 through `qiskit.qasm3.loads`. QASM3 is loaded directly. The paths used for include provenance are outside the normalized hash.
- Source operations may be supported unitary gates, custom gates with supported definitions, top-level barriers, or terminal measurements. Parameters are finite, bound real scalars representable as binary64 after parsing. Qubit and classical-bit order, register structure, metadata, readout destinations, and phase are retained in the in-memory normalized circuit. A source may leave logical qubits unmeasured. As in T-02, a measurement is terminal per wire and a reused predecessor must be measured. A materialized circuit can contain measurements and resets inside its schedule.
- The source contract rejects reset, a later gate on a measured wire, conditions, control flow, runtime classical storage, unbound parameters, nonunitary instructions, source physical layout, calibrations, and opaque or unsupported gate definitions. Nonunitary instructions and directives inside gate definitions are outside this policy. Parser-level rejection is recorded separately when the importer cannot express a construct at all.
- Explicit QASM2 include overrides take priority. Otherwise, each relative include must resolve to one file across the specified search directories. With no file candidate, `qelib1.inc` may use Qiskit's built-in definition set, identified by the Qiskit version. Include lookup never searches the current directory implicitly. External QASM2 include contents are SHA-256 identified and inlined before parsing because Qiskit treats the `qelib1.inc` name specially. Nested names use the same search roots, and repeated include branches count toward the 4 MiB expanded byte limit. Include nesting is limited to 16. QASM3 external includes are outside the supported importer contract. Its `stdgates.inc` comes from the importer, and inline custom definitions are supported.
- T-03 v2 lists QASMBench library hashes `1d61fe5f4b06b165b26d6dbacbabeffe67e88ecd6a0f4cc6dbeebd23f1daad11` at the collection root and `d5daa23fa05f73acd0a140ea0e0db587d80ecc47038776f133aeb20a926ae0e0` under `small`. The audit verifies the chosen file against the manifest. The 43 rows with both candidates report `ambiguous_include` unless the run explicitly selects `--qasmbench-small-qelib small` or `root`. The commands below choose `small` for dual-candidate rows. This choice is recorded and should be fixed across any comparison.
- Header recovery is opt-in and pinned to the original SAT file SHA-256 `a876bce6261e0c6b2eff07cca8606a6937fe37ba46d8b1c28cc735d9c8fa325e`. The batch also checks its exact QASMBench row path. It inserts the QASM2 header into parser input and records the recovery without writing to the source file.

## Normalization, hashing, and validation

`aster-static-v1` preserves an explicit set of standard one- and two-qubit gate classes, including standard rotations, Pauli and Clifford gates, phase gates, closed-control gates, and SWAP-family gates. The complete registry is in `circuits/normalization.py`. Custom names and operation arity alone cannot qualify a gate as primitive. Composite, open-controlled, and multi-qubit gates expand depth-first in source order using Qiskit gate definitions with their bound parameters and phase. A gate whose definition supplies no supported expansion gets an explicit failure. Top-level barriers retain their operand order and stream position relative to each expanded gate. ASTER validity, feature extraction, and the T-02 materializer still use their existing barrier policy. The normalizer applies no layout, transpiler optimization, routing, or gate cancellation.

The default resources are 50,000 output instructions, 200,000 visited instructions, depth 32, and 15 seconds of cooperative normalization time. The batch additionally enforces an independent 45-second wall timeout per case in a subprocess, including parsing and validation. Cooperative checks cannot interrupt a blocked parser or a single long-running Qiskit definition call. The per-row report keeps stage outcomes, original and normalized instruction/gate/two-qubit counts and Qiskit depth when available, elapsed time, policy, selected includes, and validation evidence. Individual case records and normalized artifacts persist across interrupted runs. Rerunning selected IDs is supported. Each `audit.json` describes its current selection.

Canonical JSON uses the version, declared bit counts, ordered instruction identities, ordered bit indices, measurement destinations, barrier operands, and global phase. Parameters and phase use binary64 hexadecimal strings, with both zeros encoded identically. Qiskit reduces its circuit phase modulo a full turn. Gate aliases are distinct identities under the policy. Comments, whitespace, filenames, register names or grouping, and arbitrary annotations do not enter the hash. Equal SHA-256 values indicate the same serialized representation under this version. General circuit equivalence can also hold between different representations. The artifact round-trips through `circuit_from_canonical` with flattened bit registers and reserialization checks.

Call `compiler.semantic_audit.validate_normalization(loaded.circuit, normalized_result)` for static validation. It checks source support, bit counts, and ordered measurement and barrier operands. For a traced normalization, it verifies that every composite has exactly one ordered and bounded span, retained instructions match at their positions, expanded operands stay within the source gate's operand set, and the declared expansion phases sum with the source phase to the target phase modulo a full turn. Local operators compare the resulting ordered operand mapping and each declared expansion phase against Qiskit's evaluation. For composite gates, Qiskit can evaluate the reference operator from the same definition.

| Result | Evidence |
| --- | --- |
| `passed_exact` | Identical canonical primitive structure, including retained operation identities, bit order and exact phase. |
| `passed_operator` | Full phase-sensitive unitary agreement within tolerance. The default operator gate is 6 qubits. |
| `passed_compositional` | Structural and phase-accounting checks pass and every expansion has a passing local operator comparison. The tolerances apply per expansion. Aggregate numerical error can accumulate across the circuit. |
| `passed_probes` | Phase-sensitive agreement on the zero state and three deterministic random inputs by default, up to 10 qubits. This is sampled evidence. |
| `unverified` | Available evidence is incomplete. A local `sampled` check reports how many of the total expansions were verified. An unchecked span can have valid structural bounds and still contain a semantically wrong operation or in-span operand assignment. |
| `failed` | A structural, phase-accounting, or numerical mismatch was found. |

The default local limits are 16 expansions, 4 operands per gate, and 2,000 visited instructions. Local selection takes the first expansions that fit the limits. The default absolute and relative matrix tolerances are `1e-9`, and the default aggregate phase-accounting tolerance is `1e-9` radians. Readout is checked separately from simulation. A readout with no later gate on its wire commutes past later gates on other wires. Dynamic materializations use the existing exact classical-readout audit when feasible.

## CaQR compatibility and smoke results

The inspected reference entry point was `caqr.modes.qs.run_qs_caqr`. Its loader takes a QASM path, and its output hook writes the dynamic QASM, reuse map, and ordered chain file. The algorithm consumes a Qiskit circuit and analyzes instruction order, shared operands, per-wire dependencies, and depth. Its QS implementation uses legacy `c_if`, `Qubit.index`, and QASM serialization APIs. The ASTER bridge temporarily supplies an in-memory circuit through the loader hook and captures the existing reuse map through the output hook. Both hooks are restored. The bridge flattens quantum and classical registers while preserving bit positions. With flat quantum registers, register-local indices agree with circuit-wide indices. Flat classical storage gives the reference QS routine one consistent register for its native conditional instructions. ASTER uses the captured plan and its independent checker and compiler for validity and materialization. A native plan can still fail ASTER's validity checks. The bridge does not change QS pair selection, scoring, or dependency code.

Verified environments were Python 3.12.10 / Qiskit 0.45.3 for legacy execution, and Python 3.12.10 / Qiskit 2.5.2 / `qiskit-qasm3-import` 0.6.0 for modern ingestion. The modern environment already contained the importer. The local verification command below exposes its site-packages ahead of the legacy fallback used for installed pytest and NetworkX. No packages or global environments were changed. For future clean use, install the `qasm3` extra in a separate environment. Qiskit objects and QPY are environment-specific here. Transfer a shared normalized circuit with its canonical JSON.

- Real reference QS-CaQR generated `[[0,1],[2],[3]]` from a four-wire QASM2 fixture and from a four-wire QASM3 fixture transferred through modern canonical JSON. ASTER accepted both, with active and full width 3 and one reset. Exact ideal classical probability TVD was `5.55e-17` on each small fixture.
- The 8-qubit QASM3 MQT graph-state audit passed four phase-sensitive probes with zero observed maximum error. Its historical QASM2-converted artifact had the same normalized hash under the same policy.
- Headerless 11-qubit SAT passed parsing and normalization with the pinned recovery. It expanded from 95 to 683 instructions and revealed 252 two-qubit operations. Sixteen local operators passed. The full unitary remained unverified under the default size limit.
- The 10-qubit QASMBench adder recorded ambiguity without a choice. With the explicit small-directory library it passed parsing, normalization, and four probes. It expanded from 19 to 147 instructions.

## Software checks and registry compatibility

From the active repository root. These commands use the already installed local environments.

```powershell
$legacy = "$env:USERPROFILE\caqr-qiskit045-env\Scripts\python.exe"
$modern = "$env:USERPROFILE\qcompile-env\Scripts\python.exe"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = 'src'
& $legacy -B -m pytest -q --tb=short
$env:PYTHONPATH = "src;$env:USERPROFILE\qcompile-env\Lib\site-packages;$env:USERPROFILE\caqr-qiskit045-env\Lib\site-packages"
$env:ASTER_T03B_PEER_PYTHON = $legacy
& $modern -B -m pytest -q --tb=short tests/test_t03b_qasm.py
# The bounded cross-environment registry check can also run on its own.
& $modern -B -m pytest -q --tb=short tests/test_t03b_qasm.py -k canonical_gate_registry
git diff --check
```

The registry check instantiates all 42 canonical gate classes using fixed bound angles, validates the canonical artifact's bytes in both environments, and compares each gate's one- or two-qubit matrix with a phase-sensitive `1e-12` tolerance. It covers the tested registry and parameter samples. Repeat it when changing Qiskit versions or the registry. Run the standalone `-k canonical_gate_registry` command with the peer configured to exercise both environments. Clear that variable before the legacy full suite if it remains set from an earlier modern run.

The follow-up legacy suite finished with **176 passed, 5 skipped**, and 65 existing pending-deprecation warnings. The skips cover four QASM3 tests and the optional cross-environment invocation. The modern focused suite finished with **46 passed, 0 skipped**, including the registry transfer from Qiskit 2.5.2 into Qiskit 0.45.3. The first run exposed one test that indexed the semantic checks by position. The test now selects the local operator check by method, and both final suites passed.

## Future dataset audit and representation comparison

For a fresh, separate modern environment, the manual setup command is `py -3.12 -m venv .venv` followed by `& .\.venv\Scripts\python.exe -m pip install -e '.[test,qasm3]'`. Use that Python for `$modern` or use the existing environment with the PowerShell paths above. The existing legacy environment already supports CaQR. For a fresh legacy environment use `py -3.12 -m venv venv` and `& .\venv\Scripts\python.exe -m pip install -e '.[test,qiskit045]'`. Install project-supported optional packages in that environment separately only if needed for other legacy workflows.

Run a selected audit or, later, the full manifest. The normalized artifacts and JSON reports go under the active repository's ignored `results` directory.

```powershell
$manifest = 'docs/t03/v2/benchmark_manifest.csv'
$dataset = 'results/t03_dataset_v2'
$graphId = 'mqtbench__graphstate_indep_opt0_8__55b1f3bd5dab'
& $modern -B scripts/audit_t03b_qasm.py --manifest $manifest --root $dataset --out-dir results/t03b-smoke --id $graphId --id qasmbench__sat_n11__919d214d5a3b
& $modern -B scripts/audit_t03b_qasm.py --manifest $manifest --root $dataset --out-dir results/t03b-include-smoke --id qasmbench__adder_n10__485a03faa769 --qasmbench-small-qelib small
& $modern -B scripts/audit_t03b_qasm.py --manifest $manifest --root $dataset --out-dir results/t03b-full --all --qasmbench-small-qelib small
```

Compare a compatible historical manifest or earlier conversion report. Recreate the prior audit as a completed v2 report before passing it to `--compare-report`. Cross-report matches use the same normalization policy and are structural. Row provenance includes the historical original SHA-256 when the conversion report provides it. Replace the exact ID selection with `--all` for later historical coverage.

```powershell
$history = 'results/t03_mqt_conversion_v1'
& $modern -B scripts/audit_t03b_qasm.py --manifest "$history/conversion_report.csv" --root $history --out-dir results/t03b-history-smoke --id graphstate_indep_opt0_8.qasm --compare-report results/t03b-smoke/audit.json
```

The representation tool records instruction metrics, logical dependency reachability and DAG sizes, ordered interactions, validity and plan signatures, widths, ASTER structural and depth features, and runtime. The reset-lowered `norm_depth` feature for a plan with reuse requires the legacy conditional-reset lowering. The tool accepts explicit plan files and can optionally use existing SABRE routing with a fixed line coupling map and seed. First inspect all three graph-state variants in one modern environment. If plan files from a common compatible generator are available, pass `--plan original=PATH --plan normalized=PATH --plan historical=PATH` with their actual paths to the same command.

```powershell
$row = (Get-Content results/t03b-smoke/audit.json -Raw | ConvertFrom-Json).rows | Where-Object benchmark_id -eq $graphId
$original = Join-Path $dataset $row.dataset_relative_path
$artifact = Join-Path 'results/t03b-smoke' $row.artifact
$historical = Join-Path $history 'graphstate_indep_opt0_8_7e1d73203e551f34.qasm'
& $modern -B scripts/compare_t03b_representations.py --reference original --variant "original=$original" --variant "normalized=$artifact" --variant "historical=$historical" --out results/t03b-representation-structure.json
```

The reference CaQR plan and optional controlled routing comparison runs in the legacy environment. The direct original QASM3 variant is available for modern structural analysis and explicit-plan analysis. Running legacy CaQR on that exact unnormalized variant would require a separately validated interchange preserving its original composite boundaries and phase, or a separately parity-tested modern port of CaQR. Reuse the canonical artifact for the normalized arm. Treat QASM2 conversion as its own historical arm. The line topology below is an example command for later execution. T-04 is required for project-wide routing conclusions with the final controlled device, basis, metrics, and seed protocol.

```powershell
$env:PYTHONPATH = 'src'
$caqr = (Resolve-Path '../Qiskit/CaQR-main/CaQR-main').Path
& $legacy -B scripts/compare_t03b_representations.py --reference normalized --variant "normalized=$artifact" --variant "historical=$historical" --caqr-root $caqr --target-qubits 7 --route-line-width 8 --seed 200 --out results/t03b-representation-legacy.json
```

Freeze the normalization policy and include choice before running any algorithm. Compare algorithms on the same normalized hash. The representation comparison is a separate measurement of the effect of input representation.

## Files and deferred work

- Added `src/qubit_reuse_repair/circuits/{qasm,normalization,canonical,__init__}.py`, the shared static ingestion and artifact APIs.
- Extended `compiler/semantic_audit.py` and `adapters/chains.py`. The frozen CaQR campaign's chain-file ingress now delegates singleton completion to the same adapter.
- Added `scripts/audit_t03b_qasm.py`, `scripts/compare_t03b_representations.py`, and `tests/test_t03b_qasm.py`. Added the isolated modern `qasm3` dependency extra in `pyproject.toml`.
- DQCC is unavailable. External GidNET is outside the workspace. Both chain adapters are covered by existing tests. External verification of either generator is deferred.
- Pending empirical checks include Grover expansion size and limit behavior, Amplitude Estimation QPY-to-QASM provenance, GRCS import validation, the impact of the two `qelib1.inc` choices, normalized overlap with CaQR_162, the full 250-circuit audit, and routing impact. The earlier include smoke tests demonstrate explicit selection on one circuit. They provide no collection-wide basis for choosing an include. Historical conversion SHA fields and canonical round trips alone do not establish original QPY or GRCS provenance.
- The representation-impact comparison, broader semantic studies, controlled routing, repair performance, and model experiments remain deferred. The follow-up edits are confined to the comparison script, audit script, static semantic audit, regression tests, and this report.
