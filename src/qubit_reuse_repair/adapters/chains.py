"""Explicit chain-format ingress for GidNET / CaQR / DQCC outputs.

An adapter does NOT infer native compiler semantics or qubit-ID remapping.
Callers must export ordered reuse chains and supply native->logical IDs if
necessary. Materialization is delegated to a SAME-PATH compiler callback.
"""
from __future__ import annotations
from dataclasses import dataclass
from threading import Lock
from typing import Any, Callable, Mapping
from ..core import CircuitSpec, ReusePlan
from ..validity.checker import active_qubits_from_circuit

_CAQR_IO_LOCK = Lock()


@dataclass(frozen=True)
class ExplicitChainsAdapter:
    name: str
    native_to_logical: Mapping[int, int] | None = None
    compile_plan: Callable[[Any, ReusePlan], Any] | None = None

    def circuit_spec(self, source_circuit: Any) -> CircuitSpec:
        return CircuitSpec(source_circuit.num_qubits, active_qubits_from_circuit(source_circuit))

    def to_common(self, source_circuit: Any, native_plan: Any) -> ReusePlan:
        if isinstance(native_plan, ReusePlan):
            candidate = native_plan
        else:
            if isinstance(native_plan, Mapping):
                if set(native_plan) != {'chains'}:
                    raise ValueError('Only an explicit {"chains": ...} representation is supported')
                native_plan = native_plan['chains']
            if isinstance(native_plan, (str, bytes)):
                raise TypeError('Use ReusePlan.from_json for a JSON string')
            if self.native_to_logical is None:
                candidate = ReusePlan.from_chains(native_plan)
            else:
                chains = []
                for chain in native_plan:
                    converted = []
                    for qubit in chain:
                        if qubit not in self.native_to_logical:
                            raise ValueError(f'Missing native-to-logical mapping for {qubit!r}')
                        converted.append(self.native_to_logical[qubit])
                    chains.append(converted)
                candidate = ReusePlan.from_chains(chains)
        self.circuit_spec(source_circuit).check_plan_integrity(candidate)
        return candidate

    def materialize(self, source_circuit: Any, plan: ReusePlan) -> Any:
        if self.compile_plan is None:
            raise NotImplementedError(f'{self.name} native dynamic materializer not configured')
        self.circuit_spec(source_circuit).check_plan_integrity(plan)
        return self.compile_plan(source_circuit, plan)


class GidNETChainsAdapter(ExplicitChainsAdapter):
    def __init__(self, **kwargs): super().__init__('GidNET', **kwargs)


class CaQRChainsAdapter(ExplicitChainsAdapter):
    def __init__(self, **kwargs): super().__init__('CaQR', **kwargs)

    def complete_chains(self, source_circuit: Any, native_chains) -> ReusePlan:
        """Complete CaQR's partial chain output with gate-active singletons."""
        active = self.circuit_spec(source_circuit).active_qubits
        chains = [list(chain) for chain in native_chains]
        covered = {q for chain in chains for q in chain}
        native_ids = active
        if self.native_to_logical is not None:
            reverse = {logical: native for native, logical in self.native_to_logical.items()
                       if logical in active}
            if reverse.keys() != active:
                raise ValueError("CaQR mapping must cover all active logical IDs")
            native_ids = set(reverse.values())
        chains.extend([q] for q in sorted(native_ids - covered))
        return self.to_common(source_circuit, chains)

    def generate(self, source_circuit: Any, qs_module: Any, *, target_qubits: int | None = None,
                 weight1: float = 1, weight2: float = 1) -> ReusePlan:
        """Run reference QS-CaQR with in-memory input and capture its native map.

        The caller supplies the reference caqr.modes.qs module. Run in an
        isolated legacy worker if that module is also used by other callers.
        Returned plans still require the ASTER validity checker.
        """
        import qiskit

        if qiskit.__version__ != "0.45.3":
            raise RuntimeError("Reference QS-CaQR requires Qiskit 0.45.3 for legacy c_if and bit APIs")
        # Reference QS uses both circuit-wide indices and Qubit.index. A flat
        # register gives them the same meaning while preserving logical IDs.
        from qiskit import QuantumCircuit
        from ..circuits.normalization import bit_indices, check_static_source

        check_static_source(source_circuit)
        circuit = QuantumCircuit(source_circuit.num_qubits, source_circuit.num_clbits)
        circuit.global_phase = source_circuit.global_phase
        for item in source_circuit.data:
            circuit.append(item.operation, bit_indices(source_circuit, item.qubits),
                           bit_indices(source_circuit, item.clbits))

        captured = {}

        def capture(_circuit, _input_argument, native_map):
            captured["chains"] = [[head, *tail] for head, tail in native_map.items()]

        with _CAQR_IO_LOCK:
            get_circuit, output_qasm = qs_module.get_circuit, qs_module.output_qasm
            try:
                qs_module.get_circuit = lambda _: circuit
                qs_module.output_qasm = capture
                qs_module.run_qs_caqr("aster_in_memory", 0, weight1, weight2, target_qubits=target_qubits)
            finally:
                qs_module.get_circuit, qs_module.output_qasm = get_circuit, output_qasm

        # Reference QS reports declared logical IDs. Optional remapping only
        # applies to callers importing explicit native chain files.
        if "chains" not in captured:
            raise RuntimeError("Reference QS-CaQR did not emit its reuse map")
        return CaQRChainsAdapter().complete_chains(source_circuit, captured["chains"])


class DQCCChainsAdapter(ExplicitChainsAdapter):
    def __init__(self, **kwargs): super().__init__('DQCC', **kwargs)
