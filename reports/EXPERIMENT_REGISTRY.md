# ASTER Experiment Registry

**Task:** T-00A · **Registry initialized:** 2026-12-28 · **Maintainers:** Atena Raeisi and Mohammad BaniAhmadi · **Review:** pending both maintainers.

This is an evidence ledger, not the paper's results section. It preserves successful, negative, incomplete, conflicting and planned studies. Historical numbering (Experiment 1, 4A, 7B, 8, etc.) is kept in titles; EXP IDs are durable registry IDs, not historical run identifiers. Multiple related runs may be grouped as a campaign and should be split when run-specific receipts are recovered. See [Research Decisions](../docs/RESEARCH_DECISIONS.md).

## Evidence and update policy

- **Artifact-backed**: a saved summary/manifest or report was inspected and supports the stated limited finding. It does NOT mean the raw job population was independently reproduced or the experiment is publishable. **Report-backed/reported**: secondary narrative, with missing primary evidence. **Conflicting evidence**: disagreement retained until reconciled. **Planned**: no execution/results. A verified execution requires run SHA, dependency lock, data identity, protocol, raw rows/failure accounting and independent reproduction or audit. No historical run is labeled fully verified merely because its summary exists.
- Unknown fields remain explicit. Dates of commits/reports are not execution dates; artifact snapshot is not the run commit. Never infer missing seed IDs, checkpoint versions, or gain. Preserve original record, add dated corrections, link superseded runs rather than overwrite negative findings. New runs must use an ID and complete all 11 fields; record the exact command, dirty-tree diff if any, host/hardware, dependency lock, deterministic seed streams, protocol hashes and elapsed time under fields 3–6. Register before running; fill results/failures after.
- Report all attempted case denominators (including no reuse, width=1, no neighbor found, invalid plan, timeout, failure, baseline-zero) and percentage-defined denominators separately. Do not equate missing/no-run with zero gain. Report both absolute costs and relative gains, separate objective winners, baseline and candidate policy, pre/post-guard and equal wall-clock. Do not treat cached labels or selected-seed guard as unbiased held-out performance.
- **Sources inspected:** ASTER main snapshot `2ba14c6318f1a10a7e4985774556a5129577fc76` (T-01/T-02/T-03/T-03B merged); archived GidNET experiments snapshot `051874e14357df396eee04cf04cc93aeedfefe97`; ASTER history before raw output deletion `b3de59852e2795bf98b30940a362f7b8f38b0eca`. Pinned links are evidence locations. Legacy source files include `research report.md` (Nov 7 historical narrative, §§2.1–2.28), `Qubit_Reuse_Repair_Complete_Experiments_FA.pdf` (Dec historical synthesis), T-01 and T-02 task reports, Dec 25/27 roadmap and research-direction discussions; these team-provided documents are not assumed to be tracked in Git. No private file links embedded. Where a raw file is listed as local/unrecovered, its presence has not been verified. Git raw paths listed below were located in tree inventories; summary/manifest values inspected, large raw files not independently row-audited.
- Historical Qiskit 0.45.3 / SABRE opt=1 is not interchangeable with modern Qiskit opt=2/3. In particular EXP-007 manifest reports 0.46.0. Keep distinct epochs, versions and datasets.

## Index

| Registry ID | Experiment / campaign | Evidence status |
|---|---|---|
| [EXP-001](#exp-001) | Experiment 1 — fixed-width physical variation | Artifact-backed / exploratory |
| [EXP-002](#exp-002) | Experiment 2 — interaction hotspot / structural association | Artifact-backed / exploratory |
| [EXP-003](#exp-003) | Experiment 3 — two-chain suffix swap and fresh-30 restart control | Artifact-backed / mixed |
| [EXP-004](#exp-004) | Experiment 4 — logical depth proxy | Artifact-backed / negative |
| [EXP-005](#exp-005) | Independent validity checker and exhaustive neighborhood audit | Artifact-backed / bounded |
| [EXP-006](#exp-006) | Fixed-plan compilation and real-plan semantic audit | Conflicting evidence / unresolved |
| [EXP-007](#exp-007) | Experiment 4A — reachable one-step improvement / Best-of-k | Artifact-backed / exploratory |
| [EXP-008](#exp-008) | Experiment 5 — multistep operator reachability | Artifact-backed / negative gate |
| [EXP-009](#exp-009) | Experiment 4C-1 / 4D — topology-blind scoring | Artifact-backed / limited |
| [EXP-010](#exp-010) | Experiment 7B — exact fixed-width plan enumeration | Artifact-backed counts / routing summary historically reported |
| [EXP-011](#exp-011) | Experiment 7B follow-up — full-space headroom | Artifact-backed D≤3 / full-space numbers reported |
| [EXP-012](#exp-012) | Experiment 8 — topology sensitivity | Artifact-backed / exploratory |
| [EXP-013](#exp-013) | Adaptive versus random beam and selection gap | Artifact-backed / negative |
| [EXP-014](#exp-014) | Feature audit, family split and training preparation | Artifact-backed / development |
| [EXP-015](#exp-015) | Validity-aware two-operator pilot and depth 3 vs 5 | Reported / partial evidence |
| [EXP-016](#exp-016) | Ridge/HGB, pairwise and nested ranking/gating | Artifact-backed / negative |
| [EXP-017](#exp-017) | Structural beam vs random (without ML) | Artifact-backed / negative |
| [EXP-018](#exp-018) | Historical limited routing and multistep Ridge variants | Artifact-backed / negative |
| [EXP-019](#exp-019) | CaQR/DQCC baseline adapters and semantic smoke | Reported / not independently verified |
| [EXP-020](#exp-020) | Phase 3–6 refactor and Ridge compatibility audit | Artifact-backed / compatibility warning |
| [EXP-021](#exp-021) | CaQR_162 materializer-Ridge v2 campaign | Artifact-backed / exploratory |
| [EXP-022](#exp-022) | External QASMBench initial campaign | Artifact-backed / exploratory |
| [EXP-023](#exp-023) | External QASMBench wide campaign | Artifact-backed / exploratory |
| [EXP-024](#exp-024) | DQCC_162 and historical V1 benchmark comparison | Reported / negative |
| [EXP-025](#exp-025) | External5 positive-SWAP selection and DQCC Hybrid preflight | Reported / failed preflight |
| [EXP-026](#exp-026) | T-01 — speed and reachability audit | Artifact-backed / bounded |
| [EXP-027](#exp-027) | T-02 — materializer, reset and terminal measurement policy | Report-backed / bounded |
| [EXP-028](#exp-028) | T-03 — QASM3 conversion pilot | Reported / superseded by direct ingestion |
| [EXP-029](#exp-029) | T-03 — benchmark collection v1/v2 | Artifact-backed / dataset audit |
| [EXP-030](#exp-030) | T-03B — ten-circuit representation pilot | Artifact-backed / exploratory |
| [EXP-031](#exp-031) | T-03B — provenance and full 250-input audit | Artifact-backed / bounded |
| [EXP-032](#exp-032) | T-03B — historical CaQR_162 overlap audit | Artifact-backed / held |
| [EXP-033](#exp-033) | Modern foundational validation (T-04/T-05/T-06 + G_w) | Planned |
| [EXP-034](#exp-034) | Core and final evaluation (T-07–T-22) | Planned |
| [EXP-035](#exp-035) | QR-Map integration and matched fixed-width pilot | Artifact-backed / exploratory |
| [EXP-036](#exp-036) | QR-Map final audit at optimization levels 2 and 3 | Artifact-backed / verified integration |
| [EXP-037](#exp-037) | Modern QS-CaQR integration and native SR pilot | Artifact-backed / local evaluation |
| [EXP-038](#exp-038) | Modern DQCC MRV fixed-width integration | Artifact-backed / pilot |
| [EXP-039](#exp-039) | Consolidated modern generator verification | Artifact-backed / integration replay |
| [EXP-040](#exp-040) | Adapted DeCross common registry admission | Artifact-backed / matched pilot |
| [EXP-041](#exp-041) | Final modern reuse-generator readiness audit | Artifact verification / live coexistence |

## Historical, infrastructure and planned records
<a id="exp-001"></a>

### EXP-001 — Experiment 1 — fixed-width physical variation

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Test whether equal-width GidNET plans differ beyond routing noise.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. 50 unique plans; initial five routing seeds (IDs unknown here), fresh-30 follow-up.
6. **Methodology:** Route fixed plans; compare within-circuit plan spreads with seed variability.
7. **Numerical results:** Initial 250 routings; mean relative spread SWAP 15.274%, depth 6.912%; 5/5 circuits exceeded routing-noise measure for each.
8. **Validity limitations:** Small development cohort; relative spread is not attainable repair gain; original run environment and seeds need receipts.
9. **Defensible conclusion:** Same-width cost variation existed on the legacy setup, not proof on modern Qiskit.
10. **Raw data and evidence:** [experiment1_results/experiment1_aggregate_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment1_results/experiment1_aggregate_summary.csv); [experiment1_results/experiment1_plan_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment1_results/experiment1_plan_summary.csv); [experiment1_fresh30_validation/experiment1_fresh30_circuit_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment1_fresh30_validation/experiment1_fresh30_circuit_summary.csv).
11. **Follow-up experiments:** Reproduce with locked modern router, paired plan/seed design and wider families.

---

<a id="exp-002"></a>

### EXP-002 — Experiment 2 — interaction hotspot / structural association

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Test associations of interaction concentration with physical cost.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. Saved plans from EXP-001; seed protocol not independently recovered.
6. **Methodology:** Partial correlation analysis, multiple-comparison-adjusted p-values.
7. **Numerical results:** weighted_degree_cv partial r SWAP 0.4752 (adjusted p=.0103), depth 0.4872 (.0074); max_weighted_degree r 0.4715 / 0.5139.
8. **Validity limitations:** Correlated plans within circuits; association is not a causal or generalizable predictor.
9. **Defensible conclusion:** Structural signal was detectable in selected data; not sufficient for a repair scorer.
10. **Raw data and evidence:** [experiment2_results/experiment2_statistical_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment2_results/experiment2_statistical_summary.csv); [experiment2_results/experiment2_mechanism_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment2_results/experiment2_mechanism_summary.csv)
11. **Follow-up experiments:** Evaluate topology-dependent features on family-disjoint data.

---

<a id="exp-003"></a>

### EXP-003 — Experiment 3 — two-chain suffix swap and fresh-30 restart control

**Status:** Artifact-backed / mixed

1. **Objective / hypothesis:** Compare one-step repair to original and restart.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. Fresh-30 B1 subset 24 comparisons; exact seed IDs pending.
6. **Methodology:** Select suffix-swap alternative and independently evaluate repair vs original vs restart-1.
7. **Numerical results:** Mean improvement against original: SWAP 0.6694, depth 2.5903. Against restart-1: SWAP −0.8153 (11 wins, 13 losses), depth +1.8264 (15/9).
8. **Validity limitations:** Subset; baseline generation/runtime parity not established; separate objectives/selection.
9. **Defensible conclusion:** Repair did not dominate restart on SWAP.
10. **Raw data and evidence:** [experiment3_results/experiment3_budget_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment3_results/experiment3_budget_summary.csv); [experiment3_b1_fresh30_validation/experiment3_b1_fresh30_final_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment3_b1_fresh30_validation/experiment3_b1_fresh30_final_summary.csv)
11. **Follow-up experiments:** Modern equal-wall-clock regeneration and routing baselines.

---

<a id="exp-004"></a>

### EXP-004 — Experiment 4 — logical depth proxy

**Status:** Artifact-backed / negative

1. **Objective / hypothesis:** Test whether lower logical depth reliably predicts routed cost.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. Pairwise comparisons; seeds pending.
6. **Methodology:** Count inversions among pairs with differing logical depth.
7. **Numerical results:** Routed-depth inversion rates 41.67–50%; SWAP inversion rates 38.03–83.33%.
8. **Validity limitations:** Pairwise dependence; not all candidate spaces, no modern routing.
9. **Defensible conclusion:** Logical depth alone unreliable; retain as baseline rather than truth.
10. **Raw data and evidence:** [experiment4_results/experiment4_pairwise_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment4_results/experiment4_pairwise_summary.csv)
11. **Follow-up experiments:** Compare against topology scoring on a locked pool.

---

<a id="exp-005"></a>

### EXP-005 — Independent validity checker and exhaustive neighborhood audit

**Status:** Artifact-backed / bounded

1. **Objective / hypothesis:** Check width, chain and dependency validity, malformed inputs and mutations.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Static checker; Qiskit run version not relevant to graph-only checks.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. 50 source plans; RNG 20261011.
6. **Methodology:** Compare independent validity methods under per-operator cap 100000; enumerate operators and malformed inputs.
7. **Numerical results:** 50/50 originals valid; 8,642 mutations, 300 malformed tests; zero disagreements or malformed-input failures.
8. **Validity limitations:** Static feasibility only; cap, operator/domain scope; does not establish semantic or physical validity.
9. **Defensible conclusion:** Agreement within tested domain; exhaustive label not global proof.
10. **Raw data and evidence:** [validity_exhaustive_results/audit_report.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/validity_exhaustive_results/audit_report.json); [validity_exhaustive_results/neighborhood_diagnostic_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/validity_exhaustive_results/neighborhood_diagnostic_summary.csv); [validity_exhaustive_results/oracle_disagreements.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/validity_exhaustive_results/oracle_disagreements.csv)
11. **Follow-up experiments:** Check full neighbor equality on enumerated tiny spaces; retain failures.

---

<a id="exp-006"></a>

### EXP-006 — Fixed-plan compilation and real-plan semantic audit

**Status:** Conflicting evidence / unresolved

1. **Objective / hypothesis:** Test correctness of fixed-plan compiler and reset/classical mapping.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. 25 cases: 10 original, 15 mutated; exact seeds not applicable for deterministic simulations.
6. **Methodology:** Regression tests, wire/reset mapping and bounded ideal classical-output comparison; terminal measurement probes.
7. **Numerical results:** Historical report describes 22/22 then 32/32 regression passes, 25 STRUCTURE_ONLY then reduced-exact 25 PASS (max TVD ~1.5e−15). BOTH recovered semantic_audit_report.json variants instead record 25/25 COMPILE_OR_STRUCTURE_ERROR, zero semantics compared.
8. **Validity limitations:** Successful reduced-exact artifacts not recovered; do not conflate structure-only, failed and semantic comparisons. Ideal zero-input readout is not general channel equivalence.
9. **Defensible conclusion:** Regression progress reported, but independent semantic verification of historical 25 cases remains unresolved; preserve failures.
10. **Raw data and evidence:** [semantic_realplan_results/semantic_audit_report.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/semantic_realplan_results/semantic_audit_report.json); [semantic_realplan_results_v2/semantic_audit_report.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/semantic_realplan_results_v2/semantic_audit_report.json); [semantic_realplan_results/semantic_audit_cases.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/semantic_realplan_results/semantic_audit_cases.csv); historical research report §2.8–2.9.
11. **Follow-up experiments:** Recover patched sandbox logs and rerun on modern compiler with explicit output contract.

---

<a id="exp-007"></a>

### EXP-007 — Experiment 4A — reachable one-step improvement / Best-of-k

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Quantify attainable improvement from expanding neighbor operators and compare rerouting.
2. **Date:** Historical run date unknown.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Manifest explicitly Qiskit 0.46.0 (contradicts narrative 0.45.3); use manifest for this run, confirm exact compiler patch.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. 50 originals; Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** A suffix only, B suffix+transfer, C all four operators; discover winner on five seeds, held-out independent; SABRE heavy_hex(7), opt=1; logical depth cap 5%; separate offline Best-of-k.
7. **Numerical results:** Reported 130/289/291 unique source-neighbors A/B/C. Held-out B vs original +2.1293 SWAP, +5.538 depth; B vs A +0.276 SWAP, +0.8307 depth; C same as B. Reported Original best-of-5 expected reduction 2.512 SWAP / 4.455 depth (without replacement), 2.449 / 4.319 with replacement.
8. **Validity limitations:** Cost of discovering winner not charged; version discrepancy; 5 circuits; no semantic proof. Best-of-k statistics must specify sampling policy.
9. **Defensible conclusion:** Expanded neighborhood adds opportunity but does not prove practical advantage over equal-time rerouting.
10. **Raw data and evidence:** [experiment4a_results/run_manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment4a_results/run_manifest.json); [experiment4a_results/heldout_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment4a_results/heldout_summary.csv); [experiment4a_results_exp3parity/exact_best_of_k_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/experiment4a_results_exp3parity/exact_best_of_k_summary.csv)
11. **Follow-up experiments:** Confirm parity and separate baseline selection protocol, charge total cost.

---

<a id="exp-008"></a>

### EXP-008 — Experiment 5 — multistep operator reachability

**Status:** Artifact-backed / negative gate

1. **Objective / hypothesis:** Does a deeper local search rescue effect size?
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for 4C-1 underlying table; new-run version pending.
5. **Benchmarks and seeds:** alu-bdd_288, mini_alu_305, rd73_140, sym9_146, system9. Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** Enumerate up to 3 operator moves; reuse prior labels; evaluate discovery winner on held-out.
7. **Numerical results:** 192 distinct plans (137 old, 55 new), reported 1,925 new routings. Gains at depth 1: depth 2.40%, SWAP 3.31%; depth 3: 3.69%, 4.10%; equal-K depth 3 3.01%, SWAP 3.60%. Saved verdict: ceiling below 5% target.
8. **Validity limitations:** Operator depth differs from exchange distance. Historical 5% target not modern gate; selection cost omitted.
9. **Defensible conclusion:** Multi-step local expansion did not rescue effect size under historical gate.
10. **Raw data and evidence:** [exp5_out/decision.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp5_out/decision.json); [exp5_out/ceiling_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp5_out/ceiling_summary.csv); [exp5_out/cost_table.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp5_out/cost_table.csv)
11. **Follow-up experiments:** Determine operator graph components and compare cost-aware search.

---

<a id="exp-009"></a>

### EXP-009 — Experiment 4C-1 / 4D — topology-blind scoring

**Status:** Artifact-backed / limited

1. **Objective / hypothesis:** Build common catalog and test pre-routing selection.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** 4C-1 manifest Qiskit 0.45.3.
5. **Benchmarks and seeds:** 15 circuits listed explicitly in EXP-010 (7B). Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** Route 1,267 unique plans, train leave-one-circuit-out Ridge (25 features incl. compiled depth), hotspot and random controls; 5/15-circuit stages.
7. **Numerical results:** 44,345 routing rows, zero failed (manifest). Five-circuit report: Ridge NB+accept 0.81% SWAP, 1.86% depth; discovery oracle 3.25%, 2.12%. Fifteen-circuit HH results in EXP-012: 1.86% SWAP, 1.06% depth.
8. **Validity limitations:** Development data, no family-level holdout; topology omitted; model accepts on training-protocol features; no end-to-end time.
9. **Defensible conclusion:** Weak selection motivates different signal; does not establish universal failure.
10. **Raw data and evidence:** [exp4c1_all/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp4c1_all/manifest.json); [exp4d_results/policy_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp4d_results/policy_summary.csv); [exp4d_results_all/policy_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp4d_results_all/policy_summary.csv)
11. **Follow-up experiments:** Keep as historical baseline, disable weights in modern evaluation.

---

<a id="exp-010"></a>

### EXP-010 — Experiment 7B — exact fixed-width plan enumeration

**Status:** Artifact-backed counts / routing summary historically reported

1. **Objective / hypothesis:** Estimate all-valid fixed-width solution space independently of local operators; distinguish existence of better plans from their accessibility.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** 4C-1 manifest Qiskit 0.45.3; same legacy router/seeds reported for 7B; exact run environment/patch still to recover.
5. **Benchmarks and seeds:** Discovery 42–46; held-out 100–129 (35 routing seeds per plan). 179 original sources, 15 circuits; widths and counts below.
6. **Methodology:** Model plans as K=n_active−w directed reuse edges, one predecessor/successor per vertex, individual allowed matrix and global acyclicity with circuit dependencies. DP count of size-K matchings is only an upper bound; DFS filters cycles via bitset reachability. All 15 rows mode exact; validate known-catalog inclusion and independent oracle samples.
7. **Numerical results:** 6,255 valid plans = 1,267 known + 4,988 new (20.26% catalog coverage); 0 checker rejects, 0 known missing, 1,731 independent checks, 0 disagreements. Reported 174,580 new successful routings (4,988×35), 218,925 total observations incl. cached 44,345. Max exchange distance 12. See per-circuit table below.
8. **Validity limitations:** Exact relative to stated representation, allowed matrix, width, supported static dependency model and checker; not full quantum channel equivalence. Strong imbalance: sym6_316 alone 3,456/6,255 (55.25%). No independent re-run/raw-cost row-by-row validation in T-00A. Old compiler and router; not a modern result.
9. **Defensible conclusion:** The saved enumeration supports finite model-specific same-width spaces and large variability; it does not certify optimum routing or practical repair.
10. **Raw data and evidence:** [space_out/space_report.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/space_report.csv); [plan_space.py](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/plan_space.py); [space_out/catalog5.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/catalog5.csv); [space_out/reach.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/reach.csv); [space_out/cost_table.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/cost_table.csv); [exp4c1_all/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/exp4c1_all/manifest.json); historical research report §2.15.
11. **Follow-up experiments:** Recover exact run commit and hashes; audit 218,925 rows, validate widths/semantics and enumerate a modern tiny cohort independently; then build G_w (DEC-010).

#### 7B audited enumeration counts

Recomputed totals from the pinned 15 rows of space_report.csv (not from the narrative). All rows report exact mode, with no known missing, checker rejects or oracle disagreements. Active logical qubits are not declared/physical width.

| Circuit | Active n | Target w | Sources | Valid plans | Previous catalog |
|---|---:|---:|---:|---:|---:|
| alu-bdd_288.qasm | 7 | 5 | 6 | 6 | 6 |
| cm42a_207.qasm | 14 | 10 | 2 | 2 | 2 |
| cnt3-5_179.qasm | 16 | 4 | 20 | 1296 | 260 |
| cnt3-5_180.qasm | 16 | 5 | 19 | 432 | 173 |
| ising_model_13.qasm | 13 | 11 | 6 | 6 | 6 |
| ising_model_16.qasm | 16 | 11 | 11 | 16 | 16 |
| mini_alu_305.qasm | 10 | 6 | 16 | 48 | 38 |
| radd_250.qasm | 13 | 12 | 7 | 7 | 7 |
| rd53_311.qasm | 13 | 7 | 18 | 360 | 146 |
| rd73_140.qasm | 10 | 5 | 6 | 6 | 6 |
| rd84_142.qasm | 15 | 7 | 19 | 480 | 187 |
| squar5_261.qasm | 13 | 11 | 7 | 8 | 8 |
| sym6_316.qasm | 14 | 6 | 20 | 3456 | 325 |
| sym9_146.qasm | 12 | 5 | 9 | 12 | 12 |
| system9.qasm | 12 | 7 | 13 | 120 | 75 |
| **Total** | — | — | **179** | **6,255** | **1,267** |

Do not sum routing observations across Exp 8 and 7B as independent experiments: they share the earlier 4C-1 catalog/table. The 1,731 independent checks were summed from the CSV; they are not 6,255 semantic tests.

---

<a id="exp-011"></a>

### EXP-011 — Experiment 7B follow-up — full-space headroom

**Status:** Artifact-backed D≤3 / full-space numbers reported

1. **Objective / hypothesis:** Separate local candidate coverage from global fixed-width headroom and ranker ability.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Same legacy protocol as EXP-010.
5. **Benchmarks and seeds:** 15 circuits listed explicitly in EXP-010 (7B). 179 sources; Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** Exchange distance d(R,S)=|R\S|, not operator path length. Choose best plan using mean discovery cost and retain original if not better; test its held-out mean. Optimistic held-out oracle selects and evaluates on same held-out seeds. Equal circuit macro average; reported all-source recomputation preserves no-neighbor originals.
7. **Numerical results:** Saved D≤3: discovery→held-out depth 4.0746%, SWAP 6.1949%; held-out oracle 4.6857%, 7.5612%. Reported full space: depth 4.34%, SWAP 8.18% discovery→held-out; optimistic oracle depth 5.24%, SWAP 9.39%. D=1 saved 136 sources/12 circuits; all-179 recomputation 1.38% depth and 1.73% SWAP (report). D=2 3.85% depth/5.51% SWAP. Report says best held-out plan already in prior catalog for 11/15 circuits per objective.
8. **Validity limitations:** Full-space recomputation not independently reproduced from raw table; held-out-selected oracle optimistic; percentage denominator/zero cases and CI audit required. Separate objective winners; no simultaneous gain claim. Count coverage ≠ cost coverage. Saved decision D≤3: ceiling below historical 5% threshold.
9. **Defensible conclusion:** 8.18% is a discovery-selected held-out estimate, 9.39% is an optimistic SWAP oracle, neither is an ASTER algorithm gain or gap against best-of-k. Headroom hypothesis remains open for modern routing.
10. **Raw data and evidence:** [space_out/ceiling_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/ceiling_summary.csv); [space_out/ceiling_per_circuit.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/ceiling_per_circuit.csv); [space_out/decision.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/decision.json); [space_out/cost_table.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/space_out/cost_table.csv); historical research report §2.16.
11. **Follow-up experiments:** Recompute all-source metrics and bootstrap by family, report absolute/relative and zero denominator; compare same-width candidate pool to equal-time baselines; fresh seeds for selected plan.

---

<a id="exp-012"></a>

### EXP-012 — Experiment 8 — topology sensitivity

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Do physical costs/rankings depend on target topology?
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit 0.45.3 per 4C-1; topology manifests.
5. **Benchmarks and seeds:** 15 circuits listed explicitly in EXP-010 (7B). 1,267 plans × 35 seeds × 3 topologies; Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** SABRE layout/routing opt=1; heavy_hex(7) 115 vertices, grid 10×12 120, line 115; same seeds. Compare per-circuit rank Spearman, separately refit 4D per topology.
7. **Numerical results:** 133,035 successful routings reported, 44,345 per topology; summary zero failures. Discovery oracle SWAP HH/Grid/Line 2.09/1.51/3.08%; depth 1.64/1.61/2.31%. Reported median Spearman SWAP HH/Grid .31, HH/Line .62, Grid/Line .30 (14 circuits); depth .47/.70/.47. Ridge NB+accept SWAP 1.86/−0.25/0.16%, depth 1.06/1.29/1.54%; historical GO not met.
8. **Validity limitations:** No hardware-aware repair evaluated, models retrained independently per topology, not transfer test; topology width capacities differ; old router and limited sample; raw count and parity logs require audit.
9. **Defensible conclusion:** Hardware target matters in this legacy cohort; does not prove hardware-aware policy wins.
10. **Raw data and evidence:** [topo_out/topology_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/topo_out/topology_summary.csv); [topo_out/topology_cross.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/topo_out/topology_cross.csv); [topo_out/hh7/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/topo_out/hh7/manifest.json); [topo_out/grid/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/topo_out/grid/manifest.json); [topo_out/line/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/topo_out/line/manifest.json)
11. **Follow-up experiments:** Reroute with modern controlled physical width; HH/Grid training, Line holdout; compare retargeting vs regeneration.

---

<a id="exp-013"></a>

### EXP-013 — Adaptive versus random beam and selection gap

**Status:** Artifact-backed / negative

1. **Objective / hypothesis:** Test multi-step topology-blind Ridge versus random beam; distinguish search and ranking errors.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Offline legacy routing table.
5. **Benchmarks and seeds:** 15 circuits listed explicitly in EXP-010 (7B). 179 originals, search seed 7; Discovery 42–46; held-out 100–129 (35 routing seeds per plan).
6. **Methodology:** 25 features, 30 LOCO 1-step models, beam width 5 / depth 5 / candidate 120, suffix+transfer; random expansion still uses Ridge final scoring. Lookup held-out labels; no new routing.
7. **Numerical results:** SWAP gains one-step/adaptive/random 1.862/2.762/2.935%; depth 1.058/1.414/1.595%; mean SWAP search time 0.524/9.268/7.200 s. Random selection gap 3.286 pp; adaptive 3.520 pp. Historical distance diagnostic 83 picks at d=3–5 predicted 4.61%, actual .78%, 51.8% harmful.
8. **Validity limitations:** Only one search seed; normalization from test-circuit catalog, correlated sources, off-policy cached labels; no causal distance claim.
9. **Defensible conclusion:** Adaptive failed to beat random expansion; ranking gap is material; old Ridge not justified.
10. **Raw data and evidence:** [adaptive_full/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/adaptive_full/manifest.json); [adaptive_full/summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/adaptive_full/summary.csv); [beam_selection_gap/macro_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/beam_selection_gap/macro_summary.csv); [adaptive_full/per_source.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/adaptive_full/per_source.csv)
11. **Follow-up experiments:** Use equal time, true random selection vs scorer on fixed pools; log candidate and selection regret.

---

<a id="exp-014"></a>

### EXP-014 — Feature audit, family split and training preparation

**Status:** Artifact-backed / development

1. **Objective / hypothesis:** Establish family-disjoint design and inspect structural feature variation.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** 436 raw QASM shortlist → 87; train/validation/final 68/14/5, observed reuse 28/7/5; seed 42–46 for labels.
6. **Methodology:** Feature variation audit; locked historical split fixed_width_family_split_v1_2026_11_04; multi-step candidate and physical labels train-only.
7. **Numerical results:** 65 originals, 1,378 candidate rows, 1,443 total / 1,162 unique plans, 5,810 routing runs, 2,886 objective labels. Two extra interaction features invariant in 40 comparable circuits (report).
8. **Validity limitations:** Historical split not new T-05 split; observed reuse/no-neighbor not exhaustive; five seed labels not training-ready per label summary; 14 train families in model CV.
9. **Defensible conclusion:** Retain provenance; old ML development is not independent evaluation.
10. **Raw data and evidence:** [ml_split_v1/split_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_split_v1/split_summary.json); [ml_train_prepare_v1/label_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_train_prepare_v1/label_summary.json); [ml_train_prepare_v1/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_train_prepare_v1/manifest.json)
11. **Follow-up experiments:** Rebuild manifest/split before modern routing and group semantic duplicate families.

---

<a id="exp-015"></a>

### EXP-015 — Validity-aware two-operator pilot and depth 3 vs 5

**Status:** Reported / partial evidence

1. **Objective / hypothesis:** Test allowed-matrix generation parity and larger depth.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** Six development circuits; fresh evaluation 200–229 (reported).
6. **Methodology:** Suffix swap and chain transfer incremental cycle checking; compare old/new candidate generation, three vs five moves.
7. **Numerical results:** Reported 24 parity checks no disagreements; 820 discoveries depth3 vs 1,553 depth5; held-out SWAP 7.79%→8.33%, depth 5.40%→5.17%.
8. **Validity limitations:** Not independent families; discovery count not unique count; cannot infer generator is exhaustive or faster.
9. **Defensible conclusion:** Pilot suggests feasibility, not validated modern generator or practical improvement.
10. **Raw data and evidence:** [pilot_depth5/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/pilot_depth5/manifest.json); [pilot_six/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/pilot_six/manifest.json); [heldout_depth3_vs_5/heldout_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/heldout_depth3_vs_5/heldout_summary.json)
11. **Follow-up experiments:** P-03 exact neighbor-set comparison, rejection accounting, timing.

---

<a id="exp-016"></a>

### EXP-016 — Ridge/HGB, pairwise and nested ranking/gating

**Status:** Artifact-backed / negative

1. **Objective / hypothesis:** Test learning-based selection and separate gating from ranking.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Offline labels from EXP-014; model-library version unknown.
5. **Benchmarks and seeds:** 28 TRAIN circuits, 65 originals, 14 families, five routing seeds 42–46.
6. **Methodology:** GroupKFold 5 outer/3 inner in nested stage, 60 predictors; Ridge/HGB regression, pairwise logistic/HGB, independent gate, shadow audit.
7. **Numerical results:** SWAP regression OOF R² Ridge −6.305, HGB −.183. Nested final SWAP no_repair, depth logical_depth_rule. Shadow audit: SWAP 30/55 good proposals, 28 rejected, 2 accepted good and 2 bad; 15 missed opportunities. Gate final SWAP total ~0.
8. **Validity limitations:** Small independent family/source count despite many pairs; train-only CV; no untouched validation or final test; gate depth shadow only one fold.
9. **Defensible conclusion:** Topology-blind learning/gating not persuasive; do not restart ML without evidence of analytic scorer residual gap.
10. **Raw data and evidence:** [ml_model_cv_full_v1/learning_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_model_cv_full_v1/learning_summary.json); [ml_pairwise_cv_v2/pairwise_learning_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_pairwise_cv_v2/pairwise_learning_summary.json); [ml_nested_cv_v3/nested_learning_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_nested_cv_v3/nested_learning_summary.json); [ml_rank_gate_cv_v4/independent_gate_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_rank_gate_cv_v4/independent_gate_summary.json); [ml_rank_gate_v4_shadow/shadow_attribution_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_rank_gate_v4_shadow/shadow_attribution_summary.json)
11. **Follow-up experiments:** Disable historical models; conditional P-06 only on pre-registered trigger.

---

<a id="exp-017"></a>

### EXP-017 — Structural beam vs random (without ML)

**Status:** Artifact-backed / negative

1. **Objective / hypothesis:** Test whether cheap topology-blind structural guidance helps.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Legacy Qiskit; exact run version unverified.
5. **Benchmarks and seeds:** 65 training originals × 3 reps; routing seeds 300–304 on 74 distinct disagreement plans.
6. **Methodology:** Fixed score, guided expansion vs random expansion; targeted paired routing of disagreements; identical picks have exact zero relative difference.
7. **Numerical results:** 195 paired runs, 145 identical, 50 different, 29 structural wins/21 random wins; mean SWAP difference random−structural −0.0287 overall, +0.0204 equal-family. Equal raw attempts all 50 but equal valid counts only 4.
8. **Validity limitations:** Development only, targeted routing not direct aggregate gain vs original; not equal time; no topology info.
9. **Defensible conclusion:** No convincing superiority; park topology-blind structural beam.
10. **Raw data and evidence:** [ml_structural_beam_targeted_v2/disagreement_routing_summary.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_structural_beam_targeted_v2/disagreement_routing_summary.json); [ml_structural_beam_targeted_v2/family_paired_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ml_structural_beam_targeted_v2/family_paired_summary.csv)
11. **Follow-up experiments:** Compare modern feedback/scoring with equal wall-clock and paired seeds.

---

<a id="exp-018"></a>

### EXP-018 — Historical limited routing and multistep Ridge variants

**Status:** Artifact-backed / negative

1. **Objective / hypothesis:** Test routing allocation and specialized multistep predictions.
2. **Date:** Run date unknown; documented in historical research report by 2026-11-07.
3. **Git commit / provenance:** Run commit unknown; archived evidence snapshot `051874e14357df396eee04cf04cc93aeedfefe97` in GidNET repository (not necessarily executed revision).
4. **Environment / Qiskit:** Offline historical labels; exact versions per manifest to reconcile.
5. **Benchmarks and seeds:** 15 circuits listed explicitly in EXP-010 (7B). Seeds per manifests; reuse of earlier labels.
6. **Methodology:** Limited-routing allocation, repeat-best and top-k variants; multistep vs one-step regression; separate archived arms.
7. **Numerical results:** limited_routing_v2: repeat_best_5seed 3.115% vs top5_common1seed 2.638%, top1_3seed 2.814%, Ridge current 2.935%; ms25_full SWAP adaptive multi-step 1.236% vs random 1.108%; one-step adaptive .781% vs random .971%.
8. **Validity limitations:** Different call budgets, offline reuse, no common measured end-to-end wall-clock; note run arm and objective, do not pool.
9. **Defensible conclusion:** No decisive case for more complex ranking/routing allocation.
10. **Raw data and evidence:** [limited_routing_v2/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/limited_routing_v2/manifest.json); [limited_routing_v2/macro_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/limited_routing_v2/macro_summary.csv); [ms25_full/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ms25_full/manifest.json); [ms25_full/macro_summary.csv](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/ms25_full/macro_summary.csv); [limited_routing_offline/manifest.json](https://github.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/tree/051874e14357df396eee04cf04cc93aeedfefe97/limited_routing_offline/manifest.json)
11. **Follow-up experiments:** Reassess extra routing calls against best-of-k including initial route.

---

<a id="exp-019"></a>

### EXP-019 — CaQR/DQCC baseline adapters and semantic smoke

**Status:** Reported / not independently verified

1. **Objective / hypothesis:** Test generator-neutral plan extraction and classical readout validity.
2. **Date:** Historical run date not recovered; reported by December 2026.
3. **Git commit / provenance:** Unknown (recover original run receipt; artifact commit is not run commit).
4. **Environment / Qiskit:** Reported Python 3.11.16, Qiskit 0.45.3, NetworkX 3.6.1, NumPy 1.24.4, pandas 2.0.3.
5. **Benchmarks and seeds:** DQCC demo; ex1_226, graycode6_47, test1/2/3; minimum_remaining_values/random_greedy, seeds 42–51 each.
6. **Methodology:** Extract plan; validate width/dependencies; compare output distribution.
7. **Numerical results:** Reported demo active/declared width 4→2, 2 reuse edges TVD 0.0; 100/100 SEMANTIC_PASS across 5×2×10.
8. **Validity limitations:** Exact circuit/plan and seed logs absent; zero-input classical-output checks, not arbitrary-input channel guarantee; CaQR initial extraction reported separately.
9. **Defensible conclusion:** Promising adapter smoke only; not a publishable general equivalence claim.
10. **Raw data and evidence:** Historical DQCC audit (local `dqcc_reuse_audit`, `reuse_validity.py`); original logs pending; ASTER `pilot_cases/` contains reference plans, not proof of run.
11. **Follow-up experiments:** Recover source repository revision, raw audit CSV and rerun modern adapter validation.

---

<a id="exp-020"></a>

### EXP-020 — Phase 3–6 refactor and Ridge compatibility audit

**Status:** Artifact-backed / compatibility warning

1. **Objective / hypothesis:** Check generator-neutral code/module integration; do not assume old checkpoint compatibility.
2. **Date:** Historical run date not recovered; reported by December 2026.
3. **Git commit / provenance:** Archive Phase 3–6 manifests in ASTER snapshot `2ba14c6318f1a10a7e4985774556a5129577fc76`; executed commits unknown.
4. **Environment / Qiskit:** Phase 3 Python 3.13 without Qiskit; phase 4 Qiskit optional tests skipped; legacy checkpoint inference.
5. **Benchmarks and seeds:** 15 historical circuits, 1,267 plans, 23 structural columns; 25-column checkpoint incl. compiled features; new model 199 training pairs across 14 circuits.
6. **Methodology:** Refactor search/validity/materializer/routing, compare stored features and model metadata; audit standardization drift; integrate separate materializer model.
7. **Numerical results:** Phase3 39 pass/2 skip; Phase4 49 pass/4 skip. Historical reference normalizer max absolute z drift 1.2483 (cnt3-5_179) and 2.0964 (_180), 260/519 differences above tolerance; no physical gain measured. Materializer hash differs from training-time compiler.
8. **Validity limitations:** Schema match ≠ feature parity; no original training pairs in integration bundle; training-pool independence unverified; 1-step model distribution shift in deeper search.
9. **Defensible conclusion:** Old/new models must be separated; no approval to reuse checkpoints.
10. **Raw data and evidence:** [docs/archive/PHASE3_MANIFEST.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/archive/PHASE3_MANIFEST.json); [docs/archive/PHASE4_MANIFEST.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/archive/PHASE4_MANIFEST.json); [docs/archive/PHASE5_MANIFEST.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/archive/PHASE5_MANIFEST.json); [docs/archive/PHASE6_MANIFEST.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/archive/PHASE6_MANIFEST.json); [reports/historical_reference_audit.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/historical_reference_audit.json); [docs/archive/MODEL_INTEGRATION_AUDIT.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/archive/MODEL_INTEGRATION_AUDIT.json)
11. **Follow-up experiments:** Freeze model hashes; disable legacy weights in T-04C; recover old training artifacts if needed.

---

<a id="exp-021"></a>

### EXP-021 — CaQR_162 materializer-Ridge v2 campaign

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Test materializer-Ridge repair on CaQR-generated starts, coverage and physical quality.
2. **Date:** Historical run date not recovered; reported by December 2026.
3. **Git commit / provenance:** Run commit unknown; pinned file and model SHA-256 values in evaluation_protocol.json; artifact snapshot 2ba14c6318f1a10a7e4985774556a5129577fc76.
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for legacy campaigns; confirm run lockfile.
5. **Benchmarks and seeds:** 162 roster, 2 final-test reserved, 160 non-reserved; 113 no_reuse, 9 no_observed_neighbor, 38 ready; 228 successful objective-seed jobs. Seeds 200,211,223; control offset 1000.
6. **Methodology:** Materializer model set, random_beam, one_step arm, budget120, max_depth5, reference_attempts150, heavy_hex7, separate SWAP/depth. Route top selection; guard / Best-of-2 metrics per saved tables.
7. **Numerical results:** 38 evaluated per objective; macro gains SWAP 5.7229%, depth 3.4198%; 20/23 any positive, 14/11 any negative proposal, 17/21 any beats Best-of-2 (SWAP/depth counts).
8. **Validity limitations:** Exploratory, non-independent training/unassigned split, percentage conditional on nonzero baselines, only 3 seeds, final guard not expected gain; no-observed-neighbor is not proved absent. External wide extends initial cohort; do not add sample sizes. Old/new model results must not pool.
9. **Defensible conclusion:** Coverage limited, conditional improvements exist but no demonstrated fair superiority or generalization.
10. **Raw data and evidence:** [reports/v1_baseline/caqr_162_results_materializer_ridge_v2/evaluation_protocol.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/caqr_162_results_materializer_ridge_v2/evaluation_protocol.json); [reports/v1_baseline/caqr_162_results_materializer_ridge_v2/summary_162.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/caqr_162_results_materializer_ridge_v2/summary_162.json); [reports/v1_baseline/caqr_162_results_materializer_ridge_v2/per_circuit_objective.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/caqr_162_results_materializer_ridge_v2/per_circuit_objective.csv); [reports/v1_baseline/caqr_162_results_materializer_ridge_v2/screening_162.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/caqr_162_results_materializer_ridge_v2/screening_162.csv); pre-cleanup [caqr_162_results_materializer_ridge_v2](https://github.com/atenaraeisi/ASTER/tree/b3de59852e2795bf98b30940a362f7b8f38b0eca/caqr_162_results_materializer_ridge_v2) contains 228 routing_report.json paths in tree inventory (not row-audited).
11. **Follow-up experiments:** Run all preselected eligible circuits with modern fixed-width evaluation, equal time, full funnel including failures.

---

<a id="exp-022"></a>

### EXP-022 — External QASMBench initial campaign

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Test materializer-Ridge repair on CaQR-generated starts, coverage and physical quality.
2. **Date:** Historical run date not recovered; reported by December 2026.
3. **Git commit / provenance:** Run commit unknown; pinned file and model SHA-256 values in evaluation_protocol.json; artifact snapshot 2ba14c6318f1a10a7e4985774556a5129577fc76.
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for legacy campaigns; confirm run lockfile.
5. **Benchmarks and seeds:** 36 roster, 8 reserved, 28 explored; 19 no_reuse, 5 no_observed_neighbor, 4 ready; external categories small/medium, ≤16 qubits, ≤3000 gates. Seeds 200,211,223; control offset 1000.
6. **Methodology:** Materializer model set, random_beam, one_step arm, budget120, max_depth5, reference_attempts150, heavy_hex7, separate SWAP/depth. Route top selection; guard / Best-of-2 metrics per saved tables.
7. **Numerical results:** 24 successful jobs; SWAP 5.5053% over only 1 percentage-defined circuit of 4; depth 1.9231% over 4; any beats Best-of-2 0/1; negative proposals 1/1.
8. **Validity limitations:** Exploratory, non-independent training/unassigned split, percentage conditional on nonzero baselines, only 3 seeds, final guard not expected gain; no-observed-neighbor is not proved absent. External wide extends initial cohort; do not add sample sizes. Old/new model results must not pool.
9. **Defensible conclusion:** Coverage limited, conditional improvements exist but no demonstrated fair superiority or generalization.
10. **Raw data and evidence:** [reports/v1_baseline/results_external_qasmbench_v1/evaluation_protocol.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/evaluation_protocol.json); [reports/v1_baseline/results_external_qasmbench_v1/summary_external.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/summary_external.json); [reports/v1_baseline/results_external_qasmbench_v1/per_circuit_objective.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/per_circuit_objective.csv); [reports/v1_baseline/results_external_qasmbench_v1/screening_external.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/screening_external.csv); [reports/v1_baseline/results_external_qasmbench_v1/external_roster.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/external_roster.csv); [reports/v1_baseline/results_external_qasmbench_v1/excluded_inputs.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_v1/excluded_inputs.csv); pre-cleanup [results_external_qasmbench_v1](https://github.com/atenaraeisi/ASTER/tree/b3de59852e2795bf98b30940a362f7b8f38b0eca/results_external_qasmbench_v1) contains 24 routing_report.json paths in tree inventory (not row-audited).
11. **Follow-up experiments:** Run all preselected eligible circuits with modern fixed-width evaluation, equal time, full funnel including failures.

---

<a id="exp-023"></a>

### EXP-023 — External QASMBench wide campaign

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Test materializer-Ridge repair on CaQR-generated starts, coverage and physical quality.
2. **Date:** Historical run date not recovered; reported by December 2026.
3. **Git commit / provenance:** Run commit unknown; pinned file and model SHA-256 values in evaluation_protocol.json; artifact snapshot 2ba14c6318f1a10a7e4985774556a5129577fc76.
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for legacy campaigns; confirm run lockfile.
5. **Benchmarks and seeds:** 52 roster, 14 reserved, 38 explored; 26 no_reuse, 5 no_observed_neighbor, 7 ready; small/medium/large, ≤32 qubits, ≤10000 gates. Seeds 200,211,223; control offset 1000.
6. **Methodology:** Materializer model set, random_beam, one_step arm, budget120, max_depth5, reference_attempts150, heavy_hex7, separate SWAP/depth. Route top selection; guard / Best-of-2 metrics per saved tables.
7. **Numerical results:** 42 successful jobs; SWAP 7.4842% over 4 percentage-defined of 7; depth 2.6810% over 7; any beats Best-of-2 3/3; negative proposals 3/2.
8. **Validity limitations:** Exploratory, non-independent training/unassigned split, percentage conditional on nonzero baselines, only 3 seeds, final guard not expected gain; no-observed-neighbor is not proved absent. External wide extends initial cohort; do not add sample sizes. Old/new model results must not pool.
9. **Defensible conclusion:** Coverage limited, conditional improvements exist but no demonstrated fair superiority or generalization.
10. **Raw data and evidence:** [reports/v1_baseline/results_external_qasmbench_wide_v1/evaluation_protocol.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/evaluation_protocol.json); [reports/v1_baseline/results_external_qasmbench_wide_v1/summary_external.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/summary_external.json); [reports/v1_baseline/results_external_qasmbench_wide_v1/per_circuit_objective.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/per_circuit_objective.csv); [reports/v1_baseline/results_external_qasmbench_wide_v1/screening_external.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/screening_external.csv); [reports/v1_baseline/results_external_qasmbench_wide_v1/external_roster.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/external_roster.csv); [reports/v1_baseline/results_external_qasmbench_wide_v1/excluded_inputs.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/v1_baseline/results_external_qasmbench_wide_v1/excluded_inputs.csv); pre-cleanup [results_external_qasmbench_wide_v1](https://github.com/atenaraeisi/ASTER/tree/b3de59852e2795bf98b30940a362f7b8f38b0eca/results_external_qasmbench_wide_v1) contains 42 routing_report.json paths in tree inventory (not row-audited).
11. **Follow-up experiments:** Run all preselected eligible circuits with modern fixed-width evaluation, equal time, full funnel including failures.

---

<a id="exp-024"></a>

### EXP-024 — DQCC_162 and historical V1 benchmark comparison

**Status:** Reported / negative

1. **Objective / hypothesis:** Evaluate V1 on DQCC and compare prior/new Ridge, guard, original rerouting.
2. **Date:** December 2026 (exact date unknown).
3. **Git commit / provenance:** Unknown (recover original run receipt; artifact commit is not run commit).
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for legacy campaigns; confirm run lockfile.
5. **Benchmarks and seeds:** 162 roster; 160 non-reserved; seed 200 (reported DQCC coverage). Prior campaign routing seeds 200,211,223 not confirmed for every arm.
6. **Methodology:** Historical offline report aggregates legacy checkpoints and DQCC generator; compare Original Best-of-2.
7. **Numerical results:** Reported 47 with reuse, 46 successful seed-200 runs, 35 with n_scored>0; 11 no scored among 46. User reported advantage against Best-of-2 mean SWAP 0.10 DQCC, 1.02 CaQR, ~3.8× runtime. Reported old SWAP coeffs stronger for SWAP, new stronger for depth; hybrid not controlled.
8. **Validity limitations:** Raw DQCC data and paired timing not recovered. n_scored>0 ≠ exhaustive neighbor count. Means possibly conditioned and different populations; no statistical significance assertion.
9. **Defensible conclusion:** V1 has not convincingly beaten rerouting; no established advantage of mixing checkpoints.
10. **Raw data and evidence:** Historical `Qubit_Reuse_Repair_Complete_Experiments_FA.pdf` and Dec 20/27 research discussions; raw CSV and paired run receipts needed.
11. **Follow-up experiments:** Recover exact DQCC reports and each checkpoint version; modern T-06/T-12 with fair budgets.

---

<a id="exp-025"></a>

### EXP-025 — External5 positive-SWAP selection and DQCC Hybrid preflight

**Status:** Reported / failed preflight

1. **Objective / hypothesis:** Explore larger external selected positive cases and test hybrid generator integration.
2. **Date:** December 2026.
3. **Git commit / provenance:** Unknown (recover original run receipt; artifact commit is not run commit).
4. **Environment / Qiskit:** Qiskit 0.45.3 reported for legacy campaigns; confirm run lockfile.
5. **Benchmarks and seeds:** CaQR External5; DQCC `cnt3-5_179`, --seeds 200 for failed attempt.
6. **Methodology:** Selected positive-SWAP cases; run Hybrid addon preflight.
7. **Numerical results:** DQCC attempt aborted: REPOSITORY VERSION MISMATCH. Sample plan audit widths 3, 4, 12 (not linked to specific case). No valid numerical gain for aborted run.
8. **Validity limitations:** Selection by positive gain invalid for population-level performance; no routing on aborted execution; local ZIPs not recovered.
9. **Defensible conclusion:** Only a diagnostic/failed attempt, not an experiment proving hybrid effectiveness.
10. **Raw data and evidence:** Reported `CaQR_External_5_Large_Positive_SWAP_NewRidge.zip`, `DQCC_External5_Hybrid_Addon.zip`, `dqcc_plan_audit.csv` (local files, unverified).
11. **Follow-up experiments:** Recover bundle hashes, original error log and lockfile, rerun representative cohort without gain selection.

---

<a id="exp-026"></a>

### EXP-026 — T-01 — speed and reachability audit

**Status:** Artifact-backed / bounded

1. **Objective / hypothesis:** Locate materializer/validation bottlenecks and assess stale reachability after edge deletion.
2. **Date:** Report committed 2026-12-14; exact run date unknown.
3. **Git commit / provenance:** Report commit `2a0fe31a8f415ac063972e32d9c752c799ef66e0`; baseline v1-baseline (report).
4. **Environment / Qiskit:** Python 3.12.10, Qiskit 0.45.3, NetworkX 3.6.1.
5. **Benchmarks and seeds:** gcm_h6, swap_test_n25, dnn_n16, multiply_n13, rd84_142, bigadder_n18; search seed 2026.
6. **Methodology:** random_beam/Ridge swap budget120 depth5 beam5, per-parent keep40, raw attempts2400; profile four timing buckets.
7. **Numerical results:** gcm_h6 22.589s total, materializer 17.8185s (78.9%), validity 4.4958s (19.9%), 103/2400 scored/attempts; across 6 materialization 58.9–78.9%; illegal boundary 36.4–75.3% reported. No stale deletion bug found in inspected path (rebuild closure).
8. **Validity limitations:** Single workload/profile setup, not general proof of cache safety or speed gains; use actual timings not earlier ~18s total shorthand.
9. **Defensible conclusion:** Avoid materializing every inner-loop candidate; early allowed-matrix filtering and parity tests justified.
10. **Raw data and evidence:** [reports/t01_profiling_audit.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/t01_profiling_audit.md); `scripts/profile_t01_search.py`; local detailed traces pending.
11. **Follow-up experiments:** T-04C/P-03 profile modern suite, compare exact neighbor sets and cache invalidation.

---

<a id="exp-027"></a>

### EXP-027 — T-02 — materializer, reset and terminal measurement policy

**Status:** Report-backed / bounded

1. **Objective / hypothesis:** Unify reset lowering and depth computation, validate exact classical outputs; avoid overrestrictive predecessor policy.
2. **Date:** 2026-12-16 to 2026-12-26 code history; validation receipt date unknown.
3. **Git commit / provenance:** `b28711914534ee22ec3dfb52fac10f0a82706ea1`, `e7366c8a0970426d205ef19535be56d0c97642a7`, final `1bc6e5f04355e5c385764b66ebaf2e8a3ed2b3e6`.
4. **Environment / Qiskit:** Python 3.12.10 / Qiskit 0.45.3 / NumPy 1.26.4.
5. **Benchmarks and seeds:** 201 plans, 198 with QASM; 2 asymmetric 4-qubit entangled exhaustive cases, negative controls; deterministic exact tests.
6. **Methodology:** Canonical reset lowering only for legacy norm_depth; native reset executable. Opt-in require_terminal_measurement=False default in checker and materializer; exact branching simulator compares specified classical readout.
7. **Numerical results:** Report: 137 passed/0 failed/0 skipped in 15.53s; TVD <1e−10 in tested positives, wrong classical bit/missing reset TVD 1.0; 158 measurement-free and 6 partial sources, strict rule rejected 49 otherwise-valid CaQR plans. Multi-reset shared first instruction fixed; legacy external caqr_hook 3/9 depth discrepancy unresolved/superseded.
8. **Validity limitations:** Classical readout from |0…0>, bounded simulation, not full channel or arbitrary input. Qiskit 2.x c_if migration pending. T-03B completion wording says reused predecessor must be terminally measured; conflicts with final T-02 default, reconcile policy and actual code before T-05.
9. **Defensible conclusion:** T-02 small supported regressions passed in reported legacy run; opt-in policy required by observed corpus, not universal endorsement of unmeasured-wire reuse semantics.
10. **Raw data and evidence:** [docs/STATIC_MATERIALIZER_RESET_EQUIVALENCE.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/STATIC_MATERIALIZER_RESET_EQUIVALENCE.md); `tests/test_reset_semantic_regressions.py`, `tests/test_shared_first_instruction_reset.py`; T-02 report supplied separately; temporary audit artifacts removed by final commit.
11. **Follow-up experiments:** Rerun modern, reconcile output-observable policy for measurement-free circuits; recover before/after matched audit and test logs.

---

<a id="exp-028"></a>

### EXP-028 — T-03 — QASM3 conversion pilot

**Status:** Reported / superseded by direct ingestion

1. **Objective / hypothesis:** Check static QASM3→QASM2 conversion fidelity and cost before unified loader.
2. **Date:** 2026-12-20–21.
3. **Git commit / provenance:** Conversion evidence commits `b9ae62c5ec917bbaa75fe1a13ba78f89111001a6`, `e70e131a70835a81b181f0a38e68a7f1151b1a6c`; exact run commit unknown.
4. **Environment / Qiskit:** Reported Qiskit 2.5.2 modern, 0.45.3 legacy.
5. **Benchmarks and seeds:** 16 MQT Bench circuits; random probes=1, max-qubits=12, timeout 600; seed value unknown.
6. **Methodology:** Convert static QASM3 to QASM2, run bounded semantic probes.
7. **Numerical results:** Reported 16 processed; graphstate_indep_opt0_8, grover_indep_opt0_10/11 passed probe; Grover expansion example ~119,445 gates (exact circuit pending).
8. **Validity limitations:** Probe pass not universal equivalence; converted large circuits can explode; full conversion outcomes not recovered in current tree.
9. **Defensible conclusion:** Conversion alone inadequate; keep raw QASM3 and use direct static loader.
10. **Raw data and evidence:** Historical `scripts/convert_mqt_qasm3.py`, `scripts/validate_t03_qasm_semantics.py`, `results/t03_mqt_conversion_v1/conversion_report.csv` (reported local, not on current tree); evidence commits above.
11. **Follow-up experiments:** Compare direct vs converted under fixed representation, preserve failure/timeout and provenance.

---

<a id="exp-029"></a>

### EXP-029 — T-03 — benchmark collection v1/v2

**Status:** Artifact-backed / dataset audit

1. **Objective / hypothesis:** Collect raw diverse circuits without selection on repair gain.
2. **Date:** 2026-12-21 (artifact commits).
3. **Git commit / provenance:** v1 `9678cff24c3848cf5540d88ec196df46f2b0bc37`; v2 `a85c25c1baeecf34d17beac91da7ef529f51a72d`.
4. **Environment / Qiskit:** Mixed source generation environments per manifests; no routing Qiskit version.
5. **Benchmarks and seeds:** v1 178: MQT16,QASMBench132,SupermarQ30; v2 250: MQT64,QASMBench132,SupermarQ30, QAOA12,GRCS12; seeds per source manifest.
6. **Methodology:** Verify copies and hash, classify families/width/scope; retain raw/failed rows and exclude transpiled variants.
7. **Numerical results:** V1 45 families/76 primary, 178/178 verified copies, 148 archive verified, 30 generated report, 120 excluded transpiled; missing header 1. V2 47 families,148 primary 10–40q, 250 unique byte hashes, 250 copy verified, 6 recovered export failures, 1 missing header.
8. **Validity limitations:** Byte uniqueness ≠ semantic uniqueness; family assignment provisional; repairability pending; recovered exports require provenance.
9. **Defensible conclusion:** 250 inputs are collected candidates, not 250 successful repair benchmarks.
10. **Raw data and evidence:** [docs/t03/v1/summary.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03/v1/summary.json); [docs/t03/v2/summary.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03/v2/summary.json); [docs/t03/v2/benchmark_manifest.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03/v2/benchmark_manifest.csv); [docs/t03/v2/collection_issues.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03/v2/collection_issues.csv); [docs/t03/v2/extension_evidence.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03/v2/extension_evidence.csv)
11. **Follow-up experiments:** Use T-03B normalization/provenance; T-05 funnel and family-disjoint split.

---

<a id="exp-030"></a>

### EXP-030 — T-03B — ten-circuit representation pilot

**Status:** Artifact-backed / exploratory

1. **Objective / hypothesis:** Assess need for canonical input representation and effect on plans/features/route.
2. **Date:** 2026-12-25–26; report 2026-12-28.
3. **Git commit / provenance:** `4a584d13bdb9a7ec04fe7b564f539f4a326648dc`, `590c49cb9fbac266f53e007ff81df068d82374c6`, report `67d166a6c4660ce6cfbea3dbb0afd63af6ca6105`.
4. **Environment / Qiskit:** Qiskit 0.45.3 QASM2/CaQR; 2.5.2 QASM3 explicit plans; reference QS b44f773 modified tree (hashes in pilot).
5. **Benchmarks and seeds:** Deutsch2, Bell4, W-state3, adder10, BV14; graphstate8, Grover10, AE12, QAOA16, GRCS16. Routing seed200 line (3 pairs).
6. **Methodology:** Compare parsed A vs canonical B in same version/width; 5 pairs QS, 5 pairs explicit plans; bounded readout where possible.
7. **Numerical results:** All 10 legacy paired outputs valid/materialized, same plan signature within each pair; Bell reduced width by one, other 4 full-width. All 10 modern arms valid/materialized. Grover 38→33,681 instructions, 0→13,022 2Q operations. Four small cases readout max TVD 3.84e−16; three paired routes Deutsch (0,5)→(0,4), Bell (0,27)→(0,17), W (3,16)→(3,19) SWAP/depth.
8. **Validity limitations:** Small paired convenience selected by family/width; QS not direct QASM3, large Grover omitted; timing single order confounded; wider semantics unverified, not repair quality.
9. **Defensible conclusion:** Representation can affect features/cost without width change; freeze canonical representation.
10. **Raw data and evidence:** [docs/t03b/completion.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/completion.md); [docs/t03b/final/representation_pilot.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/representation_pilot.json)
11. **Follow-up experiments:** T-04 modern adapter checks and route evaluation; record representation hash.

---

<a id="exp-031"></a>

### EXP-031 — T-03B — provenance and full 250-input audit

**Status:** Artifact-backed / bounded

1. **Objective / hypothesis:** Screen static input integrity, normalization, semantic evidence and reproducibility.
2. **Date:** 2026-12-26; report 2026-12-28.
3. **Git commit / provenance:** `590c49cb9fbac266f53e007ff81df068d82374c6`; report `67d166a6c4660ce6cfbea3dbb0afd63af6ca6105`.
4. **Environment / Qiskit:** Python3.12.10, Qiskit2.5.2, importer0.6.0; AE QPY read via 2.6.3.
5. **Benchmarks and seeds:** 250 v2 rows, 148 primary; seed3703, 3 random probes+zero; fixed budgets.
6. **Methodology:** aster-static-v1 (42 gates), max 50k instructions/200k steps/depth32/15s normalization/120s subprocess, local 512 checks up to 4q, exact operator≤6q/probes≤10q, tol1e−9. Include hashes and provenance, reuse 6 checkpoint receipts, 244 processed.
7. **Numerical results:** 250 verified,235 parsed,209 canonical+roundtrip, 67 exact/27 operator/86 compositional/6 probes/23 unverified, 180 screening-eligible overall, 121/148 primary. 41 no canonical: 12 parser,3 include ambiguities,13 static unsupported,13 resource failures. Grover11/12 cap. 31 comparable include hashes identical; 3 ambiguous held. Six recovered AE exports fail phase-sensitive provenance (126 local phase mismatches), held; 12 GRCS pass provenance. Legacy 176 tests/5 skips, modern focused 46 passed (reported).
8. **Validity limitations:** Screening eligible not repairable; evidence classes differ in strength; exact input/normalization not materialized circuit equivalence. QASM3 dynamic excluded; DQCC/GidNET verification deferred. Full canonical artifacts and receipts local.
9. **Defensible conclusion:** Input audit complete within bounded scope; 121 primary candidates can enter downstream screening.
10. **Raw data and evidence:** [docs/t03b/completion.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/completion.md); [reports/ASTER_T03B_Experimental_Report.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/reports/ASTER_T03B_Experimental_Report.md); [docs/t03b/final/audit_manifest.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/audit_manifest.csv); [docs/t03b/final/audit_summary.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/audit_summary.json); [docs/t03b/final/provenance.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/provenance.json); [docs/t03b/evidence/qelib_comparison.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/evidence/qelib_comparison.csv)
11. **Follow-up experiments:** Resolve 3 includes, recover phase-correct AE exports; T-05 generator screening; preserve rejected rows.

---

<a id="exp-032"></a>

### EXP-032 — T-03B — historical CaQR_162 overlap audit

**Status:** Artifact-backed / held

1. **Objective / hypothesis:** Check old corpus identities, canonical representation and overlap without treating old holdout as development.
2. **Date:** 2026-12-26; report 2026-12-28.
3. **Git commit / provenance:** Same code/report commits as EXP-031.
4. **Environment / Qiskit:** Python3.12.10, Qiskit0.45.3; normalization same limits, semantic checks not run.
5. **Benchmarks and seeds:** 162 historical roster; 160 source hashes verified; two reservations squar5_261 and wim_266 held; seed3703 in settings not used for semantics.
6. **Methodology:** Audit legacy identity/parse/canonical hashes; compare against T-03 v2 hash set, all historical rows held.
7. **Numerical results:** 160/162 identity and parse pass, 146 normalized+roundtrip, 14 resource failures, 2 identity failures; zero semantic runs and all 162 held. Three exact duplicate groups: 9symml_195/sym9_193; cm42a_207/pm1_249; ex1_226/xor5_254. Zero matching raw/canonical hashes across published sets.
8. **Validity limitations:** Missing hash for reserved rows; no semantic comparison; distinct hashes do not exclude semantic equivalents or same-family leakage.
9. **Defensible conclusion:** Do not include historical corpus automatically in new train/test; only verified identities can support overlap checks.
10. **Raw data and evidence:** [docs/t03b/final/caqr162_audit.csv](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/caqr162_audit.csv); [docs/t03b/final/caqr162_summary.json](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/final/caqr162_summary.json); [docs/t03b/completion.md](https://github.com/atenaraeisi/ASTER/tree/2ba14c6318f1a10a7e4985774556a5129577fc76/docs/t03b/completion.md)
11. **Follow-up experiments:** Reconcile historical sources, group families and duplicates, protect test reservations.

---

<a id="exp-033"></a>

### EXP-033 — Modern foundational validation (T-04/T-05/T-06 + G_w)

**Status:** Planned

1. **Objective / hypothesis:** Falsify or support remaining fixed-width repair opportunity using modern compilation and complete neighbor/landscape analysis.
2. **Date:** Target T-06 2027-01-12; review proposed 2027-01-15; not executed.
3. **Git commit / provenance:** Pending frozen protocol and implementation.
4. **Environment / Qiskit:** Modern Qiskit pinned stable compatible version; opt=2,3; exact environment TBD T-04.
5. **Benchmarks and seeds:** Locked family-based training cohort; small exact subset pre-registered; 20 routing seeds per roadmap, IDs pending T-05B.
6. **Methodology:** Revalidate 7B, audit semantic and physical width, compare all-valid vs reachable spaces and modern discovery/held-out oracle; baseline quality/runtime curves incl. reroute/regeneration.
7. **Numerical results:** No results yet; no Go decision.
8. **Validity limitations:** Compute budgets, generator validity, family coverage, routing noise and physical width are unresolved.
9. **Defensible conclusion:** Proceed to new repair only after phase-1 gate passes.
10. **Raw data and evidence:** Pending manifests/raw outputs; see DEC-012 and DEC-013.
11. **Follow-up experiments:** Owners agree thresholds before viewing pilot; record Go/No-Go and update registry.

---

<a id="exp-034"></a>

### EXP-034 — Core and final evaluation (T-07–T-22)

**Status:** Planned

1. **Objective / hypothesis:** Test P-01 feedback, P-02 topology score, P-03 valid neighbors and combined core; eventual independent final evaluation.
2. **Date:** Conditional on T-06; core T-12 target 2027-01-28.
3. **Git commit / provenance:** Pending.
4. **Environment / Qiskit:** Modern locked stack; two opt levels, topology and seeds fixed by protocol.
5. **Benchmarks and seeds:** Training full cohort; family-disjoint validation/final holdout; seed manifest pending; final 10–20 per roadmap, separate fresh-plan 20.
6. **Methodology:** Equal end-to-end wall-clock comparison against Original, Best-of-2/k, random, regeneration; ablations, exact oracle, physical width and semantics; freeze before final test.
7. **Numerical results:** No results yet.
8. **Validity limitations:** Do not tune on final holdout or activate optional proposals absent trigger.
9. **Defensible conclusion:** Only report confirmed mechanisms and results; negative result path remains available.
10. **Raw data and evidence:** Pending T-05B/T-17 manifests and data; see decisions.
11. **Follow-up experiments:** T-12 gate then conditional P-04–P-08, final frozen evaluation.

---

<a id="exp-035"></a>

### EXP-035 — QR-Map integration and matched fixed-width pilot

**Status:** Artifact-backed exploratory pilot

1. **Objective:** Validate standalone QR-Map plan ingress and exercise ASTER repair on matched fixed-width common routes.
2. **Date:** 2026-12-30.
3. **Git commit / provenance:** Runner and evidence in the QR-Map integration commit, based on ASTER main `51fa7ba9beeb593cd7bf33222671cbe0337146be`. QR-Map checkout `0f3df5be9b26e4704079538ffff089027fcc29f3`. The data record contains the manifest, circuit, and schema digests.
4. **Environment / Qiskit:** ASTER CPython 3.12.10 / Qiskit 2.5.2. QR-Map CPython 3.12.7 / Qiskit 2.6.3. Exact dependency versions appear in the evidence.
5. **Benchmarks and seeds:** All five T-03B QASM2 pilot cases plus its MQT graph-state control. Cohort fixed before measuring repair. Common route seed 200, repair seed 2026, native route seed 200.
6. **Methodology:** Compare common ASTER materialization and SABRE at level 1 on a bidirectional line with the same per-case budget, seed and placement policy in each arm. Record the frozen proposal and guarded selection. Run native QR-Map basic routing at level 0 as a diagnostic.
7. **Numerical results:** All six preserved initial full width. The graph-state case went from 3 to 0 SWAPs and depth 17 to 10 at width 5. The other five had zero deltas. Five passed exact readout and one exceeded the branch limit.
8. **Validity limitations:** Single-seed engineering pilot. Exact audit covers the original classical marginal under ideal all-zero initialization. Native placement and optimizer settings differ from the common arms.
9. **Conclusion:** The adapter supports validated fixed-width repair with the modern common stack on the tested static circuits.
10. **Evidence:** [Pilot JSON](qr-map-pilot.json), [runner and cohort](../scripts/run_qr_map_pilot.py), [integration report and commands](../docs/QR_MAP_INTEGRATION.md).
11. **Follow-up:** Any larger campaign uses the cohort, seed and equal-cost rules in DEC-008 and DEC-012.

---

<a id="exp-036"></a>

### EXP-036 — QR-Map final audit at optimization levels 2 and 3

**Status:** Artifact-backed integration audit

1. **Objective:** Reproduce the fixed EXP-035 cohort with the intended modern stack and verify layout provenance, fixed width, readout and baseline test compatibility.
2. **Date:** 2026-12-30.
3. **Git commit / provenance:** ASTER audit code `7752ef379317a9d8b8c3b8471ddc22b246e4b7ff` on top of `6888012`. QR-Map clean GitHub checkout `0f3df5be9b26e4704079538ffff089027fcc29f3`. Both reports record schema and data digests and the verified worker import.
4. **Environment / Qiskit:** Separate fresh CPython 3.12.10 environments using Qiskit 2.6.3 for ASTER evaluation and the worker.
5. **Benchmarks and seeds:** Same six cases, route seed 200, structural search seed 2026 and native seed 200 as EXP-035. The audit used SHA-256-verified original circuit and include bytes from the T-03 archives.
6. **Methodology:** Use the existing common materializer and matched SABRE router, once at each optimization level. Preserve native slot and placement metadata and record common routed layouts. Use exact statevector and density-matrix distributions for Bernstein–Vazirani and ASTER's branch audit for the other five cases.
7. **Numerical results:** Both levels preserved all initial widths and passed all exact readout comparisons. Graph state went from 1 to 0 explicit SWAPs and depth 13 to 9 at width 5 at each level. The other five cases tied at both levels.
8. **Validity limitations:** Single-seed engineering evidence for ideal classical readout from a fixed input. Both main and the audit branch reproduce 16 `c_if` failures in reset lowering, Ridge features and one legacy fixture on Qiskit 2.6.3.
9. **Conclusion:** GO for the model-free QR-Map integration. Modern Ridge and reset-lowered-feature parity require the separate compatibility work.
10. **Evidence:** [Level 2 JSON](qr-map-pilot-qiskit263-opt2.json), [level 3 JSON](qr-map-pilot-qiskit263-opt3.json), [historical level 1 JSON](qr-map-pilot.json), [integration report](../docs/QR_MAP_INTEGRATION.md).
11. **Follow-up:** Keep larger-cohort topology, seed and optimizer-level choices under DEC-008, DEC-012 and DEC-019.

<a id="exp-037"></a>

### EXP-037 — Modern QS-CaQR integration and native SR pilot

**Status** Artifact-backed local integration audit

1. **Objective.** Validate modern independent QS-CaQR plan ingress and compare fixed-width ASTER evaluation before and after repair. Assess native SR-CaQR separately.
2. **Date.** 2026-12-31.
3. **Git provenance.** ASTER base `4987cf19c32b3e7b76b0c78755c33e6fa8b15949`, protocol `b22432d85356eeae7c47e49e820d7868a29d5e76`, readout audit `0a9b7a0b23be405060f5e1319cd9b65ee1db7446`, external CaQR `3f9c19db1995ea139627ffc8328a5e1168b15c62`.
4. **Environment.** Shared CPython 3.12.10 and Qiskit 2.6.3. The verified worker environment had no GidNET. [Dependency pins](../requirements-caqr-pilot.txt)
5. **Benchmarks and seeds.** Fixed six-case EXP-036 cohort plus sparse-ID, measurement-only, unmeasured and native routing controls. Common route seed 200 and structural search seed 2026.
6. **Methodology.** Compare initial and repaired QS plans with matched common ASTER materialization and SABRE on a bidirectional line at levels 2 and 3 separately. Run SR once per eligible case at the matched budget, preserving its native route and placement.
7. **Numerical results.** All eight eligible QS cases preserved full width and tied on SWAPs and depth at each level. All seven measured cases passed exact readout at both levels. Native SR completed three of six cohort runs and three additional controls. Bell exceeded native placement resources, and BV14 and graph state hit the wide-barrier limit.
8. **Validity limits.** Single seed and fixed engineering cohort. The measurement-only input was explicitly rejected and the unmeasured control has unverified quantum output. The full suite reproduced the same 16 legacy ASTER `c_if` failures as main. No public reproducibility claim while access to the pinned CaQR revision is restricted.
9. **Conclusion.** GO for model-free QS integration on the supported domain. NO-GO for SR as a complete matched comparator. Use supported SR outputs as separate native diagnostics.
10. **Evidence.** [Level 2](caqr-pilot/qs-opt2.json), [level 3](caqr-pilot/qs-opt3.json), [native SR](caqr-pilot/native-sr.json), [regressions](caqr-pilot/regressions.json), [integration report](../docs/CAQR_INTEGRATION.md).
11. **Follow-up.** Resolve upstream licensing before sharing the external reference. Establish a wider controlled evaluation under DEC-008 and DEC-012 before drawing performance conclusions.

---

<a id="exp-038"></a>

### EXP-038 — Modern DQCC MRV fixed-width integration

**Status:** Artifact-backed integration pilot.

1. **Objective:** Verify standalone DQCC's deterministic default MRV selection and its use as the initial plan in ASTER's fixed-width evaluator.
2. **Date:** 2026-12-31.
3. **Git provenance:** ASTER runner and adapter `cea776ad0c4b79b64c1a10912b58efdcc65ad225` on base `4987cf1`. DQCC `88e39cf39ec6169fdacebb38faf076c9166209a0`, reproduced from a clean GitHub checkout. The reports retain hashes for each circuit and the DQCC configuration.
4. **Environment:** One CPython 3.12.10 environment with Qiskit 2.6.3 and pinned DQCC, QASM3 and ASTER dependencies. [Dependency lock](../requirements-dqcc-pilot.txt)
5. **Benchmarks and seeds:** Six EXP-035/036 cases, four EXP-037 controls and two ingress rejection probes. Search seed 2026 and routing seed 200. The DQCC selection uses deterministic root and terminal MRV.
6. **Methodology:** Capture the reference's selected edges before native construction. Independently validate coverage and dependencies, then evaluate the exact same initial plan and its ASTER repair at levels 2 and 3 on identical per-case line budgets. Report native readout, common readout and quantum output marginals separately.
7. **Results:** Nine paired cases per level preserved both reuse widths and passed all applicable semantic checks. Three cases were unsupported, including a native-only measurement reuse plan with passing readout. Every SWAP count tied. Graph-state proposal depth improved 18 → 14 at width 5 in both runs. The SWAP guard kept all initial plans. All seven historical native fixtures matched the adapter, including the diamond width of 5 against the paper's optimum of 4.
8. **Limits:** One topology and matched seed on a fixed pilot. Quantum evidence covers the unmeasured output marginal from the zero state. EXP-019/024/025 aggregate claims remain pending raw data recovery. The 16 pre-existing Qiskit 2.6.3 `c_if` regression failures are outside the model-free path.
9. **Conclusion:** GO for the supported model-free integration. NO-GO for a routing-gain claim from this pilot.
10. **Evidence:** [Level 2](dqcc-pilot-opt2.json), [level 3](dqcc-pilot-opt3.json), [reference fixtures](dqcc-mrv-reference.json), [integration report and commands](../docs/DQCC_INTEGRATION.md).
11. **Follow-up:** Use the frozen cohort and equal-budget rules in DEC-008 and DEC-012 for any population-level comparison. [DEC-021](../docs/RESEARCH_DECISIONS.md#dec-021--dqcc-mrv-integration)

---

<a id="exp-039"></a>

### EXP-039 — Consolidated modern generator verification

**Status** Artifact-backed replay of EXP-036, EXP-037, and EXP-038 under one environment. The earlier reports and decisions keep their original IDs and inputs.

1. **Objective** Verify that merging the local QS-CaQR and DQCC/MRV integrations preserves QR-Map and the matched model-free evaluator. Determine the status of the adapted DeCross generator.
2. **Date** 2026-12-31.
3. **Git provenance** Consolidation code `37690b237f89dd9d2f112480a9f9dee47979c503`, based on `4987cf19c32b3e7b76b0c78755c33e6fa8b15949`. The audit stores the external pins and both merged feature tips. DeCross was replayed separately from `c36888a3398a68bdd0eceb342ad3e38bf005acc0`.
4. **Environment** One Windows x64 CPython 3.12.10 and Qiskit 2.6.3 environment, with no GidNET, community plugin installation, or legacy Terra package. Both native worker paths and the QR-Map CLI used the shared interpreter. [Lock](../requirements-dqcc-pilot.txt)
5. **Benchmarks and seeds** The original fixed cohorts and controls, search seed 2026 and route seed 200. Native runs use the settings of their original reports. Levels 2 and 3 were replayed independently.
6. **Methodology** Replay all three pilots, native SR and the DQCC fixtures. Compare complete case records and protocol fields with historical evidence after excluding timings and the two listed QR-Map provenance differences. Compare full pytest failure IDs with clean main under the shared dependency set. Independently replay the historical DeCross tests and default export.
7. **Results** Historical outcomes reproduced. The three generator-specific groups passed all 66 tests. Consolidation reported 233 passes, 16 failures and one skip. Main reported 201 passes, the same 16 failures and one skip. DeCross passed 49 focused tests and routed its default probe using its branch's own evaluator.
8. **Limits** The 16 failures affect legacy conditional lowering and its reset-lowered feature callers. The pilot evidence remains single-seed with the original unsupported, unverified, failed and zero-gain rows. DeCross's historical route metrics and support contract differ from the common pilot.
9. **Conclusion** GO for local model-free use of the three supported adapters. NO-GO for modern reset-lowered Ridge features, DeCross common registration on this evidence, and broad gain claims.
10. **Evidence** [Verification record](modern-reuse-generators-validation.json), [setup and replay](../docs/MODERN_REUSE_GENERATORS.md), [decision](../docs/RESEARCH_DECISIONS.md#dec-022--consolidated-modern-generator-scope).
11. **Follow-up** Keep the reset-lowering migration and any DeCross qualification separate from the frozen replay. DEC-008 and DEC-012 govern a wider gain comparison.

---

<a id="exp-040"></a>

### EXP-040 — Adapted DeCross common registry admission

**Status** Verified model-free integration for the supported static domain.

1. **Objective** Qualify the existing DeCross adaptation as a common ASTER plan generator without changing the generator or repair algorithm.
2. **Date** 2026-12-31.
3. **Git provenance** ASTER `0de67bd7812c4db0cb6c6f4d2eabdb53aecfbc6a` on consolidation `1d19f72`. T-04 `c36888a3398a68bdd0eceb342ad3e38bf005acc0`, upstream community pass `57231666d8870083ef41bc341e8d5fd708d2cded`, and byte-identical adaptation wheel `0.0.2+aster.1`.
4. **Environment** Shared CPython 3.12.10 and Qiskit 2.6.3. `pip check` passed. No GidNET or legacy Terra dependency. [Shared lock](../requirements-modern-reuse-generators.txt)
5. **Benchmarks and seeds** All twelve EXP-038 rows with no filtering on results. DeCross default mode. ASTER search seed 2026, matched routing seed 200, optimization levels 2 and 3 run independently.
6. **Methodology** Capture native ordered slot chains, check logical coverage, measured predecessors and acyclicity, and evaluate both plans at the native full width. Compare exact all-zero-input classical readout before and after routing and on the native circuit. Replay both levels independently and compare the non-timing fields.
7. **Results** Six eligible cases preserved width and passed all readout checks at both levels. Six unsupported cases remain in both reports. Five routing comparisons tied and graph state improved from 2 to 1 SWAP and from depth 18 to 14 at width 5. All 49 historical tests, 12 new adapter tests and 66 existing generator regressions passed. The full suite reproduced the same 16 legacy `c_if` failure IDs.
8. **Limits** DeCross requires normalized static inputs with all declared wires gate-active and measured once. The audit covers ideal classical readout on a fixed single-seed cohort, with no unmeasured-output or general gain claim. Barriers are dropped from the adapted pass output.
9. **Conclusion** GO for supported model-free registry use. Preserve the explicit coverage restrictions in capacity analysis. The decision does not depend on the observed graph-state improvement.
10. **Evidence** [Level 2](decross-pilot-opt2.json), [level 3](decross-pilot-opt3.json), [replay and regression evidence](decross-validation.json), [integration and commands](../docs/DECROSS_INTEGRATION.md).
11. **Follow-up** Keep separate qualification for wider and partially measured workloads. DEC-008 and DEC-012 continue to govern population-level repair comparisons.

---

<a id="exp-041"></a>

### EXP-041 — Final modern reuse-generator readiness audit

**Status** Verified. GO for the supported model-free scope and T-05 start. The merge awaits approval.

1. **Objective** Verify four-generator coexistence, consolidate support and reproducibility evidence, and audit licensing and release scope.
2. **Date** 2027-01-01.
3. **Git provenance** ASTER `cb6bea07823d468747e9c1d259603bfe8d7911b5` on `feat/modern-decross-integration`, descended from `origin/main` at `4987cf19c32b3e7b76b0c78755c33e6fa8b15949`. The source pins and wheel digest are in the readiness matrix.
4. **Environment** Shared Windows x64 CPython 3.12.10 and Qiskit 2.6.3. All 31 applicable base-lock entries and the installed DeCross wheel matched. `pip check` passed. GidNET and legacy Terra were absent.
5. **Benchmarks and seeds** One four-wire, two-pair coexistence fixture with permuted readout, a two-site line at width 2, routing seed 200 and optimization level 2. The predetermined pilot cohorts and both optimization levels are recorded in EXP-036 through EXP-040.
6. **Methodology** Generate, validate, materialize and route all four live plans in the shared environment, comparing ideal exact classical readout. Verify archived pilot and lock hashes, regression IDs, registry coverage and the CaQR source boundary.
7. **Results** All four live plans preserved width 2 with maximum readout TVD `1.67e-16`. EXP-040 recorded 245 passes, 16 existing `c_if` failures and one optional peer skip. The audited branch contains no upstream CaQR implementation files.
8. **Limits** One live fixture checks coexistence. The prior pilots bound coverage and semantic claims and were carried forward. Native SR has a conditional matched-budget role. GidNET remains historical. T-05B must freeze the routing metric contract before confirmatory comparisons.
9. **Conclusion** GO for supported model-free integration and T-05 eligibility and fixed-width capacity work. NO-GO for modern Ridge and reset-lowered features while the 16 failures remain.
10. **Evidence** [Readiness report and matrix](../docs/MODERN_REUSE_READINESS.md), [EXP-039 verification record](modern-reuse-generators-validation.json), [EXP-040 verification record](decross-validation.json), [DEC-024](../docs/RESEARCH_DECISIONS.md#dec-024--modern-generator-readiness-and-t-05-scope).
11. **Follow-up** Retain the complete eligibility funnel and freeze the common comparison scope, family splits, routing metrics and equal-cost protocol under DEC-024 before confirmatory analysis.

## Recovery and review queue (open)

| Priority | Missing / conflicting evidence | Suggested owner | Required resolution |
|---|---|---|---|
| Critical | EXP-010/011 exact run SHA, dependencies, full cost table, row counts, oracle analysis script and 179-source full-space recomputation | Atena + Mohammad | Recompute full-space metrics; audit missing/failed/duplicate rows, objective formulas, seed used for winner selection, validity & width. |
| Critical | EXP-006 prior 25 failures vs reported 25 semantic passes | Mohammad | Retrieve patched sandbox and reduced-exact cases/logs; explain failure and corrected subset; no claim until resolved. |
| High | EXP-007 Qiskit 0.46.0 manifest vs report 0.45.3 | Atena | Confirm pinned environment and distinguish 4A, 4C-1 and other run versions. |
| High | EXP-019/024/025 old DQCC/CaQR raw runs, External5 ZIPs, exact versions and checkpoints; missing historical paired timings | Mohammad + Atena | Recover original output dirs, manifests, seeds and code revisions; mark unreportable if unavailable. |
| High | EXP-027 final opt-in predecessor rule versus T-03B completion wording | Mohammad + Atena | Validate source/checker/materializer/output contract, decide and document policy before screening. |
| High | EXP-031 local receipts/artifacts, 3 include ambiguities and 6 AE exports | Atena | Retain held rows, restore evidence with hashes, verify if reopened. |
| High | T-05B/T-06 thresholds and G_w protocol; no quantitative modern evidence yet | Both | Approve before observing outcomes; record decisions, negative results, and amendments. |
| Medium | Legacy raw data deletion from main (commit 441e868feabc662ce488023d40f872e77ef25298) | Atena | Preserve immutable archive using old tree and local raw files; hash and index all run receipts, do not restore huge outputs to main by default. |
| Medium | Early dates/commits, old source split, per-experiment versions, coverage of preliminary/diagnostic variants | Both | Fill unknown fields from run logs; add distinct IDs where needed. |

**T-00A validation scope:** record structure, source path existence and selected numerical summary reconciliation only; no new quantum experiments, no blanket verification of historical claims. Maintainers should review this registry before treating it as definitive.
