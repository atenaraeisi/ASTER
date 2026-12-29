> **Local T-04A delivery.** Start with [START_HERE.md](START_HERE.md) for the adapted community plugin, updated tests and installation.

# ASTER: Post-Generation Fixed-Width Qubit Reuse Repair

**ASTER** is a generator-agnostic, post-generation optimization framework for repairing qubit reuse plans without increasing circuit width. Given a valid reuse plan from generators such as CaQR, DQCC, or GidNET, ASTER explores width-preserving structural transformations (`Suffix Swap` and `Chain Transfer`) under strict dependency and cycle-validity constraints to reduce physical compilation cost (SWAP count and routed depth).

> **Baseline Notice (`v1-baseline`):** This tag captures the clean, organized baseline codebase prior to the Phase 1–4 redesign (Qiskit upgrade, topology-aware scoring, and routing-feedback repair).

## Repository Structure

```text
ASTER/
├── src/qubit_reuse_repair/   # Core library (validity, compiler/materializer, features, search, routing, adapters)
├── tests/                    # Automated unit and integration tests (pytest)
├── scripts/                  # Campaign runners, audits, and benchmark utilities
├── examples/                 # Minimal runnable examples on sample QASM circuits
├── campaign/                 # Benchmark roster definitions
├── notebooks/                # Analysis and campaign Jupyter notebooks
├── pilot_cases/              # Baseline QASM circuits and initial reuse plans (CaQR_162, DQCC, GidNET)
├── pilot_models/             # Baseline frozen Ridge surrogate checkpoints and metadata
├── reports/                  # Tracked summary metrics and audit reports (v1_baseline/)
├── docs/                     # Project notes, quickstarts, and phase manifests
├── results/                  # Local raw experiment outputs and logs (gitignored)
└── pyproject.toml            # Package metadata and dependencies
```

## Setup

Create and activate a virtual environment, then install the package in editable mode:

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -e .
pip install pytest
```

## Verification

Run the test suite to verify the baseline installation:

```bash
pytest -q
```

## Documentation

- Extended Persian notes, phase logs, and quickstarts are archived under `docs/`.
- External benchmark runner instructions are in `docs/EXTERNAL_BENCHMARKS_README.md`.
- Baseline campaign summaries are stored in `reports/v1_baseline/`.
## Modern reuse qualification (T-04A)

See the [reference matrix, setup and test evidence](reports/t04a/README.md).
Use `scripts/export_reference_plan.py` in the isolated generator environment and
`scripts/modern_reuse.py` in Qiskit 2.6.3 for fixed-subgraph opt=2/3 runs.
Earlier campaign entry points retain their historical routing protocols.
