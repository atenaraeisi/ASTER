"""ASTER ingress for the T-04 adaptation of the community DeCross pass."""
from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
import json
import platform
from typing import Any

from ..circuits import CircuitError, normalized_sha256
from ..circuits.normalization import bit_indices
from ..compiler import StaticPlanMaterializer
from ..core import ReusePlan
from ..validity import ReuseValidityChecker
from ..validity.checker import active_qubits_from_circuit
from .chains import ExplicitChainsAdapter

UPSTREAM_URL = "https://github.com/qiskit-community/qiskit-qubit-reuse"
UPSTREAM_COMMIT = "57231666d8870083ef41bc341e8d5fd708d2cded"
ADAPTATION_COMMIT = "c36888a3398a68bdd0eceb342ad3e38bf005acc0"
ADAPTATION_VERSION = "0.0.2+aster.1"
WHEEL_SHA256 = "5a020669246992acb013a4ee822bed59278b1de15437fa2537b0a92b2989f3c6"
SCHEMA = "aster/decross-reuse-plan"
MODES = ("default", "normal", "dual")


@dataclass(frozen=True)
class DeCrossPlan:
    """Canonical ASTER plan and the ordered, native slot trace that produced it."""

    plan: ReusePlan
    full_width: int
    native_json: str
    native_circuit: Any = None

    def native_record(self) -> dict:
        return json.loads(self.native_json)


def _measurement_map(circuit):
    return [(*bit_indices(circuit, item.qubits), *bit_indices(circuit, item.clbits))
            for item in circuit.data if item.operation.name == "measure"]


def _source_record(circuit):
    digest = normalized_sha256(circuit)  # Also enforces ASTER's normalized, static input contract.
    declared = set(range(circuit.num_qubits))
    active = active_qubits_from_circuit(circuit)
    if not declared or active != declared:
        raise CircuitError("decross_inactive_wires",
                           f"DeCross requires every declared wire to be gate active. Inactive IDs: {sorted(declared - active)}")
    entries = _measurement_map(circuit)
    measured = {q for q, _ in entries}
    if len(entries) != len(measured) or len(entries) != len({c for _, c in entries}):
        raise CircuitError("decross_nonunique_readout", "DeCross requires distinct measured wires and classical destinations")
    if measured != declared:
        raise CircuitError("decross_incomplete_readout",
                           f"DeCross requires one terminal measurement per wire. Unmeasured IDs: {sorted(declared - measured)}")
    return {"normalized_sha256": digest, "declared_width": circuit.num_qubits,
            "classical_width": circuit.num_clbits, "measurements": [list(pair) for pair in sorted(entries)],
            "barrier_indices": [i for i, item in enumerate(circuit.data) if item.operation.name == "barrier"]}


def _layout_record(slots):
    return {"slots": slots, "logical_to_slot": {str(q): i for i, chain in enumerate(slots) for q in chain},
            "reuse_edges": [[a, b] for chain in slots for a, b in zip(chain, chain[1:])]}


class DeCrossAdapter:
    """Extract the adapted pass's allocation trace using its original modes."""

    name = "DeCross"
    _chains = ExplicitChainsAdapter(name)

    def __init__(self):
        import qiskit

        try:
            adapted_version = version("qiskit-qubit-reuse")
        except PackageNotFoundError as exc:
            raise RuntimeError("Install requirements-modern-reuse-generators.txt to enable DeCross") from exc
        if (platform.python_version(), qiskit.__version__, adapted_version) != ("3.12.10", "2.6.3", ADAPTATION_VERSION):
            raise RuntimeError("DeCross requires Python 3.12.10, Qiskit 2.6.3 and qiskit-qubit-reuse 0.0.2+aster.1")
        self.provenance = {
            "upstream_repository": UPSTREAM_URL, "upstream_commit": UPSTREAM_COMMIT,
            "adaptation_commit": ADAPTATION_COMMIT, "adaptation_version": adapted_version,
            "pinned_wheel_sha256": WHEEL_SHA256, "license": "Apache-2.0",
            "python": platform.python_version(), "qiskit": qiskit.__version__, "rustworkx": version("rustworkx"),
            "default_strategy": "narrower_of_normal_and_dual", "default_tie_break": "normal",
        }

    def circuit_spec(self, source_circuit):
        return self._chains.circuit_spec(source_circuit)

    def _checked_plan(self, source, slots, width):
        plan = self._chains.to_common(source, slots)
        verdict = ReuseValidityChecker(source, require_terminal_measurement=True).validate(plan, target_width=width)
        if not verdict.is_valid or verdict.full_width != width:
            raise ValueError(f"DeCross plan violates ASTER validity or native width: {verdict.reason}")
        return plan

    def generate(self, source_circuit, *, mode: str = "default") -> DeCrossPlan:
        from qiskit.transpiler import PassManager
        from qiskit_qubit_reuse.qubit_reuse import QubitReuse

        if mode not in MODES:
            raise ValueError(f"Unknown DeCross mode {mode!r}")
        source = _source_record(source_circuit)
        # The T-04 bridge uses the direct transformation and its explicit allocation trace.
        manager = PassManager([QubitReuse(None, mode)])
        native = manager.run(source_circuit)
        chains = manager.property_set.get("reuse_chains")
        if not chains or len(chains) != native.num_qubits:
            raise ValueError("Missing or inconsistent DeCross allocation trace")
        slots = [list(chain) for chain in chains]
        layout = _layout_record(slots)
        plan = self._checked_plan(source_circuit, slots, native.num_qubits)
        expected_readout = sorted((layout["logical_to_slot"][str(q)], c) for q, c in source["measurements"])
        if (native.num_clbits != source["classical_width"] or native.cregs != source_circuit.cregs
                or sorted(_measurement_map(native)) != expected_readout
                or native.count_ops().get("reset", 0) != len(plan.reuse_edges)):
            raise ValueError("DeCross native readout or reset count disagrees with the allocation trace")
        record = {"schema": SCHEMA, "schema_version": 1, "generator": self.provenance, "mode": mode,
                  "source": source, "layout": layout, "active_width": plan.active_width,
                  "full_width": native.num_qubits, "plan_signature": plan.signature}
        return DeCrossPlan(plan, native.num_qubits, json.dumps(record, sort_keys=True, allow_nan=False), native)

    def import_plan(self, source_circuit, native_json: str) -> DeCrossPlan:
        record = json.loads(native_json)
        if (not isinstance(record, dict) or record.get("schema") != SCHEMA
                or type(record.get("schema_version")) is not int or record["schema_version"] != 1
                or record.get("generator") != self.provenance or record.get("mode") not in MODES):
            raise ValueError("Unsupported DeCross plan format or generator provenance")
        if record["source"] != _source_record(source_circuit):
            raise ValueError("DeCross plan source does not match the normalized circuit")
        width = record["full_width"]
        slots = record["layout"]["slots"]
        if type(width) is not int or record["layout"] != _layout_record(slots):
            raise ValueError("DeCross layout disagrees with its width or ordered chains")
        plan = self._checked_plan(source_circuit, slots, width)
        if (type(record["active_width"]) is not int or record["active_width"] != plan.active_width
                or record["plan_signature"] != plan.signature):
            raise ValueError("DeCross layout disagrees with the canonical ASTER plan")
        return DeCrossPlan(plan, width, native_json)

    def to_common(self, source_circuit, native_json: str) -> ReusePlan:
        return self.import_plan(source_circuit, native_json).plan

    def materialize(self, source_circuit, plan: ReusePlan):
        return StaticPlanMaterializer(source_circuit, require_terminal_measurement=True).materialize(plan).circuit
