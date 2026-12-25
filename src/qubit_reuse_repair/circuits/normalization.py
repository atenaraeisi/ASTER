"""Versioned, hardware-independent expansion into visible one- and two-qubit gates."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math
from numbers import Real
from time import monotonic
from typing import Any

from ..validity.checker import _supported_circuit

POLICY_VERSION = "aster-static-v1"

# Each key identifies a Qiskit standard gate class and its closed-control form.
# Arbitrary Gate objects with the same name still go through their definitions.
_STANDARD_GATES = {
    "id": "IGate", "x": "XGate", "y": "YGate", "z": "ZGate", "h": "HGate",
    "s": "SGate", "sdg": "SdgGate", "t": "TGate", "tdg": "TdgGate",
    "sx": "SXGate", "sxdg": "SXdgGate", "p": "PhaseGate", "r": "RGate",
    "rx": "RXGate", "ry": "RYGate", "rz": "RZGate",
    "u": "UGate", "u1": "U1Gate", "u2": "U2Gate", "u3": "U3Gate",
    "ch": "CHGate", "cx": "CXGate", "cy": "CYGate", "cz": "CZGate",
    "cs": "CSGate", "csdg": "CSdgGate", "csx": "CSXGate", "cp": "CPhaseGate",
    "crx": "CRXGate", "cry": "CRYGate", "crz": "CRZGate",
    "cu": "CUGate", "cu1": "CU1Gate", "cu3": "CU3Gate",
    "dcx": "DCXGate", "ecr": "ECRGate", "iswap": "iSwapGate", "swap": "SwapGate",
    "rxx": "RXXGate", "ryy": "RYYGate", "rzz": "RZZGate", "rzx": "RZXGate",
}


class CircuitError(ValueError):
    """Machine-readable failure code paired with a diagnostic."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class NormalizationLimits:
    max_instructions: int = 50_000
    max_depth: int = 32
    max_expansion_steps: int = 200_000
    max_seconds: float = 15.0

    def __post_init__(self):
        if self.max_instructions < 1 or self.max_expansion_steps < 1 or not 0 <= self.max_depth <= 100:
            raise ValueError("Instruction and work limits must be positive, with depth in [0, 100]")
        if not math.isfinite(self.max_seconds) or self.max_seconds <= 0:
            raise ValueError("Normalization time limit must be finite and positive")


@dataclass(frozen=True)
class CircuitMetrics:
    instructions: int
    gates: int
    two_qubit_operations: int
    logical_depth: int


@dataclass(frozen=True)
class Expansion:
    source_index: int
    output_start: int
    output_stop: int
    phase: float
    work: int


@dataclass(frozen=True)
class NormalizedCircuit:
    circuit: Any
    original_metrics: CircuitMetrics
    normalized_metrics: CircuitMetrics
    expansions: tuple[Expansion, ...]


@lru_cache(maxsize=1)
def standard_gate_types() -> dict[str, type]:
    from qiskit.circuit import library
    return {name: getattr(library, cls) for name, cls in _STANDARD_GATES.items()}


def primitive_name(operation) -> str | None:
    name = operation.name
    if standard_gate_types().get(name) is not operation.base_class:
        return None
    if operation.num_qubits not in (1, 2) or operation.num_clbits:
        return None
    controls = getattr(operation, "num_ctrl_qubits", 0)
    if controls and operation.ctrl_state != (1 << controls) - 1:
        return None
    return name


def numeric(value: Any) -> float:
    from qiskit.circuit import ParameterExpression

    if isinstance(value, ParameterExpression):
        if value.parameters:
            raise CircuitError("unbound_parameters", str(value))
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise CircuitError("unsupported_parameter", str(value)) from exc
    if isinstance(value, bool) or not isinstance(value, Real):
        raise CircuitError("unsupported_parameter", f"Expected a real numeric scalar, got {type(value).__name__}")
    try:
        converted = float(value)
    except OverflowError as exc:
        raise CircuitError("unsupported_parameter", "Numeric value exceeds binary64 range") from exc
    if not math.isfinite(converted) or converted != value:
        raise CircuitError("unsupported_parameter", "Numeric value is not a finite, exactly representable binary64 scalar")
    return converted or 0.0


def bit_indices(circuit, bits) -> tuple[int, ...]:
    return tuple(circuit.find_bit(bit).index for bit in bits)


def circuit_metrics(circuit) -> CircuitMetrics:
    from qiskit.circuit import Gate

    gates = two_qubit = 0
    for item in circuit.data:
        if isinstance(item.operation, Gate):
            gates += 1
            two_qubit += len(item.qubits) == 2
    return CircuitMetrics(len(circuit.data), gates, two_qubit, int(circuit.depth() or 0))


def check_static_source(circuit) -> None:
    """Apply ASTER's per-wire terminality and the ingestion-specific static rules."""
    from qiskit.circuit import Barrier, Gate, Measure

    if circuit.num_parameters:
        raise CircuitError("unbound_parameters", "Circuit has unbound parameters")
    if getattr(circuit, "num_vars", 0) or getattr(circuit, "num_stretches", 0):
        raise CircuitError("unsupported_classical_storage", "Runtime classical variables or stretches")
    if circuit.layout is not None:
        raise CircuitError("unsupported_physical_layout", "Source uses physical qubits or has a transpiler layout")
    if getattr(circuit, "calibrations", None):
        raise CircuitError("unsupported_calibrations", "Calibrated instructions are outside the static contract")
    issue = _supported_circuit(circuit)
    if issue is not None:
        raise CircuitError(issue.reason, str(dict(issue.details)))
    numeric(circuit.global_phase)
    for item in circuit.data:
        op = item.operation
        expected = {"measure": Measure, "barrier": Barrier}.get(op.name, Gate)
        if not isinstance(op, expected) or (item.clbits and expected is not Measure):
            raise CircuitError("unsupported_instruction", op.name)


def normalize_circuit(
    circuit: Any, limits: NormalizationLimits = NormalizationLimits(),
) -> NormalizedCircuit:
    """Expand definitions in place in the instruction stream, retaining barriers."""
    from qiskit.circuit import Gate
    from qiskit.circuit.library import GlobalPhaseGate

    deadline = monotonic() + limits.max_seconds

    def check_time() -> None:
        if monotonic() >= deadline:
            raise CircuitError("normalization_timeout", "Cooperative normalization time limit exceeded")

    if len(circuit.data) > limits.max_expansion_steps:
        raise CircuitError("expansion_work_limit", "Source exceeds expansion work limit")
    check_static_source(circuit)
    original_metrics = circuit_metrics(circuit)
    check_time()
    normalized = circuit.copy_empty_like()
    normalized.global_phase = 0
    steps = 0
    expansions = []
    total_phases = [numeric(circuit.global_phase)]

    def emit(op, qids, cids=()):
        if len(normalized.data) >= limits.max_instructions:
            raise CircuitError("instruction_limit", f"Exceeded {limits.max_instructions} normalized instructions")
        normalized.append(op, [normalized.qubits[q] for q in qids],
                          [normalized.clbits[c] for c in cids])

    def expand(op, qids, depth, ancestors, phases):
        nonlocal steps
        steps += 1
        check_time()
        if steps > limits.max_expansion_steps:
            raise CircuitError("expansion_work_limit", f"Exceeded {limits.max_expansion_steps} visited instructions")
        if depth > limits.max_depth:
            raise CircuitError("decomposition_depth_limit", f"Exceeded depth {limits.max_depth} at {op.name}")
        if id(op) in ancestors:
            raise CircuitError("recursive_definition", op.name)
        if (not isinstance(op, Gate) or op.num_qubits != len(qids) or op.num_clbits
                or getattr(op, "condition", None) is not None):
            raise CircuitError("unsupported_definition_instruction", op.name)
        params = tuple(numeric(param) for param in op.params)
        if op.base_class is GlobalPhaseGate:
            # A GlobalPhaseGate can store an unreduced angle, whereas a
            # QuantumCircuit phase is reduced modulo 2*pi by Qiskit.
            phase = params[0]
            phases.append(math.atan2(math.sin(phase), math.cos(phase)) if abs(phase) > math.tau else phase)
            return
        if primitive_name(op) is not None:
            emit(op, qids)
            return
        try:
            definition = op.definition
        except RecursionError as exc:
            raise CircuitError("recursive_definition", op.name) from exc
        except Exception as exc:
            raise CircuitError("unsupported_definition", f"{op.name}: {exc}") from exc
        check_time()
        if definition is None:
            raise CircuitError("opaque_gate", op.name)
        if definition.num_clbits or definition.num_qubits != len(qids):
            raise CircuitError("unsupported_definition", f"Incompatible definition operands for {op.name}")
        if definition.num_parameters:
            raise CircuitError("unbound_parameters", op.name)
        phases.append(numeric(definition.global_phase))
        for child in definition.data:
            child_qids = tuple(qids[i] for i in bit_indices(definition, child.qubits))
            expand(child.operation, child_qids, depth + 1, ancestors | {id(op)}, phases)

    for index, item in enumerate(circuit.data):
        check_time()
        op = item.operation
        qids = bit_indices(circuit, item.qubits)
        if op.name in {"measure", "barrier"}:
            steps += 1
            if steps > limits.max_expansion_steps:
                raise CircuitError("expansion_work_limit", f"Exceeded {limits.max_expansion_steps} visited instructions")
            emit(op, qids, bit_indices(circuit, item.clbits))
        else:
            start = len(normalized.data)
            before_steps = steps
            phases = []
            expand(op, qids, 0, frozenset(), phases)
            if primitive_name(op) is None:
                phase = math.fsum(phases)
                total_phases.append(phase)
                expansions.append(Expansion(index, start, len(normalized.data), phase, steps - before_steps))
    normalized.global_phase = math.fsum(total_phases)
    metrics = circuit_metrics(normalized)
    check_time()
    return NormalizedCircuit(normalized, original_metrics, metrics, tuple(expansions))
