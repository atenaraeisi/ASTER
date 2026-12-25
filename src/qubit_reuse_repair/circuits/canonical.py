"""Exact, ordered ASTER circuit serialization and legacy-environment interchange."""
from __future__ import annotations

from hashlib import sha256
import json

from .normalization import (POLICY_VERSION, CircuitError, bit_indices, check_static_source, numeric,
                            primitive_name, standard_gate_types)


def canonical_bytes(circuit) -> bytes:
    """Serialize a circuit in the normalized representation."""
    check_static_source(circuit)
    operations = []
    for item in circuit.data:
        operation = item.operation
        name = operation.name
        if name not in {"measure", "barrier"} and primitive_name(operation) is None:
            raise CircuitError("noncanonical_gate", name)
        operations.append([
            name, bit_indices(circuit, item.qubits), bit_indices(circuit, item.clbits),
            [numeric(param).hex() for param in operation.params],
        ])
    payload = {
        "policy": POLICY_VERSION,
        "qubits": circuit.num_qubits,
        "clbits": circuit.num_clbits,
        "global_phase": numeric(circuit.global_phase).hex(),
        "operations": operations,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def normalized_sha256(circuit) -> str:
    return sha256(canonical_bytes(circuit)).hexdigest()


def circuit_from_canonical(data: bytes):
    """Decode a trusted ASTER artifact into the current Qiskit environment."""
    from qiskit import QuantumCircuit

    payload = json.loads(data)
    if payload["policy"] != POLICY_VERSION:
        raise CircuitError("unknown_normalization_policy", str(payload["policy"]))
    circuit = QuantumCircuit(payload["qubits"], payload["clbits"])
    circuit.global_phase = float.fromhex(payload["global_phase"])
    for name, qargs, cargs, params in payload["operations"]:
        if name == "measure":
            circuit.measure(qargs[0], cargs[0])
        elif name == "barrier":
            circuit.barrier(*qargs)
        else:
            operation = standard_gate_types()[name](*(float.fromhex(value) for value in params))
            circuit.append(operation, qargs, cargs)
    if canonical_bytes(circuit) != data:
        raise CircuitError("invalid_canonical_artifact", "Circuit does not round-trip to the supplied representation")
    return circuit
