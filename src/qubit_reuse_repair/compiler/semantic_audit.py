"""Bounded numerical audits for static normalization and dynamic readout."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import fsum, isfinite, remainder, tau
from numbers import Integral


def exact_classical_distribution(circuit, *, output_bits=None, max_qubits=8,
                                 max_branches=65536):
    """Branch on ideal measurement/reset from |0...0>; keys follow bit indices.

    output_bits selects original classical outputs, marginalizing auxiliary bits.
    Only gates, barriers, measurement, reset and simple gate conditions are
    supported. Numerical floating point, no shots; explicit resource limits.
    """
    import numpy as np
    from qiskit.quantum_info import Statevector
    from qiskit.circuit import Gate
    from qiskit.circuit.library import XGate
    n = circuit.num_qubits
    if n > max_qubits:
        raise ValueError(f'Exact audit limited to {max_qubits} qubits')
    selected = tuple(range(circuit.num_clbits) if output_bits is None else output_bits)
    if len(set(selected)) != len(selected) or any(i < 0 or i >= circuit.num_clbits for i in selected):
        raise ValueError('Invalid output bit selection')
    from .reset_lowering import conditional_gate
    branches = [(1., Statevector.from_label('0' * n), (0,) * circuit.num_clbits)]
    indices = np.arange(2 ** n)
    for item in circuit.data:
        op = item.operation
        if op.name == 'barrier':
            continue
        qargs = [circuit.find_bit(q).index for q in item.qubits]
        cargs = [circuit.find_bit(c).index for c in item.clbits]
        condition = getattr(op, 'condition', None)
        inner = conditional_gate(item)
        if inner is not None:
            op = inner
            cargs = []
        if op.name in ('measure', 'reset') and condition is not None:
            raise ValueError('Conditional measurement/reset unsupported')
        if op.name not in ('measure', 'reset') and (not isinstance(op, Gate) or cargs):
            raise ValueError(f'Unsupported exact-audit instruction: {op.name}')
        updated = []
        for weight, state, bits in branches:
            if condition is not None:
                resource, expected = condition
                if resource in circuit.clbits:
                    actual = bits[circuit.find_bit(resource).index]
                else:
                    actual = sum(bits[circuit.find_bit(bit).index] << i
                                 for i, bit in enumerate(resource))
                if actual != expected:
                    updated.append((weight, state, bits))
                    continue
            if op.name in ('measure', 'reset'):
                q = qargs[0]
                for outcome in (0, 1):
                    projected = state.data.copy()
                    projected[((indices >> q) & 1) != outcome] = 0
                    p = float(np.vdot(projected, projected).real)
                    if p == 0:
                        continue
                    collapsed = Statevector(projected / np.sqrt(p))
                    if op.name == 'reset' and outcome:
                        collapsed = collapsed.evolve(XGate(), qargs=[q])
                    next_bits = list(bits)
                    if op.name == 'measure':
                        next_bits[cargs[0]] = outcome
                    updated.append((weight * p, collapsed, tuple(next_bits)))
                    if len(updated) > max_branches:
                        raise ValueError('Exact audit branch limit exceeded')
            else:
                bare = op
                if condition is not None and inner is None:
                    bare = op.copy()
                    bare.condition = None
                updated.append((weight, state.evolve(bare, qargs=qargs), bits))
        branches = updated
    out = {}
    for weight, _, bits in branches:
        key = tuple(bits[i] for i in selected)
        out[key] = out.get(key, 0.) + weight
    if abs(sum(out.values()) - 1.) > 1e-10:
        raise AssertionError('Probability mass not conserved')
    return out


def total_variation_distance(a, b):
    return 0.5 * sum(abs(a.get(k, 0.) - b.get(k, 0.)) for k in a.keys() | b.keys())


@dataclass(frozen=True)
class SemanticLimits:
    operator_qubits: int = 6
    probe_qubits: int = 10
    max_work: int = 2_000
    local_qubits: int = 4
    local_checks: int = 16
    random_probes: int = 3
    seed: int = 3703
    atol: float = 1e-9
    rtol: float = 1e-9

    def __post_init__(self):
        if not 0 <= self.operator_qubits <= 8 or not 0 <= self.probe_qubits <= 16:
            raise ValueError("Operator and probe qubit limits must be in [0, 8] and [0, 16]")
        if not 0 <= self.local_qubits <= 8 or self.max_work < 1:
            raise ValueError("Local qubit limit must be in [0, 8] and work must be positive")
        if self.local_checks < 0 or self.random_probes < 1 or self.seed < 0:
            raise ValueError("Invalid local check limit, random probe count or seed")
        if any(not isfinite(tolerance) or tolerance < 0 for tolerance in (self.atol, self.rtol)):
            raise ValueError("Tolerances must be finite and nonnegative")


@dataclass(frozen=True)
class SemanticCheck:
    method: str
    status: str
    reason: str | None = None
    max_absolute_error: float | None = None
    comparisons: int = 0
    expected_comparisons: int | None = None


@dataclass(frozen=True)
class SemanticReport:
    status: str
    checks: tuple[SemanticCheck, ...]


def _unitary_part(circuit):
    """Use only after checking per-wire measurement terminality."""
    from qiskit import QuantumCircuit
    from ..circuits.normalization import bit_indices

    result = QuantumCircuit(circuit.num_qubits)
    result.global_phase = circuit.global_phase
    for item in circuit.data:
        if item.operation.name not in {"measure", "barrier"}:
            result.append(item.operation, bit_indices(circuit, item.qubits))
    return result


def _numerical_check(method, comparisons, limits):
    import numpy as np

    max_error = 0.0
    count = 0
    try:
        for left, right in comparisons:
            count += 1
            if left.shape != right.shape or not np.all(np.isfinite(left)) or not np.all(np.isfinite(right)):
                return SemanticCheck(method, "failed", "Invalid numerical result", comparisons=count)
            max_error = max(max_error, float(np.max(np.abs(left - right))))
            if not np.allclose(left, right, atol=limits.atol, rtol=limits.rtol):
                return SemanticCheck(method, "failed", "Numerical mismatch", max_error, count)
    except Exception as exc:
        return SemanticCheck(method, "unverified", f"{type(exc).__name__}: {exc}", max_error, count)
    return SemanticCheck(method, "passed", max_absolute_error=max_error, comparisons=count)


def _local_expansions(original, normalized, limits):
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator
    from ..circuits.normalization import bit_indices

    work = 0
    checked = 0
    for expansion in normalized.expansions:
        if checked >= limits.local_checks:
            break
        item = original.data[expansion.source_index]
        width = len(item.qubits)
        if width > limits.local_qubits or work + expansion.work > limits.max_work:
            continue
        checked += 1
        work += expansion.work
        before = QuantumCircuit(width)
        before.append(item.operation, range(width))
        after = QuantumCircuit(width)
        after.global_phase = expansion.phase
        local_ids = {q: i for i, q in enumerate(bit_indices(original, item.qubits))}
        circuit = normalized.circuit
        for child in circuit.data[expansion.output_start:expansion.output_stop]:
            qargs = [local_ids[q] for q in bit_indices(circuit, child.qubits)]
            after.append(child.operation, qargs)
        yield Operator(before).data, Operator(after).data


def _check_expansion_structure(original, normalized):
    """Validate all spans and retained operations before using numerical evidence."""
    from ..circuits.normalization import CircuitError, bit_indices, numeric, primitive_name

    def operation_record(circuit, item):
        return (item.operation.base_class, item.operation.name, bit_indices(circuit, item.qubits),
                bit_indices(circuit, item.clbits), tuple(numeric(param) for param in item.operation.params))

    target = normalized.circuit
    source_data, target_data = original.data, target.data
    spans = {}
    previous_index = -1
    phases = [numeric(original.global_phase)]
    for expansion in normalized.expansions:
        index, start, stop, work = (expansion.source_index, expansion.output_start,
                                    expansion.output_stop, expansion.work)
        if (any(isinstance(n, bool) or not isinstance(n, Integral) for n in (index, start, stop, work))
                or not previous_index < index < len(source_data)
                or not 0 <= start <= stop <= len(target_data)
                or work < stop - start + 1):
            raise CircuitError("invalid_expansion_span", f"Invalid or out-of-order expansion {expansion}")
        spans[index] = expansion
        previous_index = index
        phases.append(numeric(expansion.phase))

    position = 0
    work = len(source_data)
    for source_index, item in enumerate(source_data):
        expansion = spans.get(source_index)
        retain = item.operation.name in {"measure", "barrier"} or primitive_name(item.operation) is not None
        if retain == (expansion is not None):
            raise CircuitError("invalid_expansion_coverage", f"Incorrect expansion coverage at source index {source_index}")
        if expansion is not None:
            if position != expansion.output_start:
                raise CircuitError("expansion_order_changed", f"Unexpected span start at source index {source_index}")
            allowed = set(bit_indices(original, item.qubits))
            for output_index in range(position, expansion.output_stop):
                child = target_data[output_index]
                if primitive_name(child.operation) is None or child.clbits:
                    raise CircuitError("invalid_expansion_operation", f"Unexpected operation at output index {output_index}")
                if not allowed.issuperset(bit_indices(target, child.qubits)):
                    raise CircuitError("invalid_expansion_operands", f"Output index {output_index} uses wires outside its source gate")
            position = expansion.output_stop
            work += expansion.work - 1
        else:
            if position >= len(target_data) or operation_record(original, item) != operation_record(
                target, target_data[position]
            ):
                raise CircuitError("retained_operation_changed", f"Mismatch at source index {source_index}")
            position += 1
    if position != len(target_data):
        raise CircuitError("expansion_order_changed", "Unexpected trailing normalized instructions")
    # Match the phase reduction used by the target Qiskit circuit. The local
    # comparisons independently test each expansion's contribution.
    try:
        phase_error = abs(remainder((fsum(phases) % tau) - numeric(target.global_phase), tau))
    except OverflowError as exc:
        raise CircuitError("invalid_expansion_phase", "Expansion phase sum exceeds binary64 range") from exc
    return phase_error, work


def validate_normalization(original, normalized, limits=SemanticLimits()) -> SemanticReport:
    """Compare ordered readout/barriers and phase-sensitive unitary evolution.

    Measurements may precede gates on other wires. With no subsequent quantum
    operations on the measured wire, its readout commutes with those gates.
    """
    import numpy as np
    from qiskit.quantum_info import Operator, Statevector
    from ..circuits.canonical import canonical_bytes
    from ..circuits.normalization import (CircuitError, NormalizationLimits, NormalizedCircuit,
                                          bit_indices, check_static_source, normalize_circuit)

    evidence = normalized if isinstance(normalized, NormalizedCircuit) else None
    target = evidence.circuit if evidence is not None else normalized

    def directives(circuit):
        return [(item.operation.name, bit_indices(circuit, item.qubits), bit_indices(circuit, item.clbits))
                for item in circuit.data if item.operation.name in {"measure", "barrier"}]

    checks = []
    try:
        check_static_source(original)
        check_static_source(target)
        if (original.num_qubits, original.num_clbits) != (target.num_qubits, target.num_clbits):
            raise CircuitError("bit_counts_differ", "Qubit or classical-bit counts differ")
        if directives(original) != directives(target):
            raise CircuitError("directives_differ", "Ordered measurement destinations or barrier operands differ")
        if evidence is not None:
            phase_error, work = _check_expansion_structure(original, evidence)
    except CircuitError as exc:
        return SemanticReport("failed", (SemanticCheck("structure", "failed", f"{exc.code}: {exc}"),))

    checks.append(SemanticCheck("structure", "passed"))
    if evidence is not None:
        phase = SemanticCheck("phase_accounting", "passed" if phase_error <= limits.atol else "failed",
                              max_absolute_error=phase_error, comparisons=1)
        checks.append(phase)
        if phase.status == "failed":
            return SemanticReport("failed", tuple(checks))

    if evidence is not None and not evidence.expansions and original.global_phase == target.global_phase:
        checks.append(SemanticCheck("exact_structure", "passed"))
        return SemanticReport("passed_exact", tuple(checks))
    if evidence is None:
        try:
            identical = canonical_bytes(original) == canonical_bytes(target)
        except CircuitError:
            identical = False
        if identical:
            checks.append(SemanticCheck("exact_structure", "passed"))
            return SemanticReport("passed_exact", tuple(checks))

    complete_local = False
    if evidence is not None and evidence.expansions:
        total = len(evidence.expansions)
        local = _numerical_check("local_operator", _local_expansions(original, evidence, limits), limits)
        local = replace(local, expected_comparisons=total)
        if local.comparisons == 0 and local.status == "passed":
            local = replace(local, status="skipped", reason="No expansions fit the configured local limits")
        elif local.status == "passed" and local.comparisons < total:
            local = replace(local, status="sampled", reason="Checked a bounded subset of expansions")
        complete_local = local.status == "passed" and local.comparisons == total
    else:
        local = SemanticCheck("local_operator", "skipped", "No decomposition evidence supplied or needed")
    checks.append(local)
    if local.status == "failed":
        return SemanticReport("failed", tuple(checks))

    def finish_without_whole_circuit(reason):
        checks.append(SemanticCheck("whole_circuit", "skipped", reason))
        return SemanticReport("passed_compositional" if complete_local else "unverified", tuple(checks))

    width = original.num_qubits
    if width > max(limits.operator_qubits, limits.probe_qubits):
        return finish_without_whole_circuit("Circuit exceeds numerical qubit limits")

    # Preflight comparable untraced circuits using the same expansion budget.
    # Numerical operators below are formed from the original gates directly.
    bounded = NormalizationLimits(max_instructions=limits.max_work, max_expansion_steps=limits.max_work)
    try:
        if evidence is None:
            normalize_circuit(original, bounded)
            normalize_circuit(target, bounded)
        else:
            if max(work, len(target.data)) > limits.max_work:
                raise CircuitError("numerical_work_limit", "Circuit exceeds numerical instruction/work limits")
    except CircuitError as exc:
        return finish_without_whole_circuit(f"{exc.code}: {exc}")

    left, right = _unitary_part(original), _unitary_part(target)

    def operators():
        yield Operator(left).data, Operator(right).data

    def probes():
        size = 1 << width
        rng = np.random.default_rng(limits.seed)
        zero = np.zeros(size, dtype=complex)
        zero[0] = 1
        for index in range(limits.random_probes + 1):
            if index == 0:
                state = Statevector(zero)
            else:
                vector = rng.normal(size=size) + 1j * rng.normal(size=size)
                state = Statevector(vector / np.linalg.norm(vector))
            yield state.evolve(left).data, state.evolve(right).data

    if width <= limits.operator_qubits:
        numerical = _numerical_check("full_operator", operators(), limits)
        checks.append(numerical)
        if numerical.status == "passed":
            return SemanticReport("passed_operator", tuple(checks))
        if numerical.status == "failed":
            return SemanticReport("failed", tuple(checks))
    if complete_local:
        return finish_without_whole_circuit("Complete compositional verification available")
    if width <= limits.probe_qubits:
        numerical = _numerical_check("statevector_probes", probes(), limits)
        checks.append(numerical)
        if numerical.status == "passed":
            return SemanticReport("passed_probes", tuple(checks))
        if numerical.status == "failed":
            return SemanticReport("failed", tuple(checks))
    return SemanticReport("unverified", tuple(checks))
