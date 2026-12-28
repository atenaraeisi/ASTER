# ASTER — T-03 Completion Report

**Task:** Benchmark Collection & Dataset Standardization  
**Phase:** Phase 1 — Audit & Infrastructure  
**Owner (task sheet):** Atena  
**Report date:** 2026-12-21  
**Status:** Completed for the revised, raw-data collection scope  
**Dataset version:** `results/t03_dataset_v1/`  
**Next task:** T-03B — Unified QASM Support & Circuit Normalization

## 1. Scope and methodological decision

T-03 builds a traceable collection of raw benchmark circuits from MQT Bench, QASMBench, and SupermarQ. It preserves source files, records source and family metadata, verifies raw-byte SHA-256 digests, and inventories exact byte duplicates and known collection issues without using ASTER performance to decide which circuits to include.

The original T-03 also covered forced QASM3-to-QASM2 conversion. During preliminary work, 16 MQT Bench QASM3 circuits were converted to QASM2 and all 16 passed the configured numerical statevector probe tests (zero input plus one random probe per circuit; maximum 12 qubits). These are finite numerical checks, not a proof of universal equivalence. In particular, the preliminary conversion expanded a 12-qubit Grover circuit from 60 top-level instructions to 119,445 instructions. Such expansion is a property of the chosen lowering procedure, not an inherent consequence of the QASM version alone. It can change the structure exposed to reuse and scoring algorithms.

The project therefore split the work: T-03 retains original QASM2/QASM3 files, T-03B investigates direct loading and consistent circuit normalization, and T-04 handles modern-Qiskit migration and routing evaluation. Earlier conversion results are retained as comparison evidence only; converted files are not used in the raw benchmark collection.

## 2. Collection procedure

### 2.1 MQT Bench

- Retained all 16 originally downloaded hardware-independent, optimization-level-zero QASM3 files in the local archive.
- Original families in this snapshot: GraphState, Grover, QAOA, RandomCircuit (sizes 6–12 qubits).
- Recomputed the SHA-256 digest of each raw circuit and matched it against the corresponding archive member.

### 2.2 QASMBench

- Enumerated the `small`, `medium`, and `large` directories.
- Found 252 `.qasm` files: 132 raw candidates and 120 files whose names ended in `_transpiled.qasm`.
- Excluded the 120 pre-transpilation-labelled variants from the raw candidate pool, recording them in the exclusion report. This naming rule is not a full hardware-mapping audit.
- Retained the original paths for raw circuits and supporting files, including both `qelib1.inc` files. The two include files have different byte sizes (4,090 and 2,136 bytes); the parser's include-resolution policy is intentionally deferred to T-03B.

| QASMBench category | All QASM files | Raw candidates | Excluded variants |
|---|---:|---:|---:|
| Small | 85 | 43 | 42 |
| Medium | 47 | 25 | 22 |
| Large | 120 | 64 | 56 |
| Total | 252 | 132 | 120 |

### 2.3 SupermarQ

Generated circuits using the package's official benchmark APIs in the independent `t03-supermarq-env` environment. The first exported QASM3 representation was retained; no explicit hardware routing or transpilation was applied by the project generation scripts.

| Benchmark variant | Qubit sizes | Output files |
|---|---|---:|
| GHZ ladder | 10, 15, 20, 25, 30, 35 | 6 |
| GHZ star | 10, 15, 20, 25, 30, 35 | 6 |
| GHZ log-depth | 10, 15, 20, 25, 30, 35 | 6 |
| Hamiltonian Simulation (TFIM) | 10, 15, 20, 25, 30, 35 | 6 |
| QAOA Vanilla Proxy | 8, 10 | 2 |
| VQE Proxy, Z and X measurement bases | 8, 10 | 4 |
| Total | | 30 |

Generation environment: SupermarQ **0.5.70**, Qiskit **2.6.3**, Cirq **1.8.0**. TFIM used `time_step=1`, `total_time=3`. Variational generation used seed `20261221`, a 180-second per-job timeout and `num_layers=1` for VQE. All 30 output files were generated successfully; no generation failures or timeouts were reported. The environment snapshot and generation reports are retained alongside the dataset.

## 3. Final collection results

These figures are taken from the successful finalizer run and `summary.json` supplied by the experiment operator.

| Metric | Result |
|---|---:|
| Raw candidate circuits | **178** |
| MQT Bench | 16 |
| QASMBench | 132 |
| SupermarQ | 30 |
| Raw files copied and SHA-256 verified | **178/178** |
| Downloaded circuits matched to archive members | **148/148** |
| Generated circuits recorded in generation reports | **30/30** |
| Conservative family groups | 45 |
| Exact byte-duplicate groups | 0 |
| Excluded `_transpiled.qasm` variants | 120 |
| Supporting files preserved | 5 |
| Recorded collection issues | 1 |

### Width distribution (provisional literal-declaration metadata)

| Declared qubit range | MQT Bench | QASMBench | SupermarQ | Total |
|---|---:|---:|---:|---:|
| 2–5 | 0 | 31 | 0 | 31 |
| 6–9 | 9 | 9 | 3 | 21 |
| 10–20 | 7 | 20 | 15 | 42 |
| 21–30 | 0 | 12 | 8 | 20 |
| 31–40 | 0 | 10 | 4 | 14 |
| Above 40 | 0 | 50 | 0 | 50 |
| Total | 16 | 132 | 30 | **178** |

The predeclared analysis-scope labels are: 31 small validation circuits (2–5 qubits), 21 small benchmark circuits (6–9), 76 primary candidates (10–40), and 50 large-scale/scalability candidates (41+). These are planning categories, not statements of valid reuse plans or actual ASTER gains. All 178 raw candidates remain in the collection. The eventual target of 40–60 repair-eligible circuits is not yet demonstrated.

## 4. Provenance and reproducibility

| Local source archive | SHA-256 |
|---|---|
| `QASMBench-master.zip` | `d3fb6062c44419edaade5cb32fe22dbf2c23d9c940ddbfa16c8deb9cbbaa78fb` |
| `results.zip` (MQT Bench) | `04a7be4d9b8fce04bc8e69efdb18fc7022cb1bdd7737666d3f476c52e8347a28` |
| `results(1).zip` (identical local alias) | `04a7be4d9b8fce04bc8e69efdb18fc7022cb1bdd7737666d3f476c52e8347a28` |

Raw-byte digests and archive member matches establish the local artifact identities. They do not, on their own, establish the exact upstream QASMBench or MQT Bench release/commit; unverified upstream versions are recorded as unknown. The finalizer also records archive comments if present, without treating them as independently verified commit identities. Original archives should remain available for reproducing the collection. SupermarQ's software snapshot is verifiable via the saved requirements and reports.

The manifest retains stable benchmark IDs, source, original source-relative location, archive member/status (where applicable), dataset-relative path, original and grouped family labels, QASM version metadata, declared width, size category, SHA-256, generator parameters/seed, include candidates, and collection and repair status. Family grouping was conservative and performance-independent (for example GHZ/cat-state, Fourier transform/inverse Fourier transform, phase estimation, arithmetic, VQE and Ising simulation). The 45 groups are provisional split groups, not claims of functional equivalence or fully independent workload families. Keep correlated variants, including VQE X/Z measurements and GHZ structures/sizes, together when constructing family-disjoint splits.

## 5. Known issue and limitations

The sole logged collection issue is `MISSING_OPENQASM_HEADER` in `QASMBench/medium/sat_n11/sat_n11.qasm`. Its 11 declared qubits were identified via register declarations; the file contains QASM2-style syntax and `include "qelib1.inc"`, but no explicit `OPENQASM` header. The original bytes and SHA-256 are preserved; QASM2 is only an inferred format for this file. T-03B should handle the missing header in a separate standardized representation and audit the result.

- No exact-byte duplicate groups were found. Semantically equivalent or structurally duplicate circuits with different bytes remain possible and must be considered after normalization.
- The width and format metadata are based on literal declaration/header extraction, not successful full QASM parsing. Dynamic input circuits, unsupported constructs, malformed files, timeouts, unresolved includes, and actual reuse eligibility may still be discovered in T-03B.
- Collection verification does not establish semantic equivalence, plan validity, physical width, positive SWAP gain, or repair-eligible circuit counts.
- No circuit was excluded due to low or negative ASTER improvement. The only recorded pre-collection variant filter was the filename-based `_transpiled.qasm` rule; all raw candidate size classes remain available.
- The 18 SupermarQ GHZ variants belong to one correlated family group; the number of files should not be treated as the number of independent algorithm families.

## 6. Deliverables and acceptance

| Revised T-03 criterion | Evidence | Status |
|---|---|---|
| Collect circuits from three benchmark suites including 10–30+ qubit sizes | 132 + 16 + 30 = 178; 76 candidates of 10–40 qubits | Met |
| Preserve original raw files | 178/178 byte-verified copies | Met |
| Record source, family, format, width and raw SHA-256 | `benchmark_manifest.csv`, `sources.json`, `family_mapping.json` | Met for collection metadata; declared width and classifications provisional |
| Document duplicates and exclusions | 0 exact-byte duplicate groups; 120 logged variant exclusions | Met for raw-byte deduplication |
| Log collection failures or irregularities | One missing-header case; no failed copies or generation attempts reported | Met |
| Avoid performance-based benchmark selection | Collection and size labels created before evaluating ASTER gains | Met by the adopted procedure |

Dataset layout:

```text
results/t03_dataset_v1/
  raw/
    mqtbench/
    qasmbench/
    supermarq/
  reports/
  benchmark_manifest.csv
  collection_issues.csv
  support_files.csv
  family_mapping.json
  sources.json
  summary.json
  README.md
```

Scripts: `generate_t03_supermarq.py`, `generate_t03_supermarq_variational.py`, `inventory_t03_benchmarks.py`, `finalize_t03_dataset.py`. The finalizer was executed successfully on the collected dataset. The report relies on operator-supplied execution logs, not independent access to the operator's Windows filesystem.

## 7. Handoff to T-03B and T-04

1. Implement or test a unified QASM2/QASM3 loader for static circuits in ASTER and the initial reuse-plan interfaces. Prefer minimal input/output adaptations to official reference implementations instead of unnecessary changes to algorithm logic.
2. Define supported input constructs, deterministic include resolution (including the two QASMBench `qelib1.inc` files), header handling, and a consistent compound-/multi-qubit-gate normalization policy. Preserve the raw collection unchanged.
3. Run full parsing and semantic validation within the supported scope; record all unsupported cases, validation failures and timeouts. Record standardized SHA-256 hashes and review normalized duplicates.
4. Check whether equivalent input representations change the reuse plan, dependency graph, extracted interaction features or routing behavior. Compare direct QASM3 ingestion against the earlier 16-file QASM2 conversion experiment. Verify valid plans, width and semantic correctness rather than merely successful imports.
5. Establish the eligible repair population, including cases with no valid neighbors or no observed improvement; do not cherry-pick by ASTER gain. Family-disjoint splits must account for correlated variants and any remaining normalized duplicate groups.
6. T-04 remains the modern-Qiskit migration and controlled routing evaluation task. This collection does not fix a final routing environment or provide SABRE/LightSABRE performance evidence.

**Conclusion:** T-03 is complete within its revised collection and raw-metadata scope. The 178-file raw dataset is reproducibly identified and locally verified, with 76 primary candidates. T-03B is the next task and must establish the actual valid, standardized and repair-eligible benchmark population.
