# Modern reuse generators

**Decision.** GO for local model-free evaluation with QR-Map, QS-CaQR, DQCC/MRV, and DeCross on their supported inputs. EXP-040 qualifies DeCross after the historical EXP-039 deferral. NO-GO for reset-lowered Ridge on this stack or general repair-gain claims from these pilots. [DeCross admission](DECROSS_INTEGRATION.md)

EXP-041 verifies the four-generator stack at `cb6bea0` and records the merge recommendation and T-05 scope. [Final compatibility matrix and readiness audit](MODERN_REUSE_READINESS.md)

Use one CPython **3.12.10** and Qiskit **2.6.3** environment for ASTER and the four generators. EXP-039 consolidated QR-Map, QS-CaQR, and DQCC/MRV on ASTER main `4987cf19c32b3e7b76b0c78755c33e6fa8b15949`. Its tested code is `37690b237f89dd9d2f112480a9f9dee47979c503`. EXP-040 adds DeCross on the validated consolidation tip `1d19f7290840298ad9ece9e78ad08987bc0232d7`. The pilots keep their input-specific validity policies and original evaluation parameters.

| Generator | Exact external revision | Scope |
| --- | --- | --- |
| QR-Map `0.1.0` | `0f3df5be9b26e4704079538ffff089027fcc29f3` | Standalone taper-only plan export, with separate native routing diagnostics. [Repository](https://github.com/atenaraeisi/QR-Map/tree/0f3df5be9b26e4704079538ffff089027fcc29f3) |
| Modern QS-CaQR | `3f9c19db1995ea139627ffc8328a5e1168b15c62` | Project fork with QS plan export and a separate native SR diagnostic. [Repository](https://github.com/atenaraeisi/CaQR-main/tree/3f9c19db1995ea139627ffc8328a5e1168b15c62) |
| DQCC/MRV | `88e39cf39ec6169fdacebb38faf076c9166209a0` | Original `minimum_remaining_values`; capture before its native dynamic schedule and renumbering. [Repository](https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation/tree/88e39cf39ec6169fdacebb38faf076c9166209a0) |
| DeCross | `57231666d8870083ef41bc341e8d5fd708d2cded` with T-04 adaptation `0.0.2+aster.1` | Direct community pass with ordered plan extraction. The shared lock installs the preserved Apache-2.0 wheel. [Wheel provenance](../wheels/README.md) |

Use authorized local checkouts for QR-Map, QS-CaQR, and DQCC/MRV. Their checked trees contain no root license file. CaQR's separate GidNET MIT notice covers the named companion adapter and supplies no project-wide CaQR license. Distribution or public reproducibility of those three implementations depends on their owners' permissions and access to the pins. The historical upstream CaQR pin `0b935d962bffa6e845f2b9548b768f2f558cbe18` is a provenance control from T-04A. Use the modern project-fork pin above for QS. DeCross retains its separate Apache-2.0 license and attribution. [CaQR license limits and migration](CAQR_INTEGRATION.md#source-and-environment)

## Shared setup

In PowerShell from the ASTER repository, adjust the checkout paths to match your workspace. The shared lock adds the pinned DeCross wheel to the existing DQCC pilot lock, including QR-Map's schema validator and the CaQR and DQCC data dependencies. The historical lock files and experiments retain their original package versions.

```powershell
py -3.12 --version  # Expect Python 3.12.10
py -3.12 -m venv .venv/modern-reuse-generators
$modern = (Resolve-Path .venv/modern-reuse-generators/Scripts/python.exe).Path
& $modern -m pip install -r requirements-modern-reuse-generators.txt
& $modern -m pip check

$env:ASTER_QR_MAP_ROOT = (Resolve-Path ../QR-Map).Path
$env:ASTER_CAQR_ROOT = (Resolve-Path ../Qiskit/CaQR-main/CaQR-main).Path
$env:ASTER_DQCC_ROOT = (Resolve-Path ../DQCC).Path
$env:ASTER_QR_MAP_PYTHON = $modern

& $modern -B -m pytest -q -rfs --tb=short `
  --junitxml=results/modern-reuse-generators/consolidated.xml
```

QR-Map receives `$modern` explicitly. QS-CaQR and DQCC each launch a worker with ASTER's `sys.executable`. These three load checked source from the supplied checkout paths. DeCross uses the installed adaptation directly. The shared environment requires Qiskit 2.6.3 and runs without GidNET or legacy `qiskit-terra`. The explicit-plan `CaQR`, `DQCC`, and `GidNET` interfaces remain available for historical plans. Use `--generator DQCC --dqcc-root ...` for native MRV, `--generator QS-CaQR --caqr-root ...` for native QS, `--generator QR-Map --qr-map-root ... --qr-map-python $modern` for QR-Map, and `--generator DeCross` for the adapted community pass.

### Reproduce the fixed pilots

Use the SHA-256-verified T-03 v2 inputs. The QR-Map staging instructions identify the six raw archive members and QASM2 include files needed by the shared pilots. Run the existing scripts with their recorded settings and keep the output directory separate from the original evidence. [Dataset staging](QR_MAP_INTEGRATION.md#run)

```powershell
$out = 'results/modern-reuse-generators'
$dataset = 'results/t03_dataset_v2'
foreach ($level in 2,3) {
  & $modern -B scripts/run_qr_map_pilot.py --qr-map-root $env:ASTER_QR_MAP_ROOT `
    --qr-map-python $modern --dataset $dataset --optimization-level $level --out "$out/qr-opt$level.json"
  & $modern -B scripts/run_dqcc_integration_pilot.py --dqcc-root $env:ASTER_DQCC_ROOT `
    --dataset $dataset --optimization-level $level --out "$out/dqcc-opt$level.json"
  & $modern -B scripts/run_decross_integration_pilot.py --dataset $dataset `
    --optimization-level $level --out "$out/decross-opt$level.json"
}
& $modern -B scripts/run_caqr_integration_pilot.py --caqr-root $env:ASTER_CAQR_ROOT `
  --dataset $dataset --out-dir "$out/caqr"
& $modern -B scripts/run_dqcc_reference.py --dqcc-root $env:ASTER_DQCC_ROOT --out "$out/dqcc-reference.json"
```

The common arms use their recorded per-case full-width hardware budgets, line topology, structural search seed 2026, route seed 200 and separate optimization levels 2 and 3. Native QR-Map and native SR retain their own routing and metric definitions. ASTER repair feasibility or gains across different generators cannot be inferred from these single-seed, generator-specific pilots.

## Limits retained from the integration branches

- QR-Map verified six cases at each level, with five ties and a guard-selected graph-state proposal. It checks the fixed-width physical route and exact classical marginal for the tested input. Its source admission rejects dynamic or prelaid circuits, repeated or overwritten readout, and all-inactive input. [EXP-036](../reports/EXPERIMENT_REGISTRY.md#exp-036)
- QS-CaQR retains its measurement-only and barrier-only active-set checks. The measurement-only case is unsupported, the unmeasured control has no established quantum-output equivalence, and every common routing comparison tied. Native SR retains allocation failure, unsupported wide barriers, and its higher cost observations in the matched-budget rows. [EXP-037](../reports/EXPERIMENT_REGISTRY.md#exp-037)
- DQCC retains the native measurement-only reuse result and explicit ASTER import restriction, unsupported `cp`, and same-wire post-measurement gate rejection. It preserves unmeasured outputs under the strict measured-predecessor policy. Its separate quantum evidence compares unconditioned reduced output states from zero input. Every paired SWAP comparison tied. The graph-state depth proposal improved, and the SWAP guard retained the initial plan. [EXP-038](../reports/EXPERIMENT_REGISTRY.md#exp-038)

## EXP-039 consolidation verification

The level-2 and level-3 reruns match the archived plans, widths, route and readout results, guard decisions, and unsupported outcomes. The separate CaQR native SR and historical DQCC reference reports also reproduce. Comparison excludes wall-clock fields. The QR-Map reruns have two recorded provenance differences. NetworkX is `3.3` in the shared lock and was `3.6.1` in EXP-036. The local schema uses LF and the historical schema used CRLF. They have the same Git blob `54a64c24d93483c242d4f71af3bd5536c6620c87` and identical parsed schema. [Machine-readable audit and case results](../reports/modern-reuse-generators-validation.json)

| Suite | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| ASTER main in the shared environment | 201 | 16 | 1 |
| Consolidated ASTER in the shared environment | 233 | 16 | 1 |
| QR-Map adapter and readout tests within the consolidated suite | 34 | 0 | 0 |
| QS-CaQR and native SR adapter tests within the consolidated suite | 14 | 0 | 0 |
| DQCC/MRV adapter tests within the consolidated suite | 18 | 0 | 0 |

The failure IDs match exactly across main and consolidation. Fifteen tests reach `lower_resets_to_measure_x()` and the remaining fixture directly calls the removed Qiskit `InstructionSet.c_if()` API. Consequently, `StaticPlanMaterializer.depth_metrics()` and consumers of its reset-lowered `norm_depth`, including the legacy Ridge and train-only feature paths, remain blocked on Qiskit 2.6.3. Model-free structural repair and routing use actual `reset` instructions and passed all generator tests. Both full suites skipped the optional cross-environment canonical gate test. The dependency integrity check passed. [Failure IDs and environment record](../reports/modern-reuse-generators-validation.json)

## Adapted DeCross generator

The remote `research/t04a-modern-reuse` tip `51fa7ba9beeb593cd7bf33222671cbe0337146be` is the historical starting point. The artifacts and implementation are on its `fix/t04b-modern-reuse` follow-up at `c36888a3398a68bdd0eceb342ad3e38bf005acc0`. They include a pinned adaptation of the community DeCross pass at upstream `57231666d8870083ef41bc341e8d5fd708d2cded`, local package `0.0.2+aster.1`, its Apache-2.0 notices and wheel, a direct-pass ASTER plan bridge in `adapters/community.py`, a CLI exporter, and a separate bounded-router evaluation script. The historical matrix records 9/9 adapted compatibility passes on three probes, while the unadapted community pass failed 9/9 on its modern path. [T-04A report](https://github.com/atenaraeisi/ASTER/blob/c36888a3398a68bdd0eceb342ad3e38bf005acc0/reports/t04a/ASTER-T04A-Report.md) · [Adaptation notes and license](https://github.com/atenaraeisi/ASTER/tree/c36888a3398a68bdd0eceb342ad3e38bf005acc0/vendor/qiskit-qubit-reuse)

The adaptation can extract ordered `normal`, `dual`, and `default` reuse chains and supports a narrow all-wires-measured static domain. ASTER's bridge additionally requires all declared wires to be gate active. Its native pass drops barriers and retains the normal plan on equal width in default mode. Unmeasured outputs, dynamic input, and arbitrary equivalence remain outside its tested contract. EXP-039 excluded DeCross from the three-generator suite. EXP-040 admits its direct transformation to the common registry. The branch-specific router and reset-lowering changes remain in T-04. [Current integration and pilot](DECROSS_INTEGRATION.md)

The consolidation audit used the same Python 3.12.10/Qiskit 2.6.3 interpreter for an isolated replay of the follow-up branch. The replay's module path supplied the historical ASTER source and bundled wheel. The wheel SHA-256 matched `5a020669246992acb013a4ee822bed59278b1de15437fa2537b0a92b2989f3c6`. All 49 cases in `test_community_reuse.py` and `test_modern_reuse.py` passed. The default probe exported chains `[[0, 2], [1, 3]]` and reached the historical router at both optimization levels with zero inserted SWAPs and depth 11. The compatibility router uses a fixed Heavy-Hex subgraph and measures inserted SWAPs before translation. [Compatibility audit](../reports/modern-reuse-generators-validation.json)
