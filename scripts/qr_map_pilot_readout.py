"""Exact ideal readout for the wide-source, narrow-route pilot case."""
from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit import Gate
from qiskit.quantum_info import Operator, Statevector

from qubit_reuse_repair.circuits.normalization import bit_indices, check_static_source

MAX_TERMINAL_QUBITS = 14
MAX_DYNAMIC_QUBITS = 4
MAX_READOUT_BITS = 14


def _distribution(probabilities, measured, bits):
    if set(measured) != set(bits):
        raise ValueError("Selected output bits must each be measured once")
    if (not np.all(np.isfinite(probabilities)) or np.min(probabilities) < -1e-10
            or abs(float(np.sum(probabilities)) - 1.0) > 1e-10):
        raise ValueError("Invalid exact readout probability mass")
    positions = [measured.index(bit) for bit in bits]
    return {tuple((i >> position) & 1 for position in positions): max(0.0, float(p))
            for i, p in enumerate(probabilities)}


def terminal_distribution(circuit, bits):
    """Evolve one statevector and project terminal readouts into classical-bit order."""
    if circuit.num_qubits > MAX_TERMINAL_QUBITS:
        raise ValueError("Terminal readout qubit limit exceeded")
    check_static_source(circuit)
    unitary = QuantumCircuit(circuit.num_qubits, global_phase=circuit.global_phase)
    measured = {}
    for item in circuit.data:
        qs = bit_indices(circuit, item.qubits)
        if item.operation.name == "measure":
            (clbit,) = bit_indices(circuit, item.clbits)
            if clbit in measured or qs[0] in measured.values():
                raise ValueError("Terminal readouts must use distinct wires and destinations")
            measured[clbit] = qs[0]
        elif item.operation.name != "barrier":
            unitary.append(item.operation, qs)
    if not set(bits) <= measured.keys():
        raise ValueError("Missing selected terminal readout")
    prob = Statevector.from_instruction(unitary).probabilities([measured[bit] for bit in bits])
    return _distribution(prob, bits, bits)


def dynamic_distribution(circuit, bits):
    """Evolve unnormalized density matrices indexed by selected measurement outcomes.

    An unused measurement dephases its wire. Reset adds the two diagonal
    blocks of that wire into the zero block. Neither operation creates an
    output branch. No numerical pruning or sampling is used.
    """
    if circuit.num_qubits > MAX_DYNAMIC_QUBITS or len(bits) > MAX_READOUT_BITS:
        raise ValueError("Dynamic readout qubit or output-bit limit exceeded")
    dim = 1 << circuit.num_qubits
    basis = np.arange(dim)
    states = np.zeros((1, dim, dim), dtype=complex)
    states[0, 0, 0] = 1
    identity = Operator(np.eye(dim))
    measured = []
    for item in circuit.data:
        op = item.operation
        qs = bit_indices(circuit, item.qubits)
        if getattr(op, "condition", None) is not None:
            raise ValueError("Conditional operations are unsupported by the density audit")
        if op.name == "barrier":
            continue
        if op.name in {"measure", "reset"}:
            (q,) = qs
            is_zero = (basis & (1 << q)) == 0
            if op.name == "reset":
                zero, one = basis[is_zero], basis[~is_zero]
                states[:, zero[:, None], zero] += states[:, one[:, None], one]
                states[:, one, :] = 0
                states[:, :, one] = 0
                continue
            (clbit,) = bit_indices(circuit, item.clbits)
            low, high = np.outer(is_zero, is_zero), np.outer(~is_zero, ~is_zero)
            if clbit in bits:
                if clbit in measured:
                    raise ValueError("The density audit requires single-write output bits")
                states = np.concatenate((states * low, states * high))
                measured.append(clbit)
            else:
                states *= low | high
        elif isinstance(op, Gate) and not item.clbits:
            matrix = identity.compose(Operator(op), qargs=qs).data
            states = matrix @ states @ matrix.conj().T
        else:
            raise ValueError(f"Unsupported density-audit operation: {op.name}")
    return _distribution(np.trace(states, axis1=1, axis2=2).real, measured, bits)
