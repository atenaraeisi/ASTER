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

For QR-Map, QS-CaQR, DQCC/MRV, and DeCross on one Python 3.12.10 and Qiskit 2.6.3 environment, use the [modern generator setup](docs/MODERN_REUSE_GENERATORS.md). It lists the external checkout pins, the shared dependency lock, and the model-free verification commands.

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
- QR-Map setup, generator usage, and pilot validation are in [QR-Map integration](docs/QR_MAP_INTEGRATION.md).
- The generator-specific protocols and retained outcomes are in [CaQR integration](docs/CAQR_INTEGRATION.md) and [DQCC integration](docs/DQCC_INTEGRATION.md).
- The pinned community pass, supported input domain, and matched pilot are in [DeCross integration](docs/DECROSS_INTEGRATION.md).
- Baseline campaign summaries are stored in `reports/v1_baseline/`.
