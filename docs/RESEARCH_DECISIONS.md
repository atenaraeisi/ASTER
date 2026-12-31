# ASTER Research Decisions

**Task:** T-00A · **Initialized:** 2026-12-28 · **Maintainers:** Atena Raeisi and Mohammad BaniAhmadi · **Review:** pending both maintainers.

Companion: [Experiment Registry](../reports/EXPERIMENT_REGISTRY.md). This is an append-only decision ledger, not proof that hypotheses are true. "Accepted direction" means an agreed research direction stated in the December project discussions or implemented task; "Proposed" means a specific operational rule requiring team approval; "Conditional" means no work proceeds until its gate is met. Do not silently rewrite past decisions after seeing results. Record a dated superseding DEC ID, rationale, evidence, sign-off by both owners, and impact on the experimental protocol. No results of future experiments are asserted here.

## Decision index

| ID | Topic | Status |
|---|---|---|
| DEC-001 | Fixed-width problem and scope | Accepted direction |
| DEC-002 | Correctness and output semantics | Accepted direction; contract reconciliation open |
| DEC-003 | Reuse generator / repair separation | Accepted direction |
| DEC-004 | Historical V1 and model retirement | Accepted direction |
| DEC-005 | Materializer and search cost | Accepted direction |
| DEC-006 | Benchmark construction and split | Accepted direction |
| DEC-007 | Static QASM scope and representation | Accepted direction |
| DEC-008 | Modern toolchain and routing metric contract | Accepted direction; detailed protocol pending |
| DEC-009 | External reuse algorithms | Accepted direction; selection conditional |
| DEC-010 | Fixed-width solution-space graph | Accepted research direction; operational definitions proposed |
| DEC-011 | Research scope, 2–3 week validation and one paper | Accepted direction |
| DEC-012 | Equal-cost experimental design | Accepted direction; thresholds pending |
| DEC-013 | Phase 1 Go/No-Go (T-06) | Conditional, not yet decided |
| DEC-014 | Core mechanism selection (T-12) | Conditional, not yet decided |
| DEC-015 | Optional components / oracle | Conditional |
| DEC-016 | Final freeze, robustness and claims | Accepted direction |
| DEC-017 | Data stewardship and registry sign-off | Accepted direction; review open |
| DEC-018 | QR-Map initial plans and native placement | Implemented for the exploratory pilot |
| DEC-019 | QR-Map modern integration audit | Verified for model-free evaluation |
| DEC-020 | Modern CaQR ingress and native SR comparison | Verified for QS ingress, conditional native SR |
| DEC-021 | DQCC MRV integration | Verified for supported model-free evaluation |
| DEC-022 | Consolidated modern generator scope | Verified three-generator consolidation |
| DEC-023 | DeCross common registry admission | Verified for supported static inputs |
| DEC-024 | Modern generator readiness and T-05 scope | Model-free GO, merge approval pending |

## DEC-001 — Fixed-width post-generation repair, not width optimization
- **Date / status:** Historical project scope; reaffirmed December 2026. Accepted direction.
- **Decision:** Given static source circuit C and a valid initial reuse plan R0, study changes to reuse chains at the same active width w(R0) = n_active − |R0| (valid directed path cover). The goal is lower measured routing cost (separate SWAP and routed-depth objectives), subject to semantic contract and width. A repair is not required on every input. An identity/no-repair output is legal if original is feasible.
- **Why / evidence:** EXP-001, 007, 010–012 show legacy fixed-width variation and finite solution spaces. EXP-024 shows weak practical baseline advantage. Variable-width tradeoffs would introduce a different optimization problem.
- **Alternatives:** Joint qubit-count/routing optimization, hardware-aware reuse from scratch, pure rerouting. Keep the latter two as comparators where feasible at matching target width; do not claim replacing them.
- **Assumptions / risk:** Fixed active width does not imply matching physical qubits touched; exact output equivalence depends on defined observable contract. The effect may disappear on modern routing.
- **Go/No-Go / revisit:** If modern headroom and equal-cost advantage cannot be demonstrated (DEC-013/014), reframe or stop repair development; do not quietly change width. RQ3 (variable-width tradeoff) out of current scope.

## DEC-002 — Explicit validity and semantic output contract
- **Date / status:** T-02, 2026-12-16–26; accepted direction, policy reconciliation open.
- **Decision:** Enforce one successor/predecessor per logical wire, unique coverage, no dependency/reuse DAG cycles, exact target width and correct scheduled measurement/reset/bit mapping. Validate before scoring and before final route. Require exact ideal classical output comparison on feasible small tests, negative controls and documented bounded evidence for larger inputs; report not-run/unverified distinctly.
- **Why / evidence:** EXP-005, 006, 019, 027. Legacy semantic summaries conflict with narrative; T-02 positive exact tests and negative controls are scoped to classical readout.
- **Alternatives:** Mandatory terminal measure for every reused predecessor vs opt-in strict policy. Final T-02 defaults `require_terminal_measurement=False` in both checker and materializer because 49 otherwise-valid CaQR plans were rejected. T-03B completion prose says predecessor must be terminally measured; reconcile with actual implementation and protocol rather than declaring both consistent.
- **Assumptions / risk:** Reset after a wire's final use can preserve other measured outputs; it cannot preserve arbitrary quantum output states of discarded wires. Measurement-free circuits require an explicit observable/readout definition (do not claim a vacuous empty classical distribution proves full equivalence). A static QASM3 source may produce a dynamic reset-containing materialized circuit.
- **Go/No-Go / revisit:** No semantic/width/validity violation accepted; quarantine failures and unverified cases, define inclusion evidence before T-05. Rerun entanglement, reset-lowering and mapping regressions in modern environment. Resolve policy mismatch; both maintainers approve.

## DEC-003 — Generator-neutral interface and separate provenance
- **Date / status:** December 2026, T-04 redesign; accepted direction.
- **Decision:** Use external CaQR, DQCC, GidNET and qualified newer algorithms to generate initial R0; consume neutral Original Circuit + Reuse Plan + metadata (source/representation hashes, active width, generator version/configuration/seed, validity status). Materialize/route via a common ASTER evaluator; lock separate reference environment if required, compare legacy and updated adapters on agreed cohorts.
- **Why / evidence:** EXP-019, 020, 024, 025, 027. Generator-specific depth metrics and version drift threaten comparability; unresolved external caqr_hook 3/9 discrepancy not treated as fixed.
- **Alternatives:** Modify generator objective, embed ASTER in each generator, or compare separately using heterogeneous metrics; rejected as default for isolating repair effects.
- **Assumptions / risk:** Can recover faithful initial plans and preserve semantics; heterogeneous widths require per-generator paired comparisons, not direct pooling.
- **Go/No-Go / revisit:** Accept a generator only upon auditable version, supported input, validity/width, semantics and successful common materialization; document exclusions. If generator cannot meet contract do not force integration.

## DEC-004 — Retire V1 as a candidate, preserve as historical evidence
- **Date / status:** December redesign; accepted direction.
- **Decision:** Preserve v1-baseline tag, prior experiments, checkpoints and negatives. Disable old Ridge checkpoints in modern ASTER; do not call historical results the new method. Prior one-step Ridge, topology-blind structural and random beam are historical controls; a true random comparator must not secretly use Ridge ranking.
- **Why / evidence:** EXP-013, 016–018, 020–025. V1 reported weak Best-of-2 advantage and ~3.8× cost; models not proven feature/compiler-parity, training independence or hardware transfer. EXP-012 topology dependence motivates a hypothesis, not proof that missing topology caused all failures.
- **Alternatives:** Mix old SWAP and newer depth checkpoints, tune ML further, or claim guarded positives. Rejected absent controlled evidence.
- **Assumptions / risk:** Better routing feedback or analytical score might capture headroom, but headroom is separate from attainable gain. Old model failures may depend on data, ranking/gate, or search.
- **Go/No-Go / revisit:** P-06 only conditional after T-10 pre-registered residual/regret signal and T-12 value; retrain modern labels, no old weights.

## DEC-005 — Shared materializer, avoid inner-loop compilation
- **Date / status:** T-01/T-02 December 2026; accepted direction.
- **Decision:** One StaticPlanMaterializer and reset lowering for applicable legacy norm_depth; native reset for executable schedule. Avoid repeated costly materialization within candidate generation/scoring when possible; invoke on chosen verified shortlist, account for every invocation and initial route. Optimize early filtering, not correctness.
- **Why / evidence:** EXP-026: 58.9–78.9% of six profile timings in materialization, gcm_h6 ~22.59s total; validity ~19.9% on that case; illegal boundaries reported 36.4–75.3%. No stale deletion bug found in inspected path (not a general proof). EXP-027 shared reset fix.
- **Alternatives:** Increasing beam budget or caching without evidence. Rejected until profiling supports improvement; never reuse stale reachability after edge deletion.
- **Assumptions / risk:** Features computed without compilation may lose signal; new router and compiler may have different bottlenecks.
- **Go/No-Go / revisit:** Exact parity tests and modern time profiles required; reject optimizations introducing validity mismatch; report runtime vs original and equal-budget quality.

## DEC-006 — Representative dataset and fixed family split
- **Date / status:** T-03 and T-03B Dec 21–28; accepted direction.
- **Decision:** Keep raw candidates and manifest with SHA-256, source, family, declared and active width, QASM format, normalization and evidence status; preserve excluded duplicates/failures. T-05 screen all eligible, log every stage, lock family-disjoint TRAIN/VALIDATION/FINAL TEST and duplicate groups (raw/canonical hashes plus plausible semantic/family equivalence) before routing quality or ASTER gains. All benchmark exclusions justified prospectively, never by gain.
- **Why / evidence:** EXP-021–025 coverage low and exploratory; EXP-029–032 T-03B 250 total/121 eligible primary (10–40q), not repairable; legacy CaQR has duplicate groups.
- **Alternatives:** Use only positive-SWAP External5, known high-gain cases, or select based on final test performance. Rejected. Historical split not automatically new split.
- **Assumptions / risk:** Target 40–60 repairable circuits is a planning goal, not guaranteed threshold; may be smaller after valid reuse/neighbor checks. Do not inflate count by multiple seeds, same-family variants or overlapping cohorts.
- **Go/No-Go / revisit:** T-05 publish funnel by generator/source/family/width, including no reuse, width=1, invalid/no-neighbor-found/proven-none, zero baseline, unsupported/failures. Decide sufficiency and power before pilot. If too few, widen sources by objective criteria or narrow claims, not cherry-pick.

## DEC-007 — Supported static QASM2/QASM3 and canonical representation
- **Date / status:** T-03B merged Dec 28; accepted direction.
- **Decision:** Unified loader for supported static QASM2 and QASM3; keep parsed raw identity, adopt aster-static-v1 normalized artifact for reproducible features/interchange, explicit supported gates/parameters, bound expansion and validate normalization. Dynamic QASM3 input (reset/conditions/control flow, mutable classical state, calibration, mid-wire measurements) out of scope; materialized output may have reset. Do not require lossy QASM2 conversion for QASM3.
- **Why / evidence:** EXP-028–032: representation changes 2Q interaction features even at equal width, provenance held 3 ambiguous includes and 6 phase-sensitive AE exports; 121 primary candidates eligible, not proof of repair.
- **Alternatives:** Raw composite-only, expand everything unbounded, convert all QASM3 to QASM2, general dynamic compiler. Rejected or retained only as exploratory diagnostics.
- **Assumptions / risk:** Canonical decomposition changes DAG/interaction definition and possibly generator score; hash uniqueness not equivalence. QASM3 semantic probes insufficient alone. DQCC/GidNET external checks deferred.
- **Go/No-Go / revisit:** Freeze representation policy and hash before paired experiments; reopen held cases only with verified provenance and adequate evidence, same normalization across comparators. Resolve terminal measurement policy via DEC-002.

## DEC-008 — Modern Qiskit and controlled routing metrics
- **Date / status:** Dec 25–27 roadmap T-04C/E and T-05B; accepted direction; implementation not yet established.
- **Decision:** Pin a stable modern Qiskit version and dependencies only after compatibility inspection; rerun regression/semantic suite. Evaluate modern SABRE/LightSABRE behavior at optimization levels 2 and 3 with identical routing/layout settings per comparison. Capture inserted SWAP count before translation (and exactly define routing pass boundary), final native two-qubit gate count, routed depth, allowed physical set and distinct touched physical IDs, reset/measurement counts and runtime. Reject physical overflow or unauthorized ancillas rather than count as valid. Document topology, basis, coupling direction, layout seeds/configuration and device size.
- **Why / evidence:** EXP-007, 010–012 old routing; better modern routing may shrink headroom. EXP-027 .c_if legacy contract needs migration. Logical width alone does not constrain physical placement.
- **Alternatives:** Stay on Qiskit 0.45.3 for all results or count SWAP only after translation; neither answers modern hypothesis. Retain legacy as reproducibility control.
- **Assumptions / risk:** Opt-level changes may alter circuit, depth, measurement or metric definition; SWAP/depth are not direct fidelity. Compare same width/topology/metric stage; count all physical wires including ancillas touched by routing.
- **Go/No-Go / revisit:** T-04E unit tests must demonstrate inserted SWAP counting, physical set and output correctness. Select primary opt-level and secondary before outcomes at T-05B; no modern gain claim until then.

## DEC-009 — Audit/update old generators; add newer one only if qualified
- **Date / status:** Dec 25–27, T-04A/B1/B2/D; accepted direction, selection pending.
- **Decision:** Survey current reusable algorithms with code, reproducible versions/license, static QASM compatibility, fixed-width plan extraction and semantic fit; isolate/update legacy CaQR/DQCC (and inspect GidNET where available) with minimal documented changes; evaluate at least one modern algorithm if qualified. Record reference and adapted versions separately. Include hardware-aware generator modes if feasible to test whether post-processing remains useful.
- **Why / evidence:** EXP-019, 025, 032, legacy version mismatch and incomplete adapters; modern compatibility is a scientific control, not novelty on its own.
- **Alternatives:** Force all old generators to newest Qiskit, add arbitrary method, or only use favorable generator. Rejected.
- **Assumptions / risk:** Public implementation/version availability, a valid neutral extraction and equal-width configuration may be limited. No claim any specific candidate supports QASM3 without audit.
- **Go/No-Go / revisit:** T-04A/D qualification log; if no candidate qualifies, record reasoned No-Go, do not add invalid method to satisfy a quota. Compare regeneration/hardware-aware generation time fairly where compatible.

## DEC-010 — Fixed-width solution-space graph G_w
- **Date / status:** Dec 27 accepted addition; formal operational details below proposed for approval.
- **Decision:** For each fixed circuit C and target active width w, define V_w as all valid canonical chain plans under the declared static feasibility contract (not only previously sampled plans). Define directed edges R→S if one legal application of the specified operator with stated parameterization maps R to S at width w; canonicalize signatures and remove self/duplicate edges for graph counts. Record operator labels; use undirected connectivity only if symmetry is verified or explicitly analyze weak vs strong components.
- **Why / evidence:** EXP-010 counts 6,255 plans across 15 circuits, but all-valid plan enumeration is not a proof of operator connectivity. EXP-011 shows count coverage vs physical opportunity differ; EXP-024 observed n_scored=0 is not proof of no neighbors.
- **Alternatives:** Assume suffix swap/chain transfer are ergodic, use exchange distance as graph distance, count only random samples. Rejected. For large V_w use explicitly bounded/sampled analysis with no exact completeness claim.
- **Assumptions / risk:** Canonical representation, allowed matrix, legal predecessor policy and validation must be fixed. Graph size can explode; prior enumeration imbalance and old router not representative. Distinguish d_exchange=|R\S| from minimum number of operator edges.
- **Operational plan (proposed):** On preselected tiny TRAIN set, enumerate V_w independently as exact size-K allowed matchings+global cycle checks, compare complete neighbor sets against independent reference; analyze |V|, |E|, per-operator degree and zero-degree rate, strongly/weakly connected components, reachable fraction from each R0, shortest path/diameter only when defined, cost landscape/local minima under paired modern route labels, and best reachable vs best all-valid cost. Mark exactness and limits for each row; at larger sizes report bounded search lower bound/unknown, not no-neighbor proof.
- **Go/No-Go / revisit:** Zero neighbor-set disagreements on exact small test domain required (proposed integrity criterion); if graph shows many isolated starts or unreachable opportunity, redesign operators or narrow target; if ample reachable headroom but poor selection, prioritize scorer/feedback rather than blind extra operators. Do before committing P-03 design. No claim of global optimality over unrestricted mapping/routing.

## DEC-011 — Current research direction: validate first, then a single coherent paper
- **Date / status:** Dec 27 discussion, Mohammad accepted joint ChatGPT/Gemini synthesis; team review pending.
- **Decision:** First 2–3 weeks are a bounded foundational validation, not a commitment to defending ASTER V1 or to a full purely descriptive study. Audit legacy data, finish modernization and benchmark screening, test modern fixed-width headroom and topology effects, analyze G_w and equal-budget feasibility. Target one paper combining characterization/motivation and an evidence-led practical algorithm only if the gate passes. A focused negative-result/empirical paper is a fallback if modern headroom or practical superiority fails, not a promised publication. Do not split into two papers or expand to eight independent studies.
- **Why / evidence:** EXP-010–012 show promising legacy opportunity (8.18% discovery-selected held-out SWAP estimate / 9.39% optimistic oracle, not algorithm gain); EXP-013–018/024 show V1 not convincingly superior; modern conditions could remove opportunity.
- **Research questions retained:** RQ1 same-width physical variation, RQ2 modern potential/oracle, RQ4 topology sensitivity (compact, not novelty alone), RQ6 valid-space and operator topology, RQ7 only topology-aware/feedback predictability, RQ8 fair strategies under equal time. RQ5 seed variance becomes evaluation hygiene; RQ3 width-cost tradeoff excluded.
- **Alternatives:** Blind algorithm-first development, indefinite landscape-only study, two-paper strategy. All rejected on evidence/scope grounds.
- **Assumptions / risk:** Need viable meaningful headroom and competitive runtime; no novelty or venue acceptance asserted. Literature survey still required (hardware-aware reuse/mapping, recent reuse, baseline and fixed-width landscape).
- **Go/No-Go / revisit:** T-06 planned 2027-01-12, decision review proposed 2027-01-15 (not an executed gate). Outcome depends on DEC-013; if negative, stop speculative development and reassess claim, scope and paper viability.

## DEC-012 — Fair baseline, statistics and seed policy
- **Date / status:** Dec 25/27 roadmap; accepted direction; T-05B freeze pending.
- **Decision:** Original (one route), Original Best-of-2 and Best-of-k rerouting within equal end-to-end wall-clock, true random repair under matched duration, generator restart/regeneration (matched width; if unavailable record reason), and hardware-aware reuse generator when eligible. Include layout/route feedback, generator cost attributable to chosen configuration, search, feature extraction, materialization, candidate routing, guard and fallback in timing; initial common R0 cost reported separately and full pipeline comparison also shown. Match hardware resources/parallelism, cache/warmup and time cutoff. Match paired seed sets independent search and routing seeds; choose using discovery only and fresh independent test seeds for frozen selected plan.
- **Why / evidence:** EXP-003, 007, 013, 018, 021–025 guard/selection bias, unequal budgets and baseline weakness. A rerouting mean from stored seeds is not same as measured time budget.
- **Alternatives:** Equal candidate count alone, only Original, compare guard-selected result against a single seed, or treat reroute k selected using evaluation seeds as held-out. Rejected. Report equal candidate count/calls as supplemental diagnostics.
- **Metrics:** Paired absolute ΔSWAP and Δdepth, median/IQR and mean, W/T/L, family/circuit aggregation, native 2Q, touched width, elapsed time, success/coverage and failure reasons; percentage gains only if baseline >0; report denominators. Pre-guard/post-guard and frozen plan unguarded fresh-seed performance separately. Propose paired family-aware bootstrap CIs, paired Wilcoxon where assumptions/independence reasonable, paired effect sizes and multiplicity correction; avoid treating correlated plan-seed rows as independent. Freeze primary objective, topology/opt-level, effect-size thresholds and confidence policy.
- **Assumptions / risk:** Time measurement noise, differing workloads, seed dependence, nonnegative guard does not show expected advantage. SWAP or depth ≠ fidelity; no fidelity claim absent dedicated noise/duration evidence.
- **Go/No-Go / revisit:** T-05B (deadline 2027-01-08 per roadmap) must pre-register exact numerical thresholds for DEC-013/014 and P-06, budget, 20 seed IDs for T-06, split, failure and time accounting **before** pilot results. No threshold retrofitting.

## DEC-013 — Phase 1 gate: modern opportunity and feasibility (T-06)
- **Date / status:** Proposed decision date 2027-01-15; T-06 deliverable due 2027-01-12. Pending, no Go yet.
- **Decision:** Only proceed to P-01/P-02/P-03 substantive development if focused modern validation supports nontrivial reachable opportunity and feasible evaluation under matched compute.
- **Prerequisites:** T-04C/E correctness and reproducible router, T-05B frozen protocol, T-05 locked family cohort/funnel, historical audit incl. 7B, complete-neighbor checks and G_w characterization. Use fixed preselected small oracle subset and representative TRAIN cohort with opt=2/3 and 20 predeclared seeds. Modern rerouting and regeneration baseline quality-time curves; compare same-width multiple plans. Time-box larger exact enumeration and 7B re-routing: use a predeclared subset if full rerun infeasible, disclose limited inference; do not claim complete modern oracle under sampled/partial routing.
- **GO if all:** integrity checks pass in declared domain, sufficient repair-enabled coverage across independent families, nontrivial modern held-out same-width variation/headroom beyond seed noise and strong rerouting controls under predeclared practically meaningful effect, reachable opportunity or justified operator redesign, acceptable runtime/scalability and reproducible artifacts. Quantitative acceptance thresholds, minimum sample/family count, allowed failure fraction, minimum paired effect/CI, wall-clock cap and oracle/regeneration budget remain **TBD and require both owners before outcomes**. Historical 5% threshold or 8–9% headroom are not adopted by default.
- **NO-GO / inconclusive:** correctness or width failure → block and fix; small/unstable opportunity, no advantage over rerouting/regeneration headroom, infeasible coverage/runtime → revise hypothesis or adopt focused negative-result characterization. Insufficient data → inconclusive and bounded follow-up, not GO. Document observed metrics, thresholds, missingness and signed reasoning in new DEC entry.
- **Assumptions / risk:** Oracle headroom is necessary evidence of opportunity but not sufficient for practical competitiveness. Do not require already-built P-01/P-02 to pass before testing them.
- **Owners:** Mohammad leads T-06/T-05B, Atena T-05 and jointly audits graph/historical data. Both approve gate.

## DEC-014 — Phase 2 core gate (T-12)
- **Date / status:** Roadmap T-12 target 2027-01-28; conditional, pending DEC-013.
- **Decision:** P-01 routing feedback attributes initial route/layout SWAP costs to interactions/reuse boundaries; update/stale feedback assumptions tested after plan change. P-02 cheap analytic topology-aware score on quotient interaction graph, temporal weights, distances/reference layout, mismatch; compare fixed pool with logical depth/true random. P-03 generate valid neighbors directly using allowed matrix and cycle constraints, validate exact-set coverage. Contrast Random Repair, Feedback Only, Topology Scoring Only, Combined with Original/Best-of-2/k and regeneration where eligible; charge total time and log all failed starts.
- **Why / evidence:** EXP-012 sensitivity and EXP-013 selection gap are motivation, not causal proof. EXP-026 cost bottleneck, EXP-010/011 count/opportunity gap.
- **Go/No-Go:** Only pass mechanisms with pre-registered meaningful paired quality/runtime benefit vs strongest feasible equal-wall-clock control, valid semantics/physical width, no hidden adverse failures and consistent family-level evidence. Explicit compare P-01, P-02, P-03 incremental value and whether combination beats best simple component. Exact effect, CI, runtime, harm and coverage thresholds TBD T-05B. If only subset passes, freeze that component; if none, revisit core or negative result; no post-hoc cherry-picked claims. Both owners approve.
- **Assumptions / risk:** Initial routing feedback can become invalid when plan changes; reference layout may bias score; topology-native features cost time; operator connectivity may be limited. Ablate each mechanism; do not add arbitrary complexity.

## DEC-015 — Conditional proposals and oracle
- **Date / status:** Dec 25–27 roadmap; conditional after core success where applicable.
- **Decision / gates:**
  - P-04 (T-13): Guided greedy/local search and beam compared under equal time; simulated annealing only if justified; Top-k charged against Best-of-k and Best-of-(k+1) including baseline. Stop if no gain.
  - P-05 (T-14): Consider constrained SWAP with no additional routed depth relative to R0; predefine per-seed vs expected constraint and retained absolute SWAP gain; joint objective only if supported. No variable-width optimization.
  - P-06 (T-10/T-16): Optional lightweight ranker only if predeclared T-05B residual-regret/rank-quality and runtime trigger holds on analytic scorer, with sufficient family-level training and fresh modern labels; compare scorer/random on identical pools and end-to-end. No old Ridge. Otherwise Skipped or Rejected.
  - P-07 (T-15): Inter-circuit memory out of core scope per latest direction; intra-search caching only if repeated work demonstrably material and time-boxed. Earlier roadmap specifies at least 30% runtime reduction without quality/correctness loss; this historical proposed threshold requires reconfirmation under latest scope before enabling. Otherwise Skipped.
  - P-08 (T-10/T-20): Candidate-pool oracle and exact all-valid/reachable oracle on pre-registered tiny circuits. Separate discovery-selected held-out estimate, optimistic same-seed oracle, reachable scope and ranking regret. For costs f (lower is better), potential=f(R0)−f(R*), captured=f(R0)−f(Rchosen), capture ratio only when potential>0; declare seed/protocol and clamp nothing silently. No optimal-router claim. Full SMT optional only if time and matched constraints; no dependency for core.
- **Why / evidence:** EXP-007/011/013/016–018/026 and historical negative results. Optional work must not delay gate or final eval.
- **Alternatives:** Add all proposals at once, train ML early, broad inter-circuit memory, full SMT solver. Rejected for scope and evidentiary reasons.
- **Assumptions / risk:** More components can increase runtime or produce overfitting. Record each activation/rejection and reason as a new decision.

## DEC-016 — Freeze and final claims
- **Date / status:** Dec 25–27 roadmap T-17–T-22; accepted direction, not yet executed.
- **Decision:** Use TRAIN only for design; validation for selection/final hyperparameters; lock v2-frozen code, dependency versions, genotype/generator adapters, representation, split, topology, seeds, width, objectives, optimization levels, budgets, guard, controls, ablations and oracle subset before final test. Evaluate all locked final cases incl. failures with family/generator breakdown, scalable runtime metrics; Heavy-Hex/Grid development, Line holdout not tuned on. Distinguish algorithm stability under independent restarts from frozen-plan stability under fresh routing seeds (20 planned for fixed-plan evaluation). Roadmap final 10–20 seeds, recent high-level discussion 20–30 fresh; exact budgets/counts remain to reconcile at T-05B/T-17.
- **Why / evidence:** EXP-014 historical family split and training-only experiments; EXP-021–024 unassigned and three seeds not independent; guard optimism; Exp 8 per-topology refit is not transfer. 
- **Alternatives:** Choose final test after inspecting performance, exclude no-change/failures, report conditional percent gains as aggregate, reuse test topology for tuning. Rejected.
- **Assumptions / risk:** Correlated families and generator differences; resource-limited experiments may be inconclusive. No guarantee of acceptance or simultaneous objectives; preserve honest limitations.
- **Go/No-Go / revisit:** No final paper claim before freeze + independent results + reproducibility audit. If a method fails, report negative findings or narrow the conclusion, never retrospectively modify criteria. Changes after holdout access require recorded protocol deviation and new untouched test data if claiming independent evaluation.

## DEC-017 — Governance and sign-off
- **Date / status:** T-00A 2026-12-28; accepted requirement, review pending.
- **Decision:** Maintain 11-field experiment registry and decision log continuously. Store large raw datasets outside main if needed with immutable versioned archive/hash and durable access instructions; keep compact reports/manifests in Git. Link source/run SHA, dependency lock, data identity, seed manifest, commands, results and failure rows. Do not silently delete old experiments or conflate summaries from different models.
- **Why / evidence:** Historical raw dirs removed at 441e868feabc662ce488023d40f872e77ef25298 (old parent recoverable); EXP-006/007/024/025 missing/conflicting artifacts. Registry currently distinguishes artifact-backed versus reported evidence, not full reproduction.
- **Alternatives:** Keep results only in chats/local ZIPs or a paper draft. Rejected as non-reproducible.
- **Assumptions / risk:** Historical artifacts may remain missing; access to raw data and exact version must be restored by owners. Never invent missing fields.
- **Go/No-Go / revisit:** Each new claim requires evidence-backed registry ID and stated limits. Both maintainers review the missing-data queue and sign decisions below. No automatic claim of completion of later tasks.

## DEC-018 — QR-Map initial plans and native placement

- **Date / status:** 2026-12-30. Implemented and exercised in EXP-035.
- **Decision:** Use the pinned standalone QR-Map CLI as an optional initial plan generator under DEC-003 and DEC-009. Retain the native slot and route metadata in the import record. Compare repair with the common ASTER materializer and router on the same initial full-width budget in both arms. Record native QR-Map separately.
- **Evidence:** Every pilot row reached routing at its initial full reuse width. Five passed exact classical readout checks. The Bernstein–Vazirani reference exceeded the audit branch limit. [EXP-035](../reports/EXPERIMENT_REGISTRY.md#exp-035)
- **Scope / revisit:** This pilot uses a single matched route seed and model-free structural search. DEC-008 and DEC-012 govern a larger controlled evaluation and any placement-aware or equal-time comparison.

## DEC-019 — QR-Map modern integration audit

- **Date / status:** 2026-12-30. EXP-036 verifies the adapter on Qiskit 2.6.3 at optimization levels 2 and 3, reported independently. The Qiskit 2.5.2 level-1 run remains the historical EXP-035 evidence.
- **Decision:** Keep the fixed cohort, structural search policy and matched common routing. Preserve the native placement only as native provenance. Keep the two optimization levels as separate evidence for the integration audit.
- **Evidence:** Every case preserved full reuse width and passed an exact classical readout comparison. The wide Bernstein–Vazirani source was audited by a terminal statevector marginal and its narrow variants by a density-matrix calculation. [EXP-036](../reports/EXPERIMENT_REGISTRY.md#exp-036)
- **Scope / revisit:** GO for model-free integration. Reset-lowered depth and Ridge features still need modern compatibility before use on Qiskit 2.6.3. Primary optimization level selection and population-level repair claims remain subject to DEC-008 and DEC-012.

## DEC-020 — Modern CaQR ingress and native SR comparison

- **Date and status** 2026-12-31. Implemented and exercised locally in EXP-037.
- **Decision** Use pinned QS-CaQR as an independent optional initial-plan generator through the common model-free evaluation path. Apply ASTER dependency and fixed-width checks to original logical IDs. Reject measurement-only and barrier-only active-set mismatches explicitly. Retain native SR as a hardware-aware comparison with its own physical trace.
- **Evidence** The eight eligible QS cases preserved width and tied at optimization levels 2 and 3. The seven measured cases passed exact classical readout at both levels. Native SR completed three of six cohort cases with exact readout and preserved its failed placement and unsupported-barrier rows. [EXP-037](../reports/EXPERIMENT_REGISTRY.md#exp-037)
- **Go/No-Go and revisit** GO for model-free QS ingress on matching active IDs. NO-GO for SR as a complete matched-budget comparator on this cohort. Native SR remains a diagnostic for supported cases. Upstream licensing and authorized access to the pinned checkout are required for wider reproducibility. ASTER's legacy reset-lowered feature failures remain tracked separately.

## DEC-021 — DQCC MRV integration

- **Date / status:** 2026-12-31. Implemented and exercised in EXP-038.
- **Decision:** Use the original default MRV from DQCC `88e39cf39ec6169fdacebb38faf076c9166209a0` in the same Python 3.12.10 and Qiskit 2.6.3 environment as ASTER. Record actual ordered edges before the native schedule and preserve wire identities and widths. Use the existing strict terminal-measurement policy for the common initial and repair arms. Retain native-only results when the selected plan touches a measurement-only wire and falls outside ASTER's gate-active plan domain.
- **Evidence:** Nine eligible rows passed the applicable exact semantic audits and preserved their fixed widths at both levels. The seven historical fixtures matched pinned native MRV. Every paired SWAP count tied. One proposal reduced depth while the SWAP guard retained the initial plan. [EXP-038](../reports/EXPERIMENT_REGISTRY.md#exp-038)
- **Scope / revisit:** GO for the supported model-free generator. NO-GO for a routing-gain claim from the pilot. Wider claims require the controlled study governed by DEC-008 and DEC-012. [Integration report](DQCC_INTEGRATION.md)

## DEC-022 — Consolidated modern generator scope

- **Date and status** 2026-12-31. Verified in EXP-039 on the merged local branch.
- **Decision** Use QR-Map, QS-CaQR, and DQCC/MRV in one pinned Python 3.12.10 and Qiskit 2.6.3 model-free stack. Retain the original experiment IDs, each adapter's semantic and licensing boundaries, and the existing physical evaluation settings. Keep native SR as a subset diagnostic under DEC-020.
- **Evidence** The original pilot outcomes reproduced at levels 2 and 3. All 66 generator tests passed. The full suite reproduced main's 16 legacy `c_if` failures. The adapted DeCross exporter and router passed 49 tests in a separate historical-branch replay. [EXP-039](../reports/EXPERIMENT_REGISTRY.md#exp-039)
- **Scope and revisit** GO for local model-free integration. NO-GO for reset-lowered Ridge in the consolidated stack, DeCross registry admission on the historical compatibility tests alone, and population-level gain claims from these pilots. Keep the compatibility fixes and the DeCross evaluator in their historical branch pending individual review. [Shared setup](MODERN_REUSE_GENERATORS.md)

## DEC-023 — DeCross common registry admission

- **Date and status** 2026-12-31. GO verified in EXP-040 for the supported static domain.
- **Decision** Admit the exact T-04 `0.0.2+aster.1` adaptation on the shared Python 3.12.10 and Qiskit 2.6.3 stack. Use the direct pass's original default and native trace with the common measured-predecessor model-free evaluator. Preserve Apache-2.0 attribution and DEC-022's restrictions on legacy Ridge and broad gain claims.
- **Evidence** The historical suite and all DeCross and existing-generator tests passed. Independent reruns at both levels preserved plans, widths and exact readout on six eligible inputs. All six unsupported rows and all ties remain in the results. [EXP-040](../reports/EXPERIMENT_REGISTRY.md#exp-040)
- **Scope and revisit** This decision resolves DEC-022's DeCross registry deferral for fully active, fully terminally measured static inputs. Keep partially measured, unmeasured, and inactive-wire workloads outside the adapter's admitted domain. Include coverage and failures in future capacity analysis. [Input contract and reproduction](DECROSS_INTEGRATION.md)

## DEC-024 — Modern generator readiness and T-05 scope

- **Date and status** 2027-01-01. GO for merging the supported model-free scope subject to approval. GO to start T-05 eligibility screening and fixed-width capacity analysis.
- **Decision** Use QR-Map, QS-CaQR, DQCC/MRV and DeCross on the shared Python 3.12.10 and Qiskit 2.6.3 stack with their recorded input and semantic contracts. Keep GidNET as historical evidence. Use SR-CaQR as a conditional native comparator where it completes at the matched budget. Preserve generator pins, the CaQR external-source boundary and DeCross attribution.
- **Evidence** At `cb6bea0` all four generators produced width-2 plans with matching exact readout through common model-free evaluation on one shared fixture. The audit verified existing pilot artifacts and the 16 legacy failure IDs. [EXP-041](../reports/EXPERIMENT_REGISTRY.md#exp-041)
- **Scope and revisit** Modern Ridge and reset-lowered features remain NO-GO until the 16 `c_if` failures are resolved. Start T-05 with explicit generator eligibility, fixed widths and semantic coverage, including unsupported inputs and failed searches. Freeze the common feasibility and observable scope, family split, routing metrics, seeds and equal-cost protocol before confirmatory comparisons. T-06 remains a separate gate. [Readiness matrix and handoff](MODERN_REUSE_READINESS.md)

## Gate review form (copy for each gate; do not fill retrospectively)

- Gate / date / decision ID / protocol commit:
- Frozen cohort and split hash; seed manifest; router and generator lock:
- Predeclared metrics, numeric thresholds, minimum coverage/family count, compute/time limit:
- Actual paired metrics and uncertainty (absolute/relative; pre/post guard; failures; width/semantics):
- Comparator and total runtime:
- Decision: GO / NO-GO / INCONCLUSIVE / BLOCKED; rationale and deviations:
- Next experiment IDs / decision superseded:
- Mohammad approval (date): pending
- Atena approval (date): pending

## Immediate sign-off and follow-up for T-00A

1. Confirm EXP-010/011 full-space recomputation, raw routes and precise 7B oracle definitions; verify modern rerun subset/budget before looking at results.
2. Resolve legacy version conflict EXP-007 and semantic conflict EXP-006.
3. Recover raw DQCC/CaQR historical comparisons, exact checkpoint and seeds; label missing evidence unreportable rather than infer.
4. Resolve terminal measurement/readout contract (DEC-002) and confirm static QASM scope; confirm approved generators after T-04A.
5. Approve latest Dec 27 direction: validation-first, G_w, one-paper scope and fallback; review dates Jan 12/15 and owner allocations.
6. Approve T-05B numeric gates before pilot; 40–60 repairable is a target, not a fabricated sample or rigid acceptance threshold.
7. Confirm optional P-06/P-07/P-08 triggers and final seed counts. No GO for Phase 2 or final evaluation has been declared.

**Maintainer approval:** Mohammad — pending; Atena — pending.
