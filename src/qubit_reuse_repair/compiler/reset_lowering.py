"""Canonical reset lowering for Qiskit 0.45.x depth-parity measurements.

A reset is represented as a computational-basis measurement followed by a
classically conditioned X.  When the immediately preceding state of the same
wire is already known from a measurement whose classical bit has not been
overwritten, that measurement result is reused; otherwise a private auxiliary
classical bit is allocated.  This module is for depth/feature normalization,
not for replacing reset in the executable dynamic circuit.
"""
from __future__ import annotations

from typing import Any


def lower_resets_to_measure_x(circuit: Any):
    """Return a copy with each reset lowered to measure + conditional X.

    Preserves quantum/classical registers, global phase, metadata, operation
    order, and existing classical destinations.  Auxiliary register names are
    chosen to avoid collisions with registers already present in ``circuit``.
    """
    from qiskit import ClassicalRegister, QuantumCircuit

    out = QuantumCircuit(*circuit.qregs, *circuit.cregs)
    out.global_phase = circuit.global_phase
    out.metadata = dict(circuit.metadata or {})

    last_measure: dict[int, Any] = {}
    clbit_owner: dict[int, int] = {}
    reset_count = sum(1 for item in circuit.data if item.operation.name == "reset")
    aux = None
    next_aux = 0
    existing_names = {reg.name for reg in circuit.cregs}
    aux_name = "_aster_reset_aux"
    suffix = 0
    while aux_name in existing_names:
        suffix += 1
        aux_name = f"_aster_reset_aux_{suffix}"

    for item in circuit.data:
        op = item.operation
        qargs = list(item.qubits)
        cargs = list(item.clbits)
        qids = [circuit.find_bit(q).index for q in qargs]

        if op.name == "measure":
            qi = qids[0]
            ci = circuit.find_bit(cargs[0]).index
            old_bit = last_measure.pop(qi, None)
            if old_bit is not None:
                old_ci = out.find_bit(old_bit).index
                if clbit_owner.get(old_ci) == qi:
                    clbit_owner.pop(old_ci, None)
            previous_owner = clbit_owner.pop(ci, None)
            if previous_owner is not None:
                last_measure.pop(previous_owner, None)
            out.append(op.copy(), qargs, cargs)
            last_measure[qi] = out.clbits[ci]
            clbit_owner[ci] = qi
            continue

        if op.name == "reset":
            qi = qids[0]
            cbit = last_measure.pop(qi, None)
            if cbit is not None:
                ci = out.find_bit(cbit).index
                if clbit_owner.get(ci) == qi:
                    clbit_owner.pop(ci, None)
            if cbit is None:
                if aux is None:
                    aux = ClassicalRegister(max(reset_count, 1), aux_name)
                    out.add_register(aux)
                if next_aux >= len(aux):
                    raise AssertionError("reset auxiliary-bit allocation overflow")
                cbit = aux[next_aux]
                next_aux += 1
                out.measure(qargs[0], cbit)
            out.x(qargs[0]).c_if(cbit, 1)
            # The wire is now known to be |0>; no earlier measurement can be
            # reused for a later reset unless a fresh measurement occurs.
            continue

        out.append(op.copy(), qargs, cargs)
        for qi in qids:
            old_bit = last_measure.pop(qi, None)
            if old_bit is not None:
                old_ci = out.find_bit(old_bit).index
                if clbit_owner.get(old_ci) == qi:
                    clbit_owner.pop(old_ci, None)

    out.metadata = dict(out.metadata or {})
    out.metadata["aster_reset_lowering"] = {
        "method": "measure_then_conditional_x",
        "version": 1,
        "source_reset_count": reset_count,
        "auxiliary_measurement_count": next_aux,
    }
    return out
