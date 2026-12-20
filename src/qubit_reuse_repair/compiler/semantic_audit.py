"""Bounded exact classical-readout audit, not a proof or a routing simulator."""
from __future__ import annotations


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
    branches = [(1., Statevector.from_label('0' * n), (0,) * circuit.num_clbits)]
    indices = np.arange(2 ** n)
    for item in circuit.data:
        op = item.operation
        if op.name == 'barrier':
            continue
        qargs = [circuit.find_bit(q).index for q in item.qubits]
        cargs = [circuit.find_bit(c).index for c in item.clbits]
        condition = getattr(op, 'condition', None)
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
                if condition is not None:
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
