"""Exact classical readout and a separate unmeasured-output state audit."""
from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import DensityMatrix, Kraus, Statevector, partial_trace

from qr_map_pilot_readout import MAX_DYNAMIC_QUBITS, dynamic_distribution, terminal_distribution
from run_qr_map_pilot import ATOL, MAX_QUBITS, branch_distribution
from qubit_reuse_repair.circuits.normalization import bit_indices

MAX_MIXED_QUBITS = 8
MAX_QUANTUM_OUTPUTS = 8


def readout_distribution(circuit, bits):
    destinations = [bit_indices(circuit, item.clbits)[0] for item in circuit.data
                    if item.operation.name == "measure"]
    if sorted(destinations) != list(bits):
        raise RuntimeError("Emitted measurement destinations differ from the source")
    physical = QuantumCircuit(circuit.num_qubits, circuit.num_clbits).compose(circuit)
    if not physical.count_ops().get("reset"):
        try:
            return terminal_distribution(physical, bits)
        except ValueError:
            pass  # A routed wire may carry another lifetime after a measurement.
    if physical.num_qubits <= MAX_DYNAMIC_QUBITS:
        return dynamic_distribution(physical, bits)
    return branch_distribution(physical, bits)


def quantum_marginal(circuit, keep):
    """Evolve from zero, sum over readouts, and order outputs by logical ID."""
    n = circuit.num_qubits
    if n > MAX_QUBITS or len(keep) > MAX_QUANTUM_OUTPUTS or len(set(keep)) != len(keep):
        raise ValueError("Unmeasured-output audit width or output mapping exceeds its limits")
    relevant = set(keep)
    operations = []
    for item in reversed(circuit.data):
        name = item.operation.name
        qargs = bit_indices(circuit, item.qubits)
        # With no feed-forward, a terminal measurement on a traced-out wire
        # cannot affect the reduced quantum state. Keep internal dephasing.
        if name == "barrier" or (name == "measure" and qargs[0] not in relevant):
            continue
        operations.append((item.operation, qargs))
        relevant.update(qargs)
    touched = set()
    state = Statevector.from_int(0, dims=(2,) * n)
    for operation, qargs in reversed(operations):
        name = operation.name
        if name == "reset" and qargs[0] not in touched:
            continue  # Native initialization of an untouched zero wire.
        if name in {"reset", "measure"}:
            if n > MAX_MIXED_QUBITS:
                raise ValueError(f"Mixed-state audit limited to {MAX_MIXED_QUBITS} qubits")
            if isinstance(state, Statevector):
                state = DensityMatrix(state)
            if name == "reset":
                state = state.reset(qargs)
            else:
                state = state.evolve(Kraus([np.diag([1, 0]), np.diag([0, 1])]), qargs)
        else:
            state = state.evolve(operation, qargs)
        touched.update(qargs)
    reduced = partial_trace(state, sorted(set(range(n)) - set(keep))).data
    if keep == sorted(keep):
        return reduced
    axes = [sorted(keep, reverse=True).index(q) for q in reversed(keep)]
    k = len(keep)
    return reduced.reshape((2,) * (2 * k)).transpose(axes + [k + i for i in axes]).reshape(reduced.shape)


def quantum_readout(circuit, reference, logical_ids, slots):
    if not logical_ids:
        return {"status": "not_applicable", "reason": "All declared wires are measured"}
    if reference is None:
        return {"status": "unverified", "reason": "No reference quantum marginal"}
    try:
        physical = [slots[q] for q in logical_ids]
        layout = circuit.layout
        if layout is not None:
            final = layout.final_index_layout(filter_ancillas=True)
            physical = [final[q] for q in physical]
        error = float(np.max(np.abs(reference - quantum_marginal(circuit, physical))))
    except ValueError as exc:
        return {"status": "unverified", "reason": str(exc)}
    return {"status": "passed" if error <= ATOL else "failed", "max_absolute_error": error,
            "method": "all_zero_unconditioned_reduced_density_matrix"}
