# T-03B Checkpoint - 2026-12-25

The checkpoint below records the starting evidence for the final pass. See the [completion report](completion.md) for the frozen protocol, final outcomes and reproduction commands.

## Status

IN PROGRESS - implementation and pilot validation checkpoint.
Not ready for final merge or task closure.

Branch: feat/t03b-unified-qasm
Starting commit: 3ec1c50
Normalization policy: aster-static-v1

## Implemented

- Unified static OpenQASM 2 and OpenQASM 3 ingestion.
- Explicit include resolution and SHA-256 provenance.
- Static circuit normalization with composite gate expansion.
- Canonical serialization and structural hashing.
- Canonical artifact round-trip validation.
- Structural, phase-accounting and compositional semantic checks.
- Configurable local semantic validation limits.
- Per-circuit subprocess timeouts and checkpointed audit reports.
- Separate structural duplicate and semantic eligibility reporting.
- Legacy CaQR compatibility bridge.
- Representation comparison infrastructure.
- Targeted regression fixes.

## Software validation

Previously reported legacy suite:
176 passed, 5 skipped.

Previously reported modern suite:
46 passed, including cross-environment registry validation.

Latest modern focused suite after CLI changes:
45 passed, 1 skipped.

## Diverse pilot

16 circuits selected without observing ASTER performance.

Parsing: 16/16 passed.
Normalization: 16/16 passed.

Initial semantic results:
- passed_exact: 9
- passed_compositional: 1
- unverified: 6

After increasing the validation budget for the six
unverified circuits:
- Five additional circuits passed compositional validation.
- One AE circuit remained unverified.

Combined exploratory results:
- passed_exact: 9
- passed_compositional: 6
- unverified: 1

All six retried circuits retained their normalized SHA-256.

These combined results use different validation budgets.
They are not a uniform final dataset evaluation.

## Amplitude Estimation limitation

The 24-qubit AE circuit contains 24 composite expansions.
23 two-qubit expansions passed local operator checks.

The remaining expansion is a 23-qubit inverse QFT
(qft_dg), producing 287 normalized instructions.

It exceeds the configured local operator width limit.
No semantic mismatch was observed in the completed checks.

Recursive compositional verification remains a possible
future improvement. Original QPY-to-QASM provenance
validation is still pending.

## Grover diagnostic

Direct QASM3 ingestion does not eliminate the expansion
cost of large composite gates.

The 11-qubit and 12-qubit Grover circuits exceeded the
default 50000-instruction normalization limit.

Under separate diagnostic limits:
- 11 qubits: 66423 normalized instructions.
- 12 qubits: 119445 normalized instructions.

These large cases remain semantically unverified.

## QASMBench include comparison

43 ambiguous circuits were audited with each library.

Root library:
SHA256:
1d61fe5f4b06b165b26d6dbacbabeffe67e88ecd6a0f4cc6dbeebd23f1daad11

Small library:
SHA256:
d5daa23fa05f73acd0a140ea0e0db587d80ecc47038776f133aeb20a926ae0e0

Results:
- Same normalized hash: 31
- Different normalized hash: 0
- Hash comparison unavailable: 12
- Small parse success: 35/43
- Root parse success: 38/43

The libraries differ in supported gate definitions and
in the cu3 implementation.

Identical hashes for comparable circuits do not establish
general equivalence of the two libraries.

Final include selection remains unresolved.
Selection must be based on source provenance, not ASTER gains.

## Exploratory validation configuration

- Local checks: 512
- Local qubits: 4
- Semantic max work: 50000
- Worker timeout: 120 seconds
- Absolute tolerance: 1e-9
- Relative tolerance: 1e-9

This configuration is provisional, not a frozen final protocol.

## Pending work

1. Investigate unavailable QASMBench hash comparisons.
2. Resolve and document the include selection policy.
3. Validate original AE QPY-to-QASM provenance.
4. Independently validate GRCS source imports.
5. Assess scalable validation of wide composite gates.
6. Freeze a uniform dataset audit protocol.
7. Audit all 250 raw benchmark candidates.
8. Investigate normalized duplicates and CaQR_162 overlap.
9. Evaluate input representation effects on reuse plans.
10. Complete final code review and regression checks.
11. Merge only after acceptance criteria are satisfied.

## Research boundaries

No benchmark has been removed based on ASTER performance.
No repairability or routing improvement claims are made.
Semantic validation eligibility is not repairability.
T-04 and T-05 remain separate downstream tasks.

This checkpoint preserves intermediate implementation
and experimental evidence without declaring T-03B complete.
