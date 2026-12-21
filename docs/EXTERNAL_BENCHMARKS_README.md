# External benchmark inputs — ASTER T-03

This document separates the T-03 input-conversion/collection work from the
historical external CaQR campaign. T-03 is **not** a reuse, routing, training,
or split-selection experiment. Keep the existing 162-case results and raw
benchmark sources unchanged. The final cross-source deduplication and manifest
are a later step of T-03, not performed by the converter itself.

## 1. What was wrong with the previous workflow?

The ASTER external input scanner in `scripts/external_caqr_campaign.py`
explicitly accepts only the `OPENQASM 2.0` header and reports
`openqasm3_requires_conversion` for QASM3. The downstream legacy loader
is `QuantumCircuit.from_qasm_file` in Qiskit 0.45.3. Never change just
the header or remove unsupported instructions to bypass this check.

The previous `scripts/convert_mqt_qasm3.py` already used a separate modern
environment, imported with `qasm3.loads`, and exported with `qasm2.dumps`.
However, it only checked parsing with the modern compatibility loader and
compared qubit/classical-bit widths. It did not test the actual legacy
environment, strict QASM2 validity, measurement destinations, ordered
operations, or gate semantics. Modern Qiskit's exporter may emit implicit
legacy extensions (e.g. `cp`, `rzz`, `u`) not defined in standard
`qelib1.inc`. The convenience loader can accept a program that the strict
QASM2 parser rejects. This is a portability gap, not proof that all prior
conversions failed in CaQR. A second concrete legacy-loader discrepancy was
reproduced during testing: for an explicitly defined RYY gate, the strict
0.45.3 parser returned `ryy` but its compatibility loader returned `p`.
The revised converter therefore lowers RYY into portable gates and checks
the result rather than allowing a silent change.

The original 16-file MQT upload (`results.zip`, described in the prior README
as 6–12 qubits) and its historical conversion logs were not available during
this code audit. The exact exception(s) from that historical run remain
unconfirmed. Re-run the original archive with the new staged report.

The older campaign examples also restricted selection to at most 16 qubits,
which is not appropriate for the new 10–30+ qubit collection.

## 2. Keep two independent Python environments

Do not upgrade the existing CaQR/DQCC Qiskit 0.45.3 environment. T-03's
conversion environment must have Qiskit 2.x and the separate QASM3 importer.
The exact versions used in the verification run were Qiskit 2.6.3 and
qiskit-qasm3-import 0.6.0; the legacy parser was Qiskit 0.45.3. Both parsers
were exercised with Python 3.12.16 in the verification workspace. The
existing ASTER project recommends Python 3.10/3.11 for its legacy tests;
keep your existing working legacy interpreter rather than replacing it.

### Linux / Bash (from the ASTER repository root)

```bash
# Use a dedicated modern venv; do not activate the legacy environment here.
python3 -m venv .venv-qasm3-converter
.venv-qasm3-converter/bin/python -m pip install \
  "qiskit==2.6.3" "qiskit-qasm3-import==0.6.0"

# Change this to YOUR existing Qiskit 0.45.3 interpreter.
LEGACY_PY="$HOME/dqcc-audit-venv/bin/python"
"$LEGACY_PY" -c 'import qiskit; print(qiskit.__version__)'

# Input may be a ZIP, directory or single .qasm file.
# Output MUST be new/empty and outside the input directory.
.venv-qasm3-converter/bin/python scripts/convert_mqt_qasm3.py \
  --input "$HOME/Downloads/results.zip" \
  --output data/t03/mqt_qasm2_v1 \
  --legacy-python "$LEGACY_PY"
```

If the legacy environment does not exist, create a **separate** Python 3.10
or 3.11 virtual environment and install `qiskit==0.45.3` there. Do not mix
Qiskit versions in one environment. Save the exact environment versions
(e.g. `pip freeze`) with the batch provenance.

### Windows / PowerShell

```powershell
py -3.12 -m venv .venv-qasm3-converter
.\.venv-qasm3-converter\Scripts\python.exe -m pip install "qiskit==2.6.3" "qiskit-qasm3-import==0.6.0"

# Replace the example paths.
$legacy = "C:\path\to\caqr-qiskit045-env\Scripts\python.exe"
& $legacy -c "import qiskit; print(qiskit.__version__)"

.\.venv-qasm3-converter\Scripts\python.exe scripts\convert_mqt_qasm3.py `
  --input "C:\path\to\results.zip" `
  --output "data\t03\mqt_qasm2_v1" `
  --legacy-python "$legacy"
```

The converter checks that the legacy version is exactly 0.45.3 before
starting and fails rather than silently using the modern interpreter.

## 3. Conversion and validation contract

For each source circuit:

1. Record its full source SHA-256, detect its QASM version and parse it with
   Qiskit. Inputs already in QASM2 must pass the strict QASM2 parser.
2. Enforce ASTER's current static-input contract: no reset, mid-circuit
   measurement, classical control, delay/other unsupported non-unitary
   operations, or unbound parameters. Preserve terminal measurements and
   barriers. No instruction is silently deleted to make an input eligible.
3. Preserve original standard gate names and operand order where possible.
   For common extensions such as CP, SWAP, RZZ and SX, add explicit QASM2
   gate declarations instead of relying on implicit legacy definitions.
   A custom gate that shares a standard gate name is accepted as that
   standard gate only after a local unitary comparison. For other gates,
   lower each gate individually to the portable qelib1 basis using Qiskit
   optimization level 0, without hardware mapping, layout or routing.
4. Serialize and reparse with the modern strict QASM2 and compatibility
   loaders. Check register widths, operation order, gate operands,
   numerical parameters, classical destinations and each serialized gate's
   unitary up to a global phase.
5. For source decompositions of at most six qubits, compare local unitaries
   up to global phase; for complete circuits of at most six qubits, also
   compare full pre-readout unitaries (terminal measurement mapping is
   checked separately). These are numerical checks with tolerance
   `atol=1e-10`, `rtol=1e-9`, not a formal proof for all inputs.
6. In a separate process, load the proposed output with Qiskit 0.45.3
   using both `qasm2.load(strict=True)` and the actual
   `QuantumCircuit.from_qasm_file` legacy loader. Compare the legacy
   circuit's ordered structural signature to the modern strict result.
7. Write a QASM2 file only if these required checks have passed. Each
   accepted file is flat-named and uniquely identified; the source is
   never overwritten.

A QASM2 program does not represent a standalone circuit's global phase.
Ignoring such phase is appropriate here for the standalone, measured
benchmark circuit, but this is not a general equivalence claim if the
circuit is later embedded as a controlled subroutine.

**Important scientific limits:** An arbitrary large custom gate may require
an expensive decomposition, changing operation counts and reuse-relevant
structure even when it preserves the intended unitary. Any lowered gates
larger than six qubits for which an exact local matrix check was not run
are explicitly recorded in `large_gate_decompositions_unchecked`. Treat
such circuits as pending stronger semantic review before final inclusion.
Parsing and structural checks on 30+ qubits are not full-circuit simulation.
Never describe this converter as proving all converted circuits semantically
equivalent, or as establishing that CaQR/DQCC can successfully generate
reuse plans for them.

## 4. Read the conversion report

The output directory contains accepted `.qasm` files and
`conversion_report.csv`. The report records:

- Source filename, format, stage/status, full source/output SHA-256, and
  output filename relative to the output directory.
- Declared qubit and classical-bit counts, instruction and two-qubit gate
  counts before and after conversion, measurement counts, and per-gate
  histograms before and after conversion.
- Gate-lowering counts, large decompositions without local unitary checks,
  and the bounded full-circuit equivalence check status.
- Modern/importer/legacy versions and modern and legacy validation statuses.
- Specific failure stage and exception; rejected circuits have no QASM2
  output. Conversion continues after an individual input fails.

The exit code is zero only when at least one circuit was processed and all
inputs passed; a partial batch or an empty batch returns nonzero. Accepted
outputs from a partial batch remain available, but investigate and record
the failed rows. Use a fresh output directory for every rerun. Do not silently
reuse a stale directory.

For example, after conversion in Bash:

```bash
python3 - <<'PY'
import csv
from collections import Counter
with open("data/t03/mqt_qasm2_v1/conversion_report.csv", newline="") as f:
    rows = list(csv.DictReader(f))
print("Statuses:", Counter(r["status"] for r in rows))
print("Failure stages:", Counter(r["stage"] for r in rows if r["status"] != "converted"))
print("Accepted sizes:", Counter(r["qubits"] for r in rows if r["status"] == "converted"))
for r in rows:
    if r["status"] != "converted" or r["large_gate_decompositions_unchecked"] not in ("", "{}"):
        print(r["source"], r["stage"], r["error"], r["large_gate_decompositions_unchecked"])
PY
```

The two hashes in this report are **source and emitted file byte hashes**,
not the cross-source canonical hash requested for T-03. Do not mistake the
unique output filenames for deduplication. Retain all source aliases and
metadata until the later T-03 canonicalization and deduplication step.

## 5. Verification performed during this revision

The converter was exercised against independently generated actual
MQT Bench 2.4.0 `BenchmarkLevel.INDEP` circuits exported as QASM3 in a ZIP:
GHZ, Graph State, QAOA and QFT at 10, 20 and 32 qubits, plus Grover at
10 qubits (13 circuits total). The original converter reported all 13 as
converted, and the Qiskit 0.45.3 compatibility loader also loaded all 13.
However, seven of its outputs failed modern strict QASM2 parsing
(QAOA / QFT / Grover, due to missing gate definitions such as `rzz` and
`cp`). With the revised converter all 13 passed both modern and legacy
strict and compatibility parsing. Twelve retained the original instruction
and two-qubit gate counts. Grover contained large composite gates, expanded
to 12,771 instructions in this smoke sample, and was flagged for further
semantic/size review. This is a compatibility smoke test, not the new
benchmark dataset and not an ASTER reuse or routing experiment.

Six synthetic fixtures additionally exercised custom parameterized gates,
nontrivial measurement destinations, QASM2 input, explicit gate definitions
(including the RYY legacy discrepancy), reset and mid-circuit measurement.
The four supported fixtures passed checks; reset/mid-circuit measurement
were rejected and logged without emitting output files.

To recreate representative MQT examples, use a separate generation
environment with MQT Bench 2.4.0 and compatible Qiskit, e.g.:

```python
from pathlib import Path
from mqt.bench import BenchmarkLevel, get_benchmark
from qiskit import qasm3

out = Path("mqt_smoke_raw")
out.mkdir(exist_ok=True)
for family in ("ghz", "graphstate", "qaoa", "qft"):
    for n in (10, 20, 32):
        circuit = get_benchmark(family, BenchmarkLevel.INDEP, circuit_size=n)
        (out / f"{family}_{n}_indep.qasm").write_text(qasm3.dumps(circuit), encoding="utf-8")
circuit = get_benchmark("grover", BenchmarkLevel.INDEP, circuit_size=10)
(out / f"grover_{circuit.num_qubits}_indep.qasm").write_text(qasm3.dumps(circuit), encoding="utf-8")
```

Record the MQT version, generation options, and actual raw source hashes;
generated random parameters may differ between runs. This is a smoke-test
recipe, not a prescription for choosing only favorable families.

## 6. Next steps and scope boundary

- Collect unmapped, target-independent 10–30+ qubit circuits from [MQT Bench](https://mqt-bench.app/),
  plus original medium/large circuits from [QASMBench](https://github.com/pnnl/QASMBench)
  and application circuits from [SupermarQ](https://github.com/Infleqtion/SupermarQ).
  Preserve source version, algorithm family, generation configuration and raw files.
  Exclude or label already hardware-mapped/transpiled variants.
- Do not use the historical 16-qubit cap for this collection. Record every
  source candidate, with predefined technical criteria and reasons for
  exclusions; label very large, zero-two-qubit and unchecked cases instead
  of pretending they were evaluated.
- Still required in T-03: cross-source canonicalization and SHA-256
  deduplication (including CaQR_162), `benchmark_manifest_v2.csv`,
  `duplicates_removed.csv`, `excluded_inputs.csv`, and a summary report.
  Do not assume byte/hash identity catches all semantically equivalent circuits.
- Do not run `external_caqr_campaign.py prepare/screen/evaluate` to choose
  the new dataset yet. The historical prepare routine creates a source-family
  holdout and applies old filters. The new cross-source split, Reuse/valid
  neighbor coverage and routing metrics belong to T-05 after T-04.

## Appendix: previous external campaign (historical reproduction only)

The earlier campaign used native CaQR, fixed-width Repair, per-objective
Materializer Ridge, SABRE, Final Guard and Best-of-2; it did not run DQCC.
Its original 162-case results must remain untouched. The commands below are
retained for historical reproduction only, NOT for T-03 or the new T-05
split. In particular, the 16-qubit limit, source-specific split and old
campaign defaults are historical settings.

### Historical QASMBench campaign (Windows)

Source: https://github.com/pnnl/QASMBench (use the `small/` and `medium/`
folders under `QASMBench-master`). Source files ending `_transpiled.qasm`
are excluded to avoid evaluating already mapped/compiled inputs.

The original workflow was run in PowerShell inside the project, with the existing
`(caqr-qiskit045-env)` active, then:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) "src")
$caqr = "C:\Users\ASUS\Documents\Quantum computing\Qiskit\CaQR-main\CaQR-main"
$qasmbench = "C:\Users\ASUS\Downloads\QASMBench-master"
$out = "results_external_qasmbench_v1"

python scripts\external_caqr_campaign.py prepare `
  --source-dir "$qasmbench" `
  --caqr-root "$caqr" `
  --suite QASMBench `
  --out-dir "$out" `
  --categories small,medium `
  --max-qubits 16 `
  --max-gates 3000 `
  --holdout-percent 20

# Safe first check: five circuits, then resume all remaining later.
python scripts\external_caqr_campaign.py screen `
  --out-dir "$out" --caqr-root "$caqr" --batch-size 5

python scripts\external_caqr_campaign.py screen `
  --out-dir "$out" --caqr-root "$caqr" --batch-size 0

# Six routing jobs first (a job = circuit * objective * seed).
python scripts\external_caqr_campaign.py evaluate `
  --out-dir "$out" --model-set materializer --batch-size 6 `
  --seeds 200,211,223 --topology heavy_hex7 `
  --budget 120 --max-depth 5 --routing-timeout 420

# Resume all remaining eligible routing jobs.
python scripts\external_caqr_campaign.py evaluate `
  --out-dir "$out" --model-set materializer --batch-size 0 `
  --seeds 200,211,223 --topology heavy_hex7 `
  --budget 120 --max-depth 5 --routing-timeout 420

python scripts\external_caqr_campaign.py summary --out-dir "$out"
```

**Change** `$qasmbench` if the folder is somewhere else. Native CaQR will
copy input files to `CaQR-main/benchmarks/` with an `ex_qasmbench_...` prefix;
this is intentional. Each input stays unchanged, with its content hash
recorded in `frozen_roster.json`.

The default preparation preserves ~20% of selected **families** as an
untouched final-test split. Screening and evaluation exclude them; do not
release them while changing model/search parameters. To choose a broader
set later, use a NEW output directory and explicitly increase
`--max-qubits` and/or `--max-gates`.

### Files

- `frozen_roster.json`: the exact source paths, SHA256 hashes and train/test split.
- `external_roster.csv`, `excluded_inputs.csv`: selected and excluded inputs with reasons.
- `screening_external.csv`: CaQR reuse screening; `ready` means at least one observed valid neighbor.
- `per_circuit_seed.csv`, `per_circuit_objective.csv`: matched routing metrics.
- `summary_external.json`: summary and important scientific caveats.
- `screen/cases/`, `evaluation/cases/`: checkpoints for safe resumption.

**Controls:** topology `heavy_hex7`, objective-specific Model Ridge, SABRE,
seeds 200 / 211 / 223, and Best-of-2 seed offset +1000. Models are fixed.
No good-looking circuits are cherry-picked into the frozen evaluation set.

**Coverage:** Several circuits will have no reuse, no valid structural
neighbors, unsupported features, or native CaQR failures. Do not discard
these silently; report both coverage and gains conditional on eligibility.
The separate `training_filename_overlap` and `overlaps_caqr_input_sha` flags
are not sufficient to prove training independence; check the actual training
pairs and family overlaps as well.


