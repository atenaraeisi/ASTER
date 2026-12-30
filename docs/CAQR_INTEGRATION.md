# Modern CaQR integration

EXP-037 integrates the pinned modern QS-CaQR as an initial plan generator and evaluates SR-CaQR as a separate native compiler. This is a local, single-seed engineering pilot.

The [shared modern environment](MODERN_REUSE_GENERATORS.md) also runs this pilot alongside QR-Map and DQCC/MRV.

| Scope | Decision | Evidence |
| --- | --- | --- |
| QS-CaQR with ASTER | **GO** for model-free repair of supported static inputs | All six cohort cases and two eligible controls reached both common arms at the initial full width. All seven measured cases passed exact readout at both levels. Every comparison tied on the reported routing metrics. |
| Native SR-CaQR as a complete matched comparator | **NO-GO** for this cohort | Only three of six cohort cases compiled at the matched budget. Those three and two measured controls passed native verification. SR remains usable as a native diagnostic on its supported subset. |

## Source and environment

ASTER started from `4987cf19c32b3e7b76b0c78755c33e6fa8b15949`. The fixed protocol was committed as `b22432d85356eeae7c47e49e820d7868a29d5e76` before measuring outcomes. The follow-up readout audit is `0a9b7a0b23be405060f5e1319cd9b65ee1db7446`. The adapter verifies the external CaQR checkout at **`3f9c19db1995ea139627ffc8328a5e1168b15c62`** and checks its compiler paths for local changes.

ASTER and the subprocess used one Windows x64 CPython **3.12.10** environment with Qiskit **2.6.3**, NumPy **2.6.0**, NetworkX **3.3**, and Qiskit QASM3 Import **0.6.0**. The worker loaded its CaQR modules from the pinned checkout and its Qiskit module from the same installation as ASTER. The worker probe found GidNET absent. The [environment pins](../requirements-caqr-pilot.txt) include the packages used by the full ASTER regression run. `pip check` passed.

The source and evidence are intended for local verification with an authorized CaQR checkout. Upstream CaQR licensing remains unresolved. Public reproducibility depends on permission and access to that exact external revision.

## Integration contract

- Use `CaQRAdapter(checkout).generate(source)` or the example's `--generator QS-CaQR` option. The existing `CaQR` explicit-chain adapter keeps its historical interface. Give the modern adapter a logical, static, normalized circuit. QPY carries the supplied global logical and classical indices, register definitions, and operation order into the isolated worker. The worker hashes the QPY bytes it reads, and ASTER verifies the returned digest. The optional width target and weights go to the native selector. The pilot uses its default weights, declared-width convention and no target.
- The result contains a canonical ASTER `ReusePlan`, ASTER full width, a source QPY digest, and the original native record. Checks cover the schema, declared dimensions, active and inactive logical IDs, compaction map, chain order, directed edges, active width, original wire heads and source identity. The existing validity checker verifies dependency legality, coverage and whole-plan acyclicity. ASTER accounts for each inactive declared wire as a singleton in full width. The native record retains generator parameters, order between chains, selected-pair trace and scoring/executable depths.
- CaQR includes every instruction-referenced wire in its active set. ASTER counts gate-active wires. The adapter rejects measurement-only or barrier-only references outside the ASTER set before generation, with the original offending IDs. Removing such an ID could discard a reuse decision or alter width. The measurement-only QASM3 control reports logical ID **2** and never reaches a common route. The sparse QASM3 control retains IDs **1, 4, 6** at active width **2** and full width **6**.
- The common evaluator uses the existing actual-reset materializer, structural scorer, search, SABRE router and route guard. The ASTER repair algorithm is unchanged. Native SR is delivered as the original physical QPY and a report with ordered schedule, mapping and reclaim history, live final placement, measurements, device, native SWAPs, and pre- and post-basis metrics. ASTER checks its dimensions, topology, operation coverage, schedule, readout destinations and SWAP accounting. SR has no ASTER reuse-plan conversion or additional ASTER routing pass. The optional native SABRE diagnostic in the report compiles the **logical source** separately.

### Legacy selection and readout

CaQR's local migration report and validation evidence at the pinned checkout documented 19/19 matches for chains, directed edges, widths and legacy scoring depths. The legacy selector used whole-register-conditioned synthetic boundaries. Its in-memory BV10 circuits gave the wrong classical readout in all five checked cases. The old QASM exporter stripped the conditions. The serialized BV10 circuits passed, while all five serialized CC10 cases failed when a synthetic measurement could write to original classical bit 0. Modern CaQR preserves those dependencies for scoring, then generates executable resets while preserving source readout destinations. Its ten measured migration comparisons passed exactly.

ASTER consumes the selected chains and uses its own actual-reset materializer for both QS arms. Plan-selection parity and exact classical-output correctness are distinct checks. The prior audit used other input representations, including CaQR's golden BV10. The BV14 and graph-state sources in EXP-037 retain wide barriers in normalization. CaQR treats those barriers as shared instructions and makes no reuse selections on those sources.

## Fixed protocol

The cohort is the six existing EXP-036 inputs. The manifest and include digests pin their raw bytes. Controls were fixed with the runner and are reported separately. Except for the SR-only three-site fixture, use a bidirectional line with `max(2, initial QS full width)` sites. QS uses structural beam search with seed 2026, depth limit 3, width 5 and a 120-score budget. The frozen proposal and original use the same materializer, router instance, coupling, site count, level, SABRE trial policy and seed 200. No initial layout or explicit basis is supplied. The guard selection and proposed gains are recorded independently. Positive gain means original minus proposal. Native SR uses the identical per-case topology and budget where a QS result exists. Its local device heuristic and routing are separate from the common optimizer levels.

Exact checks compare the original ideal classical marginal from the all-zero state, including the supplied classical bit order. Every executed common arm is checked after materialization and routing. The bounded branch audit usually allows up to 14 qubits and 256 branches. A first run hit the branch bound on BV14 and native adder. BV14's initial and proposal outputs are reset-free and terminal per wire, so the follow-up used the full terminal statevector marginal directly on their emitted physical operands. Native adder passed with the extended branch bound of 4,096 at width 10. Both revisions retain the same metrics and cohort. The tolerance is TVD `1e-9`. The unmeasured control remains unverified for quantum-output equivalence.

## Results

Values below are SWAP count / routed depth, with both the initial and proposal shown for each level. Full width is initial and proposal. The SR column shows native **inserted** SWAPs / native depth. The native output is not optimized at the common levels. There are no original logical SWAPs in the reported matched cases.

| Cohort case | Logical width | QS active / full width | Level 2 initial → proposal | Level 3 initial → proposal | Native SR at matched budget |
| --- | ---: | ---: | --- | --- | --- |
| Deutsch | 2 | 2 / 2 | 0 / 4 → 0 / 4 | 0 / 4 → 0 / 4 | 0 / 5 |
| Bell | 4 | 3 / 3 | 0 / 7 → 0 / 7 | 0 / 7 → 0 / 7 | Failed to allocate logical qubit 3 on three sites |
| W state | 3 | 3 / 3 | 2 / 13 → 2 / 13 | 2 / 13 → 2 / 13 | 3 / 23 |
| Adder | 10 | 10 / 10 | 15 / 116 → 15 / 116 | 15 / 116 → 15 / 116 | 87 / 136 |
| Bernstein–Vazirani | 14 | 14 / 14 | 11 / 38 → 11 / 38 | 11 / 38 → 11 / 38 | Rejected 14-qubit barrier |
| Graph state | 8 | 8 / 8 | 0 / 5 → 0 / 5 | 0 / 5 → 0 / 5 | Rejected 8-qubit barrier |

The sparse control tied at 0 SWAPs and depth 6 at full width 6. Native SR used two of those six sites and inserted zero SWAPs. The unmeasured control tied at 0 SWAPs and depth 4 at width 2. The SR-only control used three sites, reused one site, inserted one SWAP, had depth 10 and passed exact readout. Native SR completed six of nine attempted cohort/control runs. Five had exact measured readout and one had no classical readout. The measurement-only case had no matched QS budget and was outside the native run.

The pilot generated no changed QS proposals. Bell, the sparse control, and the unmeasured control each scored three candidate plans before returning their initial plan. The other executed cases scored zero candidates. An unchanged pair shares a routing observation under the common evaluator. The retained zeros, native failures, and higher native SWAP and depth results remain part of the outcome. This cohort provides integration and correctness evidence with limited opportunity to measure repair gains. [Level 2](../reports/caqr-pilot/qs-opt2.json) · [Level 3](../reports/caqr-pilot/qs-opt3.json) · [Native SR](../reports/caqr-pilot/native-sr.json)

### Regression and limits

| Suite on shared Qiskit 2.6.3 | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Frozen ASTER main | 201 | 16 | 1 |
| Integration branch | 215 | 16 | 1 |
| Focused modern CaQR tests | 14 | 0 | 0 |

The full-suite failure IDs were identical. Fifteen reach ASTER's legacy reset lowering, and one invokes the removed `InstructionSet.c_if()` in its fixture. The optional cross-environment canonical gate registry test skipped in both runs. No legacy environment was required or used. The modern `QS-CaQR` example command also reached routing and wrote its result. Use model-free actual-reset evaluation for this integration. The older Ridge/reset-lowered feature path still needs compatibility work. Native SR Phase 1 is limited to its tested regular circuit domain and may exhaust physical resources. Hardware execution, arbitrary input equivalence, and population-level gains remain unverified. [Regression ledger](../reports/caqr-pilot/regressions.json)

## Reproduce locally

Run these PowerShell commands from ASTER with the authorized pinned CaQR checkout and the existing SHA-256-verified T-03 v2 dataset. If the dataset must be staged, use the same six archive members and support files as the [QR-Map pilot](QR_MAP_INTEGRATION.md#run). The runner writes exact native QPY bytes into the output directory and records their hashes in JSON. Those local binary outputs are excluded from Git.

```powershell
$caqr = (Resolve-Path ../Qiskit/CaQR-main/CaQR-main).Path
git -C $caqr rev-parse HEAD
py -3.12 -m venv .venv/modern-caqr
$modern = (Resolve-Path .venv/modern-caqr/Scripts/python.exe).Path
& $modern -m pip install -r requirements-caqr-pilot.txt
& $modern -m pip check

& $modern -B examples/repair_and_route_qasm.py examples/sample_static.qasm --generator QS-CaQR --caqr-root $caqr --optimization-level 2 --out-dir results/modern-caqr-example
& $modern -B scripts/run_caqr_integration_pilot.py --caqr-root $caqr --dataset results/t03_dataset_v2 --out-dir results/modern-caqr-pilot-final

$env:ASTER_CAQR_ROOT = $caqr
& $modern -B -m pytest -q tests/test_modern_caqr_adapter.py
# Include existing QR-Map worker tests if its pinned checkout is present.
$env:ASTER_QR_MAP_ROOT = (Resolve-Path ../QR-Map).Path
$env:ASTER_QR_MAP_PYTHON = $modern
& $modern -B -m pytest -q --tb=short --junitxml=results/modern-caqr-integration.xml
```

For the main comparison, extract `git archive` at the recorded ASTER base into a separate directory. Use the same interpreter, set `PYTHONPATH` to that archive's `src` and run pytest from its root. Stage the optional T-03 SAT fixture and its qelib include at the corresponding paths for both suites. The separate cross-environment peer variable can stay unset.
