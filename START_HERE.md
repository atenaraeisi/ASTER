> See [the final T-04A report](reports/t04a/ASTER-T04A-Report.md) for the audited compatibility matrix and reference decisions.

# ASTER T-04A with the community generator

Complete working tree for the T-04A delivery based on ASTER main 51fa7ba9beeb593cd7bf33222671cbe0337146be. Includes the original T-04A changes and the local plugin follow-up. No Git history, environments or external legacy generator checkouts. Extract into a fresh folder and open PowerShell in the folder containing pyproject.toml.

## Modern path

Tested on Linux CPython 3.12.16. The pure Python plugin wheel also targets Windows. Windows was not run. Use a new environment because old Terra installations can interfere with modern Qiskit.

```powershell
py -3.12 -m venv ../aster-modern
$py = (Resolve-Path ../aster-modern/Scripts/python.exe).Path
& $py -m pip install -r reports/t04a/modern.txt -e ".[modern,test]" "./wheels/qiskit_qubit_reuse-0.0.2+aster.1-py3-none-any.whl"
& $py -m pip check
& $py -m pytest -q tests/test_community_reuse.py tests/test_modern_reuse.py
& $py scripts/export_community_plan.py examples/t04a/probe.qasm ../community.json --mode default
& $py scripts/modern_reuse.py examples/t04a/probe.qasm ../community.json ../community-run.json
```

Choose new output filenames for repeats. To install from source use the directory vendor/qiskit-qubit-reuse instead of the wheel. The matching three reference exports are in examples/t04a/community-*.json. See [adaptation notes](vendor/qiskit-qubit-reuse/ASTER.md) and [the historical T-04A report](reports/t04a/README.md) for limitations, sources, archive coverage and the separate legacy setup.

## Test evidence

The follow-up supersedes the earlier plugin status. Direct mode, dual reversal, default ties, invalid inputs, init registration with hardware routing at levels 2 and 3, multi-register output ordering, and exact classical distributions of plugin and ASTER outputs were exercised. All 37 new cases passed. The full modern suite with the legacy peer passed 234 with one optional dataset skip. Legacy with the modern peer passed 181 with 18 skips and 35 warnings. All three modern exports ran through scripts/modern_reuse.py on the probe at both levels. No claim of broad benchmark speedup or general equivalence follows.

## Research interpretation

[QR-Map](https://doi.org/10.1145/3695053.3731020) uses aligned two-qubit interactions to guide reuse. The public abstract reports width, depth and SWAP improvements. The comparison here is limited to the public description. [Optimal Qubit Reuse](https://arxiv.org/pdf/2308.00194) combines reuse and mapping in an SMT model and explicitly studies a specified qubit count. Width constraints and routing objectives by themselves are established prior work.

The question to test is how much additional routing cost can be removed from a supplied legal chain plan with invariant active width and the same induced physical subgraph. Separate reachable candidate-pool headroom from achieved gain, compare to equal-budget rerouting and regeneration, and retain every failed, unchanged and worse outcome. Use held-out families, multiple paired seeds and a small exact comparison where feasible. This package implements an experimental path and does not establish priority, advantage or publication readiness.
