# ASTER — T-03B Experimental Report

## Unified static circuit ingestion, representation normalization, and benchmark qualification

Report date: 28 December 2026  
Task status: Completed within the bounded infrastructure and audit scope; downstream repairability not established.  
Repository: https://github.com/atenaraeisi/ASTER  
Branch: `feat/t03b-unified-qasm`

## 1. Research motivation and scope

ASTER investigates hardware-aware repair of existing fixed-width qubit-reuse solutions. T-03B is an enabling infrastructure task, not a new gate-synthesis algorithm or a general-purpose OpenQASM compiler. Its purpose is to establish a sufficiently diverse, reproducible and semantically qualified input cohort for subsequent reuse and repair experiments.

T-03 collected 250 raw circuits, including 118 QASM3 rows and 132 QASM2 rows. The primary cohort contains 148 circuits with 10–40 declared qubits. Direct static QASM3 ingestion is justified by access to contemporary benchmark sources, rather than by a claim that QASM3 parsing reduces gate counts. The target of 40–60 repairable circuits is a downstream target, not an acceptance criterion for this task.

The supported source contract comprises strict QASM2 and the supported static subset of QASM3, finite bound real gate parameters, supported gate definitions, barriers and terminal measurements per wire. Source reset, runtime conditions, control flow, mutable classical state, calibration and operations after measurement on the same wire are outside the current contract. A reused predecessor must be measured. ASTER may nevertheless generate measurement and reset operations during reuse materialization under the existing T-02 contract. Supporting arbitrary dynamic input circuits is deliberately excluded.

## 2. Implementation and experimental traceability

The unified loader produces a Qiskit QuantumCircuit without requiring an intermediate QASM2 export. Normalization is a separate operation. The `aster-static-v1` policy recursively expands composite gates using Qiskit definitions until reaching an explicit registry of 42 standard one- and two-qubit gate types. It is not a hardware-native basis, a mathematically unique gate set or a novel synthesis method. No routing or hardware optimization is performed by normalization.

The canonical representation records ordered instructions, operand indices, parameters, declared widths, measurement destinations, barriers and global phase. SHA-256 identifies the representation independently of superficial file naming and formatting. Equal canonical hashes establish structural identity under this policy, not a general equivalence theorem; different hashes do not establish semantic inequivalence.

Semantic checks include structural preservation, phase accounting, bounded local operator comparisons, full operator comparisons for small circuits and statevector probes. A compositional pass requires coverage of the relevant expansions and preservation of their ordering and operand mapping. Probe-only evidence is not sufficient for downstream screening. Provenance validation is separate from validation of normalization: a faithfully normalized export may still differ from its original source.

### Version and date register

| Item | Recorded version or status |
|---|---|
| T-03 v2 dataset | ASTER commit `a85c25c` (short ID) |
| T-03B integration starting point | `3ec1c50` (short ID) |
| T-03B final experiments | Working tree on `feat/t03b-unified-qasm`, after checkpoint and before final commit; exact checkpoint HEAD and working-tree patch hash not supplied |
| Final archival commit | Not supplied; record after commit/push, without claiming that the commit existed at experiment time |
| Reference CaQR | `b44f773`, with pre-existing local edits including removal of two unused pulse imports; actual source-file hashes recorded in pilot evidence |
| Legacy environment | Python 3.12.10, Qiskit 0.45.3 |
| Modern audit environment | Python 3.12.10, Qiskit 2.5.2, qiskit-qasm3-import 0.6.0 |
| AE source QPY environment | Qiskit 2.6.3 |
| Execution dates | Initial implementation snapshot dated 25 December 2026; final results available by 28 December 2026. Exact per-run timestamps were not supplied in the completion report. Recover them from original receipts/logs where available. |

All experiments below use the relevant versions in this register unless otherwise specified. The date of this report is not a substitute for the execution timestamp. The supplied completion report and 250-row CSV are the principal evidence for this document; the complete final source tree and raw receipts have not been independently re-executed for this report.

## 3. Experiment E01 — Grover expansion diagnostic

**Objective and hypothesis.** Determine whether removing the QASM3-to-QASM2 export step prevents the large expansion previously observed in Grover circuits. Hypothesis: if the expansion is mainly caused by gate decomposition, direct ingestion followed by equivalent decomposition will produce similar instruction counts.

**Execution date and code.** Diagnostic phase before final completion, reported by 28 December 2026; exact timestamps unavailable. T-03B checkpoint working tree; historical conversion scripts from T-03. Modern Qiskit 2.5.2 for direct audit; historical conversion used the modern environment. Exact historical package snapshot should be retained with its conversion report.

**Benchmarks and seeds.** Seven MQT Bench Grover circuits, widths 6–12. Deterministic decomposition; semantic probe seed 3703 where applicable. No routing or reuse search seed was required.

**Method.** Compare original instruction counts, historical converted counts and direct-QASM3 normalized counts. Default output cap 50,000; separate diagnostic for widths 11 and 12 used 150,000 instructions, 600,000 expansion steps, 90-second normalization limit and 180-second subprocess timeout.

| Qubits | Original | Historical conversion | Direct normalization |
|---:|---:|---:|---:|
| 6 | 17 | 1,201 | 1,201 |
| 7 | 21 | 3,423 | 3,423 |
| 8 | 25 | 7,233 | 7,233 |
| 9 | 31 | 16,627 | 16,627 |
| 10 | 38 | 33,681 | 33,681 |
| 11 | 48 | 66,423 | 66,423 |
| 12 | 60 | 119,445 | 119,445 |

The 10-, 11- and 12-qubit normalized circuits contained 13,022, 25,550 and 45,850 two-qubit operations respectively. Widths 11 and 12 exceeded the default instruction cap. The larger-budget diagnostic did not establish complete semantic validation for them.

**Limitations.** Equal counts do not establish equal canonical hashes or semantic equivalence. The diagnostic uses a particular decomposition policy, not an optimal synthesis procedure. Larger budgets were diagnostic only and were not used to selectively admit these circuits to the final cohort.

**Conclusion.** Direct QASM3 ingestion does not eliminate decomposition expansion. The observed growth is associated with expansion of composite operations, rather than merely the intermediate file format. No claim of an unavoidable lower bound on compiled gate count is justified.

**Raw evidence.** `results/t03_mqt_conversion_v1/conversion_report.csv`, `results/t03b-grover-large-diagnostic-v1/audit.json`; original Grover pilot receipts should be retained under their actual output directory.

**Follow-up.** No additional Grover-specific synthesis research is required for T-03B. Revisit only if the downstream cohort requires these circuits or if representation cost becomes a demonstrated bottleneck.

## 4. Experiment E02 — Diverse semantic-validation pilot and budget calibration

**Objective and hypothesis.** Test whether the loader and normalizer work across heterogeneous sources and whether incomplete semantic evidence is primarily a resource limitation rather than an observed mismatch.

**Execution date and code.** Checkpoint and follow-up diagnostic phase, before 28 December 2026; exact timestamps and HEAD not supplied. Qiskit 2.5.2. The audit CLI was extended to expose local semantic check count and local width limits.

**Benchmarks and seeds.** Sixteen circuits selected by source, family and width, not ASTER performance: eight MQT 24-qubit circuits (QFT, phase estimation, AE, QNN, VQE, QAOA, random circuit, adder); QASMBench adder 10 and SAT 11; SupermarQ GHZ 30, Ising 30, QAOA 10 and VQE 10; reference QAOA 32 and GRCS 30. Semantic seed 3703; three random probes plus zero state when applicable. Reference QAOA generation seed 20261221 for the selected instance.

**Method.** Run the initial audit, inspect incomplete semantic checks, then retry only the six unverified cases with 512 local checks, local width 4, semantic work 50,000 and timeout 120 seconds. Compare canonical hashes across the two runs.

**Numerical results.** All 16 parsed and normalized. Initially nine passed exact structural checks, one passed compositional checks and six remained unverified. The retry produced:

| Circuit | Verified local expansions | Result |
|---|---:|---|
| SAT 11 | 91/91 | Compositional pass |
| MQT QAOA 24 | 272/272 | Compositional pass |
| MQT random 24 | 301/301 | Compositional pass |
| MQT adder 24 | 22/22 | Compositional pass |
| MQT AE 24 | 23/24 | Unverified |
| Reference QAOA 32 | 48/48 | Compositional pass |

All six canonical hashes remained unchanged. The largest reported local absolute error in these retries was approximately 4.44e-16. The remaining AE operation was a 23-qubit inverse QFT expanding into 287 instructions; its dense complex128 operator would require 1 PiB, although its circuit representation is compact.

**Limitations.** The combined 15/16 success count comes from two budgets, not one uniform evaluation. Local checks are numerical and depend on the correctness of the underlying definitions. AE normalization evidence is distinct from later QPY export provenance failures.

**Conclusion.** Increasing a bounded local-check budget resolved five incomplete cases without changing their representation. The final protocol can use this budget uniformly; there is no justification for constructing enormous dense operators.

**Raw evidence.** `results/t03b-diverse-pilot-v1/audit.json`, `results/t03b-diverse-semantic-retry-v1/audit.json` and corresponding canonical artifacts.

**Follow-up.** Final uniform audit (E07); scalable validation of wide composites only if necessary for the research cohort.

## 5. Experiment E03 — QASMBench include sensitivity and provenance

**Objective and hypothesis.** Determine whether the two archived `qelib1.inc` libraries produce different representations or parsing outcomes, and establish a source-grounded include policy.

**Execution date and code.** Checkpoint comparison and final provenance review, reported by 28 December 2026. Exact timestamps unavailable. Qiskit 2.5.2 for paired audit; final provenance runner `scripts/check_t03b_provenance.py`.

**Benchmarks and seeds.** All 43 QASMBench rows with two candidate include files. Deterministic parsing and normalization; semantic seed 3703. No performance-based selection.

**Method.** Process each circuit with the archived root and small libraries separately, using the same semantic budgets as E02 retry. Compare canonical hashes and failure codes. Review archive context and differing gate definitions. The archive comment is `357b942396d5c2b7cbc1c229c585a6ef5ccaebac`.

**Results.** 31 identical canonical hashes, zero differing hashes among comparable rows, and 12 unavailable comparisons. Root parsed three more circuits. The root library contains additional gates and a control-side phase term in `cu3`.

| Unavailable cases | Root | Small |
|---|---|---|
| Basis test 4, basis trotter 4 | Normalize | Undefined swap |
| Shor 5 | Mid-circuit measurement | Undefined cswap |
| BB84 8, IPEA 2 | Mid-circuit measurement | Same |
| Inverse QFT 4, QEC syndrome 5 | Classical condition | Same |
| HHL 10, VQE UCCSD 4/6/8 | Undefined q | Same |
| VQE 4 | Undefined sx | Same |

**Limitations.** No per-file binding establishes the intended library for the three sensitive cases. Matching hashes for 31 cases cannot be generalized to all circuits. More successful parsing is not proof of correct semantics.

**Conclusion.** Use the nearest archived small library for the 31 comparable cases and nine unavailable cases that do not reference differing definitions; use the pinned single library where unambiguous. Hold basis test, basis trotter and Shor as ambiguous provenance. Preserve both libraries unchanged. SAT 11 uses source-hash-pinned header recovery.

**Raw evidence.** `results/t03b-qelib-small-v1/audit.json`, `results/t03b-qelib-root-v1/audit.json`, `docs/t03b/evidence/qelib_comparison.csv`, `docs/t03b/final/provenance.json`, archived QASMBench source and libraries.

**Follow-up.** Resolve the three ambiguous cases only if source-specific evidence becomes available or their inclusion becomes necessary.

## 6. Experiment E04 — Controlled representation pilot

**Objective and hypothesis.** Test whether preserving composite operations versus normalizing them changes dependency reachability, legal reuse boundaries, reuse plans, feature extraction or exploratory routing outcomes. The hypothesis is that normalization can expose interactions without necessarily changing reuse feasibility; its effect is empirical, not assumed.

**Execution date and code.** Final T-03B working tree, results available by 28 December 2026; exact run timestamps unavailable. QASM2 pairs: Qiskit 0.45.3 and local QS-CaQR `b44f773` with recorded edits. QASM3 pairs: Qiskit 2.5.2.

**Benchmarks and seeds.** Ten fixed cases selected by family and width before ASTER evaluation, listed below. QS default weights and requested declared width n−1. No QS random seed was reported. Modern explicit plans use the lexicographically first shared legal boundary where available, with remaining active qubits in singleton chains. Exploratory routing seed 200; semantic seed 3703 where applicable.

**Method.** A = original parsed representation; B = `aster-static-v1`. QASM2 pairs share environment and SHA-pinned includes. QASM3 pairs use equal-width explicit plans, not direct original-QASM3 QS execution. Compare structural properties, validity, materialization, features, bounded ideal readout and selected routing diagnostics.

| Circuit | Instructions A→B | Two-qubit ops A→B | Width A→B | QS time A→B (ms) |
|---|---:|---:|---:|---:|
| QASM2 Deutsch 2 | 7→7 | 1→1 | 2→2 | 4.7→1.2 |
| QASM2 Bell 4 | 37→37 | 7→7 | 3→3 | 95.4→40.6 |
| QASM2 W-state 3 | 9→33 | 2→9 | 3→3 | 26.3→3.8 |
| QASM2 adder 10 | 19→147 | 1→65 | 10→10 | 196.5→79.7 |
| QASM2 BV 14 | 56→56 | 13→13 | 14→14 | 66.2→44.0 |
| QASM3 graph state 8 | 25→25 | 8→8 | 7→7 | N/A |
| QASM3 Grover 10 | 38→33,681 | 0→13,022 | 10→10 | N/A |
| QASM3 AE 12 | 42→186 | 16→87 | 12→12 | N/A |
| QASM3 QAOA 16 | 72→120 | 24→48 | 15→15 | N/A |
| QASM3 GRCS 16 | 142→142 | 30→30 | 15→15 | N/A |

**Results.** No observed paired difference in logical input-to-output reachability or individual legal reuse boundaries. All ten QASM2 arms returned valid plans and materialized; each pair had identical plan signatures. Only Bell achieved the requested reduction. All ten modern explicit-plan arms passed validity and materialized. Adder gained 12 quotient edges and 64 cross-chain two-qubit operations; Grover gained 32 quotient edges and 13,022 cross-chain operations. Four normalized-only legacy QS cases (graph state, AE, QAOA, GRCS) returned widths 8, 12, 15, 15 and times 4.7, 145.6, 3,130.4, 4,532.8 ms respectively. Grover was omitted from this legacy arm due to cost.

Deutsch, Bell, W-state and graph state passed bounded ideal readout checks against their respective source arms from zero input; maximum TVD 3.84e-16. Wider checks remain unverified. Grover 10 has probe evidence; AE 12 has incomplete normalization evidence and later failed export provenance.

Exploratory SABRE routing on a line of declared width, seed 200:

| Circuit | SWAPs A→B | Routed depth A→B |
|---|---:|---:|
| Deutsch | 0→0 | 5→4 |
| Bell | 0→0 | 27→17 |
| W-state | 3→3 | 16→19 |

**Limitations.** Ten circuits are not a representative proof of invariance. Four of five QASM2 pairs had no width reduction. QASM3 explicit plans are not equivalent to independent reference reuse generation. Timings are single original-then-normalized runs, potentially affected by warm-up and adapter overhead. Routing is exploratory, not modern heavy-hex repair evaluation. Zero-input readout is not general channel equivalence. Reset-lowered depth is unavailable for reused modern plans under the legacy lowering contract.

**Conclusion.** Retain `aster-static-v1` as a fixed, reproducible feature and legacy-interchange policy, not as an optimal decomposition. The checker and materializer can process composite operands, whereas interaction features count exactly two-operand instructions and can miss interactions hidden inside wider gates. No evidence establishes that normalization improves reuse width or repair quality.

**Raw evidence.** `results/t03b-representation-v1/`, `docs/t03b/final/representation_pilot.json`, `scripts/run_t03b_representation_pilot.py`, `scripts/compare_t03b_representations.py`.

**Follow-up.** Validate DQCC/GidNET compatibility when available. Use a fixed representation for main experiments; revisit alternative representations only if downstream evidence warrants it.

## 7. Experiment E05 — Recovered AE export provenance

**Objective and hypothesis.** Determine whether the six recovered amplitude-estimation QASM3 exports faithfully preserve the source QPY circuits, including phase-sensitive local operations.

**Execution date and code.** Final provenance pass, reported by 28 December 2026; exact timestamp and final commit unavailable. `scripts/check_t03b_provenance.py` in the final working tree; Qiskit 2.6.3 with the adjacent QASM3 importer and parser dependencies.

**Benchmarks and seeds.** Six MQT Bench 2.4.0 AE circuits, widths 12, 16, 20, 24, 28, 32; original generation seed 20261221. Deterministic provenance comparisons.

**Method.** Verify QPY and QASM hashes, original failure and retry records, top-level operand tuples and measurement destinations. Compare local matrices and ordered operands. Inspect inverse-QFT direct definitions using child operators of at most four qubits, without constructing a full wide operator.

**Results.** All six sets of hashes and records matched. All 1,586 instructions in the six inverse-QFT direct definitions were checked. All six exports failed phase-sensitive provenance at the recorded two-qubit replacements. All 126 local mismatches agreed up to scalar phase, with maximum aligned error 1.69e-14. Aggregate phase differed from zero for all six circuits. Six circuits were held from screening.

**Limitations.** A global scalar phase alone does not alter standalone measurement probabilities. The reported failure concerns the stricter phase-preservation contract, not demonstrated observable inequivalence. Phase differences may matter when operations are controlled or embedded differently; no such failure is established here. The test is numerical and does not construct full operators.

**Conclusion.** Preserve the raw exports and report the provenance discrepancy independently of normalization. Exclude these six conservatively under the frozen policy; do not describe them as proven physically incorrect.

**Raw evidence.** `docs/t03b/final/provenance.json`, `results/t03_mqt_ae_retry_v1/retry_report.csv`, original QPY files and recovered QASM files retained in `results/t03_dataset_v2/reports/extension_evidence/t03_mqt_ae_retry_v1/` and `results/t03_dataset_v2/raw/t03_mqt_ae_retry_v1/`.

**Follow-up.** Only if needed, regenerate phase-preserving exports, assign new hashes, and repeat source comparisons. Do not silently relax the acceptance policy after seeing results.

## 8. Experiment E06 — GRCS source-import verification

**Objective and hypothesis.** Verify that reference random-circuit imports preserve the source operations, order and operands, with the documented addition of terminal readout.

**Execution date and code.** Final provenance pass, reported by 28 December 2026; exact timestamp unavailable. Final provenance runner; Qiskit 2.6.3 environment used for provenance. Source repository `sboixo/GRCS`, commit `f4981a798219c20860ad0926a36b93bcfe3471ca`.

**Benchmarks and seeds.** Twelve fixed archived instances: 4×4 and 5×6 grids, maximum cycle indices 11, 12, 15, instances 0 and 1. No new random generation seed; archive instance identifiers define the inputs.

**Method.** Verify pinned archive blobs, retained members and QASM hashes; compare operation order, operands and local matrices; check cycle ordering and disjointness. Confirm added terminal q[i]→c[i] readout. Source mappings include H, T, CZ and half rotations RX(pi/2), RY(pi/2).

**Results.** 12/12 imports passed provenance; 2,466 source operations agreed. Both archives and all retained member hashes matched. No full-circuit matrix was constructed.

**Limitations.** This is a source-to-export structural and local numerical check, not a hardware execution test. Added measurements are an explicit benchmark adaptation rather than part of the original unitary source.

**Conclusion.** All twelve GRCS imports satisfy the recorded provenance policy and qualify for subsequent screening after the final audit.

**Raw evidence.** `docs/t03b/final/provenance.json`, `results/t03_reference_grcs_v1/`, retained original members and source archives, `scripts/import_t03_reference_grcs.py`.

**Follow-up.** No additional import validation required unless source files or mappings change.

## 9. Experiment E07 — Frozen 250-circuit dataset audit

**Objective and hypothesis.** Determine the number and diversity of circuits that satisfy a fixed ingestion, representation, semantic and provenance policy. Hypothesis: the collected dataset contains enough qualified candidates to justify downstream reuse screening, without relaxing criteria for individual circuits.

**Execution date and code.** Final audit completed by 28 December 2026; exact receipt timestamps unavailable in supplied report. Final T-03B working tree, `scripts/run_t03b_dataset.py` and `scripts/audit_t03b_qasm.py`. Python 3.12.10, Qiskit 2.5.2, importer 0.6.0.

**Benchmarks and seeds.** All 250 T-03 v2 rows, including all 148 predefined primary candidates. Source identities and generation seeds are recorded per row in `docs/t03/v2/benchmark_manifest.csv`. Semantic seed 3703, three random probes plus zero state. No ASTER search or routing seed used in the dataset qualification itself.

**Frozen method.** Verify raw SHA-256, parse using pinned include policy, check declared width, normalize, serialize canonical artifact and verify round trip, assess semantic evidence, attach provenance and identify structural duplicates. Limits: 50,000 output instructions; 200,000 expansion steps; expansion depth 32; cooperative normalization timeout 15 s; subprocess timeout 120 s; 512 local checks at width ≤4; 50,000 semantic work units; full operator width ≤6; probe width ≤10; absolute and relative tolerances 1e-9. Six compatible checkpoint receipts reused after verifying policy, environment, manifest, input/include and artifact hashes. Remaining 244 processed in batches of 24 with three workers; reported receipt window approximately eight minutes, concurrent historical audit.

Eligibility requires accepted identity, representation, semantic and provenance evidence. Semantic statuses passed_exact, passed_operator and passed_compositional meet the threshold; passed_probes and unverified do not. Failed or ambiguous provenance is held independently. No raw row is deleted.

| Source | Raw | Parsed | Round-tripped | Exact | Operator | Compositional | Probes | Unverified | Eligible |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| MQT Bench | 64 | 64 | 62 | 25 | 2 | 24 | 4 | 7 | 51 |
| QASMBench | 132 | 117 | 93 | 0 | 25 | 50 | 2 | 16 | 75 |
| SupermarQ | 30 | 30 | 30 | 30 | 0 | 0 | 0 | 0 | 30 |
| Reference QAOA | 12 | 12 | 12 | 0 | 0 | 12 | 0 | 0 | 12 |
| Reference GRCS | 12 | 12 | 12 | 12 | 0 | 0 | 0 | 0 | 12 |
| Total | 250 | 235 | 209 | 67 | 27 | 86 | 6 | 23 | 180 |

| Declared width | Raw | Parsed | Round-tripped | Eligible |
|---|---:|---:|---:|---:|
| 2–5 | 31 | 26 | 23 | 23 |
| 6–9 | 21 | 19 | 18 | 13 |
| 10–20 | 76 | 72 | 67 | 60 |
| 21–30 | 46 | 45 | 43 | 40 |
| 31–40 | 26 | 26 | 24 | 21 |
| 41+ | 50 | 47 | 34 | 23 |

**Results and failure accounting.** 235/250 parsed (94.0%); 209/250 round-tripped (83.6%); 180/250 eligible (72.0%); 121/148 primary candidates eligible (81.8%). Of 70 held rows, 41 lack a canonical artifact and 29 have insufficient semantic evidence (6 probes, 23 unverified). Six failed AE provenance rows are already within the held population; do not add them again. The 41 missing artifacts comprise 12 parser errors, 3 ambiguous includes, 7 unsupported classical conditions, 3 mid-circuit measurement failures, 3 unsupported nonunitary instructions, 7 expansion-work failures and 6 instruction-limit failures. No worker timeout, pending row or width mismatch was reported. All 250 raw identities verified.

**Primary-cohort composition.** 20 eligible families: QAOA 22, GHZ 22, random circuits 18, Ising 9, adder 8, VQE 8, QFT 6, phase estimation 6, QNN 6, BV 3, KNN 2, multiplier 2, W-state 2, and one each of quantum error correction, factorization, QRAM, SAT, swap test, DNN and QuGAN. The three largest families account for 62/121 (51.2%). These counts were recomputed from the supplied CSV.

**Limitations.** Eligibility is conditional on the static contract, representation policy, numerical tolerances and resource limits. A structural exact pass is not a general formal equivalence proof. Collection-recorded provenance is not equivalent to independent source verification. Resource limits may disproportionately exclude composite-heavy or larger circuits. Family imbalance persists. The eight-minute window is descriptive, not a controlled runtime benchmark. The modern reproduction path currently includes legacy site-packages for dependencies; this is a reproducibility risk, not proof of an observed version conflict. A clean modern environment should be established before main experiments.

**Conclusion.** The 121 qualified primary candidates provide a credible starting pool for downstream screening. No claim is made that any specific number is repairable, that ASTER improves routing, or that the final evaluation cohort is representative of all quantum workloads.

**Raw evidence.** `docs/t03b/final/audit_manifest.csv`, `docs/t03b/final/audit_summary.json`, `docs/t03b/final/provenance.json`, `results/t03b-final-v1/` (receipts, artifacts and logs), `docs/t03/v2/benchmark_manifest.csv`, `results/t03_dataset_v2/`.

**Follow-up.** Screen eligible candidates for valid reuse and repair opportunities under controlled reference algorithms. Freeze family-aware cohort selection and splits before observing ASTER gains. Record all exclusions and retain held rows.

## 10. Experiment E08 — Structural duplicates and historical overlap

**Objective and hypothesis.** Identify exact raw and normalized structural duplicates within T-03 v2 and overlap with the historical CaQR_162 campaign, to reduce accidental duplication and leakage.

**Execution date and code.** Final audit phase, reported by 28 December 2026; exact timestamp unavailable. Final dataset runner; modern Qiskit 2.5.2 for T-03, legacy 0.45.3 for historical parsing.

**Benchmarks and seeds.** All 250 T-03 rows and 162 historical campaign reservations/inputs. Deterministic hashes; no random seed required for identity comparison. Frozen normalization limits as in E07.

**Method.** Compare verified raw SHA-256 values and published canonical hashes. Require historical campaign source hashes; do not infer missing identity from filenames. Preserve failed normalization outcomes.

**Results.** All 250 T-03 raw hashes and all 209 published canonical hashes were distinct. Historical campaign: 160 verified source hashes, 146 published canonical artifacts, 14 resource failures, two reserved rows without screening source hashes (`squar5_261.qasm`, `wim_266.qasm`). Zero raw-byte matches across identity-verified sets; zero normalized matches across published sets.

**Limitations.** Historical canonical coverage is 146/162, not complete. Different representations can describe equivalent circuits; structural hashing does not detect all semantic or family-level overlap. Parser versions differ, although the canonical policy is shared. No claim of complete leakage prevention follows.

**Conclusion.** No observed structural duplication in the comparable artifacts. Preserve historical exclusions and use family/source-aware splitting in downstream experiments.

**Raw evidence.** `docs/t03b/final/caqr162_audit.csv`, `docs/t03b/final/audit_summary.json`, `results/t03b-caqr162-v1/audit.json`, `results/caqr_162_results_materializer_ridge_v2/`.

**Follow-up.** Revisit missing historical inputs only if required for a specific comparison. Audit family-level and generator-level leakage when freezing evaluation splits.

## 11. Experiment E09 — Software regression and interoperability validation

**Objective and hypothesis.** Check that T-03B preserves T-02 materialization behavior, supports the canonical registry across environments, and reports failures without publishing invalid artifacts or incomplete reports.

**Execution date and code.** Final working tree before archival commit, reported by 28 December 2026. Legacy Qiskit 0.45.3 and modern Qiskit 2.5.2; exact test timestamps unavailable.

**Benchmarks and seeds.** Existing regression fixtures and focused T-03B tests, including the 42-gate registry, cross-version reconstruction and artifact-round-trip failure fixture. Test-specific parameters and seeds reside in the test source; no universal seed is asserted.

**Method.** Run legacy regression suite, modern focused suite with legacy peer interpreter, separately run newly added round-trip failure regression in both environments, simulate pilot timeout and run git diff --check.

**Results.** Legacy: 176 passed, 5 skipped, 65 existing deprecation warnings. Modern focused: 46 passed. The subsequently added regression passed separately in both environments. T-02 regression tests passed within legacy suite. Simulated timeout did not publish a partial pilot report. Git diff --check produced no errors. These counts are separate runs and should not be combined into an invented full-suite total.

**Limitations.** Skipped tests are not passes. Final full suites were not reported as rerun after the additional regression. External DQCC/GidNET implementations were unavailable. Test results are reported from execution evidence, not independently rerun during preparation of this document.

**Conclusion.** The tested infrastructure meets bounded regression and interoperability requirements. No universal cross-version compatibility or complete external algorithm integration is claimed.

**Raw evidence.** `tests/test_t03b_qasm.py`, `docs/t03b/implementation.md`, `docs/t03b/completion.md`, original terminal/pytest logs (archive exact log paths if not already retained).

**Follow-up.** Record skip reasons and clean environment dependency locks; rerun regression suites after substantive changes and before final paper campaigns.

## 12. Reproduction commands

Run from the ASTER root with the original local datasets and environments. These are the recorded completion-report commands, not independently executed commands in this report. Use one writer per output directory; preserve previous receipts. Budget zero refreshes summaries. The mixed modern dependency path is retained here for faithful reproduction, not recommended as the final research environment.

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
& $mqt -B scripts/check_t03b_provenance.py --out "$reports/provenance.json" --grcs "$env:USERPROFILE\Downloads\GRCS" --qasmbench-archive "$env:USERPROFILE\Downloads\QASMBench-master.zip" --importer-site $importerSite
$env:PYTHONPATH = $modernPath
& $modern -B scripts/run_t03b_dataset.py --out $datasetAudit --budget-seconds 0 --provenance "$reports/provenance.json" --history "$history/audit.json" --reports $reports
& $modern -B scripts/run_t03b_representation_pilot.py --out $representation --summary "$reports/representation_pilot.json"
$env:ASTER_T03B_PEER_PYTHON = $legacy
& $modern -B -m pytest -q --tb=short tests/test_t03b_qasm.py
Remove-Item Env:ASTER_T03B_PEER_PYTHON
git diff --check
```

Omit --prior if checkpoint artifacts are unavailable. Use a new output directory after changing inputs or protocol. Record final archive identity using `git rev-parse HEAD`, `git log -1 --format=fuller`, and `git status --short`. Recover execution timestamps and experiment-time source hashes from receipts or logs rather than assigning the final commit date to earlier runs. Archive ignored results directories separately from Git; tracked summaries alone are not all raw evidence.

## 13. Final conclusions and remaining work

T-03B satisfies its bounded infrastructure and audit criteria: unified static ingestion, fixed normalization, canonical interchange, semantic evidence, provenance checks, a controlled representation pilot and complete outcomes for all 250 raw rows. The raw dataset and T-02 materializer fixes were preserved according to the completion report. The resulting 180 qualified circuits include 121 primary candidates.

The defensible contribution is methodological and engineering support for reproducible ASTER experiments. The 42-gate registry is not a novel gate set. Direct QASM3 ingestion is not a demonstrated gate-count optimization. The representation pilot supports consistency, not superiority or universal invariance. No repair-quality, routing improvement, optimality or publication-readiness claim follows from this task alone.

Required downstream work: establish clean pinned environments and reference source versions; verify DQCC/GidNET where available; evaluate modern routing under controlled conditions; screen for valid fixed-width reuse and repair opportunities; freeze family-aware cohort selection and splits before performance evaluation. Conditional follow-up only: resolve AE phase-preserving export, ambiguous QASMBench includes, wide composite validation and historical missing artifacts if required by the study. General dynamic input support and adaptive gate synthesis remain outside scope.

Outstanding archival metadata: exact per-experiment execution timestamps, final checkpoint and archival commit hashes, experiment-time patch identity, dependency locks and raw log locations where not already captured. These are documentation gaps, not evidence that the reported experiments failed. The report should be updated with verified values rather than fabricated placeholders before formal publication.
