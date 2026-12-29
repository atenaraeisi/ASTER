> **Historical snapshot.** See [the plugin follow-up](../../START_HERE.md) for the updated adapted version and results. The upstream failure below is retained for provenance.

# T-04A · Modern reuse qualification

29 December 2026 · ASTER base `51fa7ba9beeb593cd7bf33222671cbe0337146be`. Engineering checks only. No repair gain, general equivalence, hardware fidelity or novelty result.

## Decision

Use [Qiskit 2.6.3](https://pypi.org/project/qiskit/2.6.3/) for common ASTER search, validation, materialization, selection and physical evaluation. This was the latest stable package found on the audit date. Freeze it for comparable runs. Keep 0.45.3 for reference workers and historical controls. Do not mix 2.5.2, 0.45.3/opt=1 or native generator metrics into this cohort. Both environments passed dependency checks on Linux CPython 3.12.16. [Legacy](legacy.txt) and [modern](modern.txt) list tested packages. Earlier scripts retain their protocols.

Use upstream CaQR for provenance and the project QS fork for continuity. Report separately. DQCC MRV and GidNET are independent width baselines. Advance SR-CaQR as a constrained end-to-end comparator and the DeCross plugin as the first modern generator adaptation. Hold broad campaigns until input coverage, plan trace and semantic checks pass. No selection used ASTER gain.

## Reference matrix

| Method and source | Objective and hardware | Evidence and qualification |
|---|---|---|
| [CaQR paper](https://people.cs.rutgers.edu/zz124/assets/pdf/asplos23.pdf) · [ruadapt original](https://github.com/ruadapt/CaQR/tree/0b935d962bffa6e845f2b9548b768f2f558cbe18) | QS-style reuse with depth and position costs. No coupling input on this path. | Legacy main with default weights, loader and writer intercepted only. Native map completed with active singletons. README targets Qiskit 0.45. No root license found. |
| [Project CaQR-main](https://github.com/atenaraeisi/CaQR-main/tree/b44f773eac95ec69a0293a7d5428198c0fa79e21) | QS with optional target. SR integrates frontier scheduling, placement, reuse and SWAPs. | Clean QS used through existing adapter, no requested target. Earlier T-03B used local edits. SR is a project reproduction for regular circuits only, no commuting branch or calibration scoring. No root license found. |
| [DQCC](https://arxiv.org/pdf/2310.11021) · [code](https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation/tree/88e39cf39ec6169fdacebb38faf076c9166209a0) | DAG reduction, no hardware input for MRV. | Upstream uses its own Circuit. Qiskit is an ingress dependency here. Capture selected edges before index remapping. MRV default compares root and terminal variants. Random greedy needs an independent seeded arm. No root license found. |
| [GidNET](https://arxiv.org/pdf/2410.08817) · [code](https://github.com/gideonuchehara/GidNET-Qubit-Reuse-Algorithm/tree/1a578ae10aec1f1935161643e65dc08208f97a42) | Candidate matrix, randomized chain generation, width objective. | MIT. Upstream pins 0.44.1/Terra 0.25.1 and imports private classes. Tested sequence API on 0.45.3, ten iterations. No claim of native 2.x support. |
| [DeCross et al.](https://arxiv.org/pdf/2210.08039) · [community pass](https://github.com/qiskit-community/qiskit-qubit-reuse/tree/57231666d8870083ef41bc341e8d5fd708d2cded) | Causal cones, normal and dual greedy. Target argument alone does not establish hardware awareness. | Apache-2.0. Declares Qiskit >=1.0.0. Direct normal pass on 2.6.3 failed at missing Gate.condition. Temporary third-argument None in getattr in qubit_reuse_greedy.py let normal, dual and default return width 2 with matching probe readout. No vendored patch. Capture assignment history and reverse dual order before accepting plans. |
| [Optimal Qubit Reuse](https://arxiv.org/pdf/2308.00194) | Joint SMT mapping and reuse with SWAP, depth or qubit objectives. | Closest small-instance global comparator. Align reset model, graph, width and objective. A candidate-pool minimum cannot establish global optimality. |
| [QR-Map, ISCA 2025](https://yonsei.elsevierpure.com/en/publications/qr-map-a-map-based-approach-to-quantum-circuit-abstraction-for-qu/) | Dependency alignment, idle time and serialization. Reports SWAP outcomes. | Priority paper comparator. SWAP results alone do not prove coupling-aware generation. Check implementation and physical budget before comparing. |
| [MERA](https://arxiv.org/pdf/2511.10921) | Per-qubit mid-circuit measurement error, layout, routing and scheduling. | Downstream hardware-aware comparator. Requires calibration for fidelity claims. |
| [QARMA-R](https://arxiv.org/pdf/2506.09323) | Joint RL mapping and reuse for modular machines. | Different inter-core communication objective. Separate architecture study. |
| [Time-aware reuse](https://github.com/xusun0623/time-aware-qubit-reuse/tree/6e477230d967bdfeac6006e978c428a2c7aa2515) | Fixed qubit budget and completion time stated in README. | Novelty risk. README-level lead only, no verified paper linkage, license or runtime qualification. |

Search scope covered arXiv, publisher and author pages, GitHub repositories and pinned source inspection. For SMT, QR-Map, MERA and QARMA-R an authoritative runnable implementation was not verified. These rows remain literature leads. No claim of exhaustive absence. Do not redistribute unlicensed upstream sources. ASTER's narrower hypothesis is improvement of an existing valid ordered-chain plan at unchanged active width. Joint solvers can change allocation over time. Do not infer chains from final physical IDs or route an already mapped SR output a second time.

## Reproduction on Windows PowerShell

From the repository root with Python 3.12. Use fresh output filenames. For Linux substitute bin/python for Scripts/python.exe and python3.12 for py -3.12.

```powershell
py -3.12 -m venv ../aster-gen
py -3.12 -m venv ../aster-eval
$gen = (Resolve-Path ../aster-gen/Scripts/python.exe).Path
$evalPy = (Resolve-Path ../aster-eval/Scripts/python.exe).Path
& $gen -m pip install -r reports/t04a/legacy.txt -e ".[generators,test]"
& $evalPy -m pip install -r reports/t04a/modern.txt -e ".[modern,test]"
& $gen -m pip check
& $evalPy -m pip check
$env:ASTER_T03B_PEER_PYTHON = $gen
& $evalPy -m pytest -q -rs
$env:ASTER_T03B_PEER_PYTHON = $evalPy
& $gen -m pytest -q -rs
Remove-Item Env:ASTER_T03B_PEER_PYTHON
& $evalPy scripts/modern_reuse.py examples/t04a/probe.qasm examples/t04a/DQCC.json ../dqcc-run.json
```

To regenerate the four fixtures use fresh trusted checkouts. Run each worker in a new interpreter. The exporter checks HEAD and tracked changes. Keep untracked Python files out of these directories.

```powershell
git clone https://github.com/ruadapt/CaQR ../ref-caqr
git -C ../ref-caqr checkout --detach 0b935d962bffa6e845f2b9548b768f2f558cbe18
git clone https://github.com/atenaraeisi/CaQR-main ../ref-project
git -C ../ref-project checkout --detach b44f773eac95ec69a0293a7d5428198c0fa79e21
git clone https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation ../ref-dqcc
git -C ../ref-dqcc checkout --detach 88e39cf39ec6169fdacebb38faf076c9166209a0
git clone https://github.com/gideonuchehara/GidNET-Qubit-Reuse-Algorithm ../ref-gidnet
git -C ../ref-gidnet checkout --detach 1a578ae10aec1f1935161643e65dc08208f97a42
$refs = @{"CaQR"="../ref-caqr"; "QS-CaQR"="../ref-project"; "DQCC"="../ref-dqcc"; "GidNET"="../ref-gidnet"}
foreach ($name in $refs.Keys) {
  & $gen scripts/export_reference_plan.py $name $refs[$name] examples/t04a/probe.qasm "../$name.plan.json"
  if ($LASTEXITCODE) { throw "Generation failed for $name" }
  & $evalPy scripts/modern_reuse.py examples/t04a/probe.qasm "../$name.plan.json" "../$name.run.json"
  if ($LASTEXITCODE) { throw "Evaluation failed for $name" }
}
& $evalPy scripts/probe_sr_caqr.py ../ref-project 3
```

Qualified exporter subset is static flat all-active QASM2, one quantum and one classical register, ordered complete terminal readout, no barriers. DQCC bridge currently supports H/X/Y/Z/S/T/CX. Reject other inputs. Do not append measurements to make an input fit. For static QASM3 use T-03B canonical conversion and validate any new bridge before inclusion. Dynamic sources remain out of scope. Each JSON binds original QASM bytes and normalized circuit SHA-256, revision, generator seed and ordered logical IDs. Revalidate and rematerialize on import. Native outputs and QPY are unnecessary.

## Physical contract and evidence

Use the first connected sorted BFS prefix of size W on bidirectional heavy-hex distance 7 (115 sites). W is active chain count. Allow only an entirely idle trailing singleton suffix to be removed. Reject extra measured wires. Physical ID at local position i is allowed_ids[i]. Both alternatives and both optimization levels receive the same induced graph. SABRE cannot borrow other sites. Check width before layout, after routing and at output. Record touched IDs, directed edges, resets, measurements and runtime. A single BFS prefix can bias topology. Pre-register alternative subsets and primary level before gain experiments.

The modern runner uses model-free structural beam for qualification, guarded selection and Original Best-of-2 with seeds 200/201. It checks identical proposed plans across levels. Search seed defaults to 2026. A route guard can mask harm. Retain the unguarded candidate and all unchanged cases. This is a custom preset with explicit SabreLayout (20 layout and swap trials, two iterations), bypassing VF2 layout. [SABRE can route during layout](https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.transpiler.passes.SabreLayout). Expand logical SWAPs first, reject remaining pre-layout SWAPs and count explicit SWAPs immediately after routing, before translation. Final operation_counts and routed_depth refer to the optimized rz/sx/x/cx basis plus directives, reset and readout. This is a topology experiment, not a calibrated backend. Do not compare final literal swap counts across protocols.

* Linux cross-environment tests with peer interpreters enabled passed 195 modern and 179 legacy. One modern skip for absent optional T-03 raw data. Legacy skipped the same data, four QASM3 cases and twelve modern tests. Legacy emitted 35 warnings.
* Four generated exports on two independent Bell pairs reduced 4 to 2. DQCC yielded [[2,0],[3,1]], the others [[0,2],[1,3]]. All ran through the modern runner. Exact classical output TVD below 1e-10 was checked on each materialized original after routing at both levels. This does not certify arbitrary inputs. A triangle on a line forced one inserted SWAP at each level and zero final literal SWAPs.
* The separate SR compiler passed width 3 on both versions with TVD about 2.22e-16. Passing 2 instead of 3 to the SR probe reproduced a fresh-qubit allocation failure on both. Retain as infeasible for this run even though other methods find width 2. No silent width increase.
* [Strict audit](archive.csv) and [extended audit](archive_extended.csv) cover 198 archived plans per level. 160 belong to the historical roster and 38 are additional. Reserved squar5_261 and wim_266 have no archived plan. The bounded check excludes 49 files above 32768 bytes per level for runtime. This exploratory cutoff was set after starting an unrestricted run. It is unsuitable for performance inference. Of 149 exercised at each level, strict parsing plus routing passed 144. Four inputs needed additional swap, cswap or sx definitions. Explicit Qiskit LEGACY_CUSTOM_INSTRUCTIONS passed 148 including those four. This parser sensitivity check does not verify original include provenance. Simon n6 measured a sixth wire beyond active width 5 and was rejected by both. Archive success establishes parsing, validity, materialization and physical routing only. No semantic or gain inference.
* Reproduce from repository root with `python scripts/audit_t04a_archive.py` and repeat with `--legacy-instructions`. Capture stdout separately as UTF-8 CSV. Use `--max-bytes 0` for unrestricted follow-up. For publication include explicit resource limits, all failures, independent routing seeds, equal-cost regeneration controls and matched target widths.
