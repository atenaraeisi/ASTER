# T-03B completion report

The 250-row T-03 v2 audit is complete. All 148 predefined 10–40-qubit primary candidates have an outcome, and 121 meet the evidence requirements for downstream screening. All raw rows remain in the dataset. The audit measures input quality and reproducibility. Actual fixed-width repairability remains a downstream measurement.

## Scope and representation decision

The checkpoint already contained a unified static loader, the `aster-static-v1` normalizer and 42-gate canonical registry, semantic checks, the legacy CaQR bridge, and the audit and comparison tools. This pass added a resumable dataset and historical audit, a fixed representation pilot, source provenance checks, and compact outcome reports. It also made canonical round-trip failure independently reportable and added a bounded ideal readout check to the comparison tool. The T-02 materializer, normalizer, raw dataset, and external CaQR working tree were left intact.

Static QASM3 ingestion admits MQT Bench, SupermarQ, reference QAOA and GRCS data without requiring a lossy QASM2 export. The T-03 v2 manifest contains 118 QASM3 rows. The loader accepts strict QASM2 and the supported static subset of QASM3 through Qiskit, with finite bound real gate parameters, supported inline gate definitions, barriers and terminal measurement per wire. QASM2 uses verified file includes or the recorded parser library where applicable. QASM3 uses the importer’s `stdgates.inc`. The source contract excludes reset, conditions, control flow, mutable classical state, calibration and operations after measurement on the same wire. A reused predecessor must have a terminal measurement. Materialized schedules can contain measurements and resets under the existing T-02 contract.

| Component | Representation requirements |
| --- | --- |
| Loader | Preserves parsed composite gates. Expansion runs separately. |
| `ReuseValidityChecker` | Uses all gate operands in its dependency DAG, accepts composite and wider gates, and checks measured predecessors and acyclicity. A wide atomic gate can impose dependencies that a finer schedule could expose differently. |
| `StaticPlanMaterializer` | Schedules and copies an operation onto its mapped operand tuple. It can materialize composite and wider gates under the normal validity rules. |
| Reference QS-CaQR bridge | Supplies a flat legacy Qiskit circuit. The reference analyzes shared operands, per-wire dependencies, instruction order and depth. Its pair scoring can respond to expansion. It uses legacy Qiskit APIs and accepts the tested parsed QASM2 composites. |
| `StructuralFeatureExtractor` | Uses all operands for layer accounting. Interaction features count exactly two-operand instructions, so an opaque wider gate hides interactions inside it. |
| Canonical interchange and routing | Canonical interchange requires the registry and supports the tested transfer to legacy Qiskit. The existing SABRE transpiler can lower supported definitions for routing. Its routing representation and the study’s feature representation serve different purposes. |

Use one `aster-static-v1` artifact per eligible ID for the main study. Its purpose is to make two-qubit features and legacy interchange reproducible across inputs, and to fix the representation within comparisons. The pilot supports retaining that policy and its resource limits. Keep raw circuits and bounded exceptions in the manifest.

## Ten-circuit representation pilot

Selection used family and width before any ASTER evaluation. QASM2 arms use Qiskit 0.45.3 and the same SHA-pinned include bytes within each pair. The normalized arm is constructed in that same environment. Both arms use the local reference QS implementation with default weights and requested declared width `n - 1`. The reference tree at `b44f773` had pre-existing edits, including removal of two unused pulse imports. The pilot records the hashes of the actual QS source files. For QASM3, both arms use Qiskit 2.5.2 and registered explicit plans of equal width. The plan uses the lexicographically first legal boundary shared by both arms when available, with remaining active qubits in singleton chains. [Pilot evidence](final/representation_pilot.json)

| Format and case | Instructions A → B | Two-qubit operations A → B | Full width A → B | QS generation A → B, ms |
| --- | ---: | ---: | ---: | ---: |
| QASM2 Deutsch 2 | 7 → 7 | 1 → 1 | 2 → 2 | 4.7 → 1.2 |
| QASM2 Bell 4 | 37 → 37 | 7 → 7 | 3 → 3 | 95.4 → 40.6 |
| QASM2 W-state 3 | 9 → 33 | 2 → 9 | 3 → 3 | 26.3 → 3.8 |
| QASM2 adder 10 | 19 → 147 | 1 → 65 | 10 → 10 | 196.5 → 79.7 |
| QASM2 BV 14 | 56 → 56 | 13 → 13 | 14 → 14 | 66.2 → 44.0 |
| QASM3 graph state 8 | 25 → 25 | 8 → 8 | 7 → 7 | — |
| QASM3 Grover 10 | 38 → 33,681 | 0 → 13,022 | 10 → 10 | — |
| QASM3 AE 12 | 42 → 186 | 16 → 87 | 12 → 12 | — |
| QASM3 QAOA 16 | 72 → 120 | 24 → 48 | 15 → 15 | — |
| QASM3 GRCS 16 | 142 → 142 | 30 → 30 | 15 → 15 | — |

- No paired change in logical input-to-output reachability or individual legal reuse boundaries was observed. Raw DAG size, depth and interaction features changed in the five expanded cases. Adder gained 12 quotient edges and 64 cross-chain two-qubit operations. Grover gained 32 quotient edges and 13,022 cross-chain operations. These feature changes occurred at the same width.
- All ten paired QASM2 QS outputs passed ASTER plan validity and materialized. Each pair returned the same plan signature. Bell achieved the requested one-wire reduction. The other four returned valid full-width plans. Timing is one original-then-normalized run per case and includes adapter overhead and potential warm-up, so it is descriptive.
- All ten modern QASM3 explicit-plan arms passed validity and materialized. Direct reference QS on the original QASM3 arms was unavailable. The four inexpensive normalized-only legacy arms produced valid plans. Graph state, AE, QAOA and GRCS yielded full widths 8, 12, 15 and 15, with generation times of 4.7, 145.6, 3,130.4 and 4,532.8 ms. The large normalized Grover arm was left out of legacy QS. Reset-lowered depth is unavailable for reused modern plans under the legacy lowering contract.
- Deutsch, Bell, W-state and graph state passed bounded ideal readout comparisons of each materialized arm against its own source from the all-zero input. The maximum TVD was `3.84e-16`. Wider readout checks remain `unverified`. Normalization evidence for the paired inputs is reported independently. Grover 10 has probe evidence, and AE 12 has incomplete raw-QASM-to-normalized evidence.
- The existing SABRE router ran three exploratory pairs on a line of declared width with seed 200. SWAP count and routed depth were Deutsch `(0, 5) → (0, 4)`, Bell `(0, 27) → (0, 17)`, W-state `(3, 16) → (3, 19)`. The topology, width, settings and seed were fixed within each pair. These diagnostics measure representation effects on an existing plan and give no T-04 repair-quality result.

## Source provenance

**QASMBench.** The pinned archive and all 43 dual-candidate source members and both library files were checked against the local dataset. The archive comment is `357b942396d5c2b7cbc1c229c585a6ef5ccaebac`. Its root README describes collection-wide `qelib1.inc`, and the archive also ships `small/qelib1.inc` beside the small circuits. There is no per-file binding for the three sensitive cases below. Use the nearest archived small library for the 31 identical-hash cases and the nine unavailable comparisons that reference no definition differing between libraries. Use the manifest’s single pinned library when the directory context supplies one. The root has additional gates and its `cu3` adds a control-side phase term. The library definitions remain byte-for-byte unchanged. [Recorded include comparison](evidence/qelib_comparison.csv) · [Archive review](final/provenance.json)

| Unavailable comparison | Root outcome | Small outcome |
| --- | --- | --- |
| Basis test 4 and basis trotter 4 | Normalize | `parser_error` for undefined `swap` |
| Shor 5 | `mid_circuit_measurement` | `parser_error` for undefined `cswap` |
| BB84 8 and IPEA 2 | `mid_circuit_measurement` | Same code |
| Inverse QFT 4 and QEC syndrome 5 | `unsupported_classical_condition` | Same code |
| HHL 10 and VQE UCCSD 4, 6, 8 | `parser_error` for undefined `q` | Same error |
| VQE 4 | `parser_error` for undefined `sx` | Same error |

Basis test, basis trotter and Shor remain `ambiguous_provenance`. Their required gate is absent from the nearby library and the archive does not bind them to the root alternative. The archived root outcome for Shor also establishes a static-contract limitation for that arm. The prior 43-circuit audits were reused for this review. Their 31 matching hashes and zero differing hashes apply to the comparable rows. SAT 11 used the existing source-hash-pinned header recovery.

**Recovered AE exports.** All six QPY and raw QASM hashes, job records, original failure records and retry metadata matched. Qiskit 2.6.3 read the QPY files. The check compared every top-level operand tuple and measurement destination. All 1,586 instructions in the six inverse-QFT direct definitions were checked using ordered local operands and at most four-qubit child operators. The six raw QASM exports fail phase-sensitive provenance at the recorded two-qubit replacements. All 126 mismatches agree up to a scalar phase locally, with maximum aligned error `1.69e-14`. The aggregate phase differs from zero for all six circuits. The audit preserves this finding separately from the semantic evidence for normalizing each parsed QASM file. All six are held from screening. [Per-operation evidence](final/provenance.json)

**GRCS.** All twelve exports passed provenance verification. The two archives matched their pinned commit blobs at `f4981a798219c20860ad0926a36b93bcfe3471ca`, the retained members and QASM hashes matched, and 2,466 source operations agreed in order, operands and local matrices. Cycle ordering and disjointness were checked. Each export adds terminal `q[i] → c[i]` readout, as recorded. No whole-circuit matrix was constructed for AE or GRCS. [Per-source evidence](final/provenance.json)

## Frozen audit and dataset coverage

Python 3.12.10, Qiskit 2.5.2 and `qiskit-qasm3-import` 0.6.0 were used for T-03 v2. Limits were 50,000 output instructions, 200,000 expansion steps, depth 32, a 15-second cooperative normalization limit and a 120-second subprocess timeout. Semantic limits were 512 local checks at width at most 4, 50,000 work units, absolute and relative tolerances `1e-9`, full operator limit 6 qubits, probe limit 10 qubits, and three seeded random probes plus the zero state with seed 3703. Existing pilot settings were retained. Six compatible checkpoint rows were reused after checking the manifest, environment/parser versions, limits, include and raw hashes, and canonical artifact hashes. The 244 other rows ran in batches of 24 with three workers. The case receipt window was about eight minutes. The historical audit ran concurrently.

| Source | Raw verified | Parsed | Normalized and round-tripped | Exact | Operator | Compositional | Probes | Unverified | Screening eligible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MQT Bench | 64 | 64 | 62 | 25 | 2 | 24 | 4 | 7 | 51 |
| QASMBench | 132 | 117 | 93 | 0 | 25 | 50 | 2 | 16 | 75 |
| SupermarQ | 30 | 30 | 30 | 30 | 0 | 0 | 0 | 0 | 30 |
| Reference QAOA | 12 | 12 | 12 | 0 | 0 | 12 | 0 | 0 | 12 |
| Reference GRCS | 12 | 12 | 12 | 12 | 0 | 0 | 0 | 0 | 12 |
| **Total** | **250** | **235** | **209** | **67** | **27** | **86** | **6** | **23** | **180** |

| Declared qubits | Raw verified | Parsed | Round-tripped | Screening eligible |
| --- | ---: | ---: | ---: | ---: |
| 2–5 | 31 | 26 | 23 | 23 |
| 6–9 | 21 | 19 | 18 | 13 |
| 10–20 | 76 | 72 | 67 | 60 |
| 21–30 | 46 | 45 | 43 | 40 |
| 31–40 | 26 | 26 | 24 | 21 |
| 41+ | 50 | 47 | 34 | 23 |

The 41 cases without a canonical artifact comprise 12 parser errors, 3 include ambiguities, 13 unsupported static inputs and 13 normalization resource failures. No dataset worker timed out, no case was pending and no manifest width mismatch was observed. Both Grover 11 and 12 hit the instruction cap. The audit manifest keeps identity, parsing, normalization, round trip, semantic evidence, provenance, structural duplicate membership and screening eligibility separate. `passed_exact`, `passed_operator` and `passed_compositional` meet the semantic threshold. `passed_probes`, `unverified`, `failed`, `timeout`, `unsupported` and `ambiguous_provenance` remain distinguishable. Counts by all 47 families and 83 exact widths are recorded. [Audit manifest](final/audit_manifest.csv) · [Full counts](final/audit_summary.json)

**Structural duplicates and historical overlap.** The 209 published T-03 hashes were all distinct. CaQR_162 was accessible, with 160 campaign-input hashes verified and 146 artifacts published using the original Qiskit 0.45.3 QASM parser and the frozen normalization limits. Fourteen historical inputs exceeded resources. The two campaign final-test reservations, `squar5_261.qasm` and `wim_266.qasm`, had no screening source hash and were excluded from the overlap check. There were zero normalized hash matches across the published sets and zero raw-byte matches across the identity-verified sets. These are structural and raw-byte comparisons. Differing hashes can encode semantically equivalent circuits. [CaQR_162 outcomes](final/caqr162_audit.csv) · [Cross-dataset summary](final/audit_summary.json)

## Software outcomes and remaining work

The legacy regression suite passed 176 tests with 5 skips and 65 existing deprecation warnings. The modern focused suite passed all 46 tests, including the legacy peer check for the canonical registry. A subsequently added artifact-round-trip failure regression passed independently in both environments. T-02 regression tests passed as part of the legacy suite. Outcome files were checked against the manifest and pilot receipts, and a simulated pilot timeout confirmed that a partial report is never published.

T-03B’s bounded infrastructure and audit criteria are satisfied. The documented evidence gaps remain attached to their rows. DQCC and GidNET external verification is explicitly deferred because those implementations are unavailable. Future screening can start from the eligible rows, grouped by source, family and width. A repairable cohort, controlled routing, and any fixed-width repair quality claims are downstream. Resolving the three include ambiguities requires per-circuit provenance from the source. Reopening the six AE cases requires a phase-preserving export with its own hashes and a repeat of the QPY comparison.

## Reproduce or resume

Run from the ASTER root with the existing local environments and data. Commands preserve the previous experiments under their own output directories. Each audit can resume with the same command and output directory. A budget of zero refreshes summaries from existing receipts. The tracked manifests contain every selected or pending row. Run one writer per output directory.

```powershell
$legacy = "$env:USERPROFILE\caqr-qiskit045-env\Scripts\python.exe"
$modern = "$env:USERPROFILE\qcompile-env\Scripts\python.exe"
$mqt = "$env:USERPROFILE\t03-mqt-env\Scripts\python.exe"
$importerSite = "$env:USERPROFILE\qcompile-env\Lib\site-packages"
$modernPath = "src;$importerSite;$env:USERPROFILE\caqr-qiskit045-env\Lib\site-packages"
$caqr = (Resolve-Path '../Qiskit/CaQR-main/CaQR-main').Path
$datasetAudit = 'results/t03b-final-v1'
$history = 'results/t03b-caqr162-v1'
$representation = 'results/t03b-representation-v1'
$reports = 'docs/t03b/final'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'

$env:PYTHONPATH = $modernPath
& $modern -B scripts/run_t03b_dataset.py --out $datasetAudit --budget-seconds 1200 --prior results/t03b-diverse-semantic-retry-v1/audit.json --reports $reports
& $modern -B scripts/run_t03b_representation_pilot.py --audit $datasetAudit --out $representation

$env:PYTHONPATH = 'src'
& $legacy -B scripts/run_t03b_dataset.py --out $history --root "$caqr/benchmarks" --campaign results/caqr_162_results_materializer_ridge_v2 --budget-seconds 700 --reports $reports
& $legacy -B scripts/run_t03b_representation_pilot.py --caqr-root $caqr --out $representation
& $legacy -B scripts/run_t03b_representation_pilot.py --caqr-root $caqr --audit $datasetAudit --out $representation
& $legacy -B -m pytest -q --tb=short

# The provenance script imports only the QASM3 importer and its parser dependencies from the adjacent environment.
& $mqt -B scripts/check_t03b_provenance.py --out "$reports/provenance.json" --grcs "$env:USERPROFILE\Downloads\GRCS" --qasmbench-archive "$env:USERPROFILE\Downloads\QASMBench-master.zip" --importer-site $importerSite

$env:PYTHONPATH = $modernPath
& $modern -B scripts/run_t03b_dataset.py --out $datasetAudit --budget-seconds 0 --provenance "$reports/provenance.json" --history "$history/audit.json" --reports $reports
& $modern -B scripts/run_t03b_representation_pilot.py --out $representation --summary "$reports/representation_pilot.json"
$env:ASTER_T03B_PEER_PYTHON = $legacy
& $modern -B -m pytest -q --tb=short tests/test_t03b_qasm.py
Remove-Item Env:ASTER_T03B_PEER_PYTHON
git diff --check
```

Omit `--prior` when the checkpoint artifacts are unavailable. For fresh evidence after changes to an input or protocol, choose a new output directory. Large canonical artifacts, full comparison reports, logs and case receipts are under `results/`.
