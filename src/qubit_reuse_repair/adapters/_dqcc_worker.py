"""Private same-environment bridge to the pinned DQCC Circuit API."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from math import atan2, cos, fsum, pi, sin, tau
from pathlib import Path
import sys

import networkx as nx
from qiskit import QuantumCircuit, qpy

from ..circuits import CircuitError, circuit_from_canonical
from ..circuits.normalization import bit_indices, numeric
from .dqcc import METHOD, _source_record

SINGLE = frozenset("id h x y z s t rx ry rz".split())
DOUBLE = frozenset("ch cx cy cz crx cry crz swap".split())
Z_PHASES = {"sdg": -pi / 2, "tdg": -pi / 4}
X_PHASES = {"sx": pi / 2, "sxdg": -pi / 2}


def load_reference(checkout):
    sys.path.insert(0, str(checkout))
    from quantum import circuit

    if Path(circuit.__file__).resolve() != (checkout / "quantum/circuit.py").resolve():
        raise RuntimeError("DQCC worker did not import the pinned source")
    return circuit.Circuit


def _sum_phases(phases):
    return fsum(atan2(sin(angle), cos(angle)) if abs(angle) > tau else angle for angle in phases) % tau


def to_native(source, circuit_type, info):
    """Use native instructions in original dependency order with dense wire indices."""
    dense = {logical: index for index, logical in enumerate(info["native_index_to_logical"])}
    native = circuit_type()
    phases = [numeric(source.global_phase)]
    for item in source.data:
        name = item.operation.name
        if name == "barrier":
            continue
        qs = [dense[q] for q in bit_indices(source, item.qubits)]
        params = [numeric(value) for value in item.operation.params]
        if name in SINGLE:
            getattr(native, name)(qs[0], *params)
        elif name in DOUBLE:
            getattr(native, name)(qs, *params)
        elif name == "measure":
            (c,) = bit_indices(source, item.clbits)
            native.measure(qs[0], mid=f"c{c}")
        elif name in {"u", "u2", "u3"}:
            theta, phi, lam = [pi / 2, *params] if name == "u2" else params
            native.u3(qs[0], theta, phi, lam)
            phases.extend((phi / 2, lam / 2))
        elif name in {"p", "u1"} or name in Z_PHASES:
            angle = params[0] if params else Z_PHASES[name]
            native.rz(qs[0], angle)
            phases.append(angle / 2)
        elif name in X_PHASES:
            angle = X_PHASES[name]
            native.rx(qs[0], angle)
            phases.append(angle / 2)
        elif name == "r":
            theta, phi = params
            native.rz(qs[0], -phi)
            native.rx(qs[0], theta)
            native.rz(qs[0], phi)
        else:
            raise CircuitError("dqcc_unsupported_gate", f"No supported DQCC encoding for normalized gate {name!r}")
    native.output_ids = [f"c{c}" for _, c in sorted(info["measurements"], key=lambda pair: pair[1])]
    return native, _sum_phases(phases)


def from_native(native, info, phase, slot_by_logical):
    """Decode DQCC's actual ordered gate history, including its native resets."""
    circuit = QuantumCircuit(native.width + len(info["inactive_qubits"]), info["classical_width"])
    phases = [phase]
    readouts = {f"c{c}": (slot_by_logical[q], c) for q, c in info["measurements"]}
    seen = set()
    for gate in native.gate_history:
        name, qs = gate["name"], gate["which_qubit"]
        if name == "r" and gate.get("matrix") is None:
            circuit.reset(qs[0])
        elif name == "m":
            if (gate["mid"] in seen or gate["basis"] != {"angle": 0, "plane": "YZ", "domain_s": [], "domain_t": []}):
                raise ValueError("unexpected DQCC measurement basis or repeated output")
            slot, destination = readouts[gate["mid"]]
            if qs != [slot]:
                raise ValueError("DQCC measurement no longer follows its logical lifetime")
            circuit.measure(slot, destination)
            seen.add(gate["mid"])
        elif name == "u3":
            theta, phi, lam = gate["angles"]
            circuit.u(theta, phi, lam, qs[0])
            phases.extend((-phi / 2, -lam / 2))
        elif name in SINGLE or name in DOUBLE:
            angles = [gate["angle"]] if "angle" in gate else []
            getattr(circuit, name)(*angles, *qs)
        else:
            raise ValueError(f"unexpected DQCC operation {name!r}")
    if seen != readouts.keys():
        raise ValueError("DQCC lost a classical output")
    circuit.global_phase = _sum_phases(phases)
    return circuit


def capture_type(reference):
    class CapturingCircuit(reference):
        def to_dag(self, reset=True, draw=False):
            graph, roots, terminals = super().to_dag(reset=reset, draw=draw)
            self.roots = tuple(roots)
            self.terminals = tuple(terminals)
            return graph, roots, terminals

        def _reorder_by_dag(self, graph, new_edges):
            # Native selection has finished. DAG node IDs still refer to the original wire lifetimes.
            self.selected = [(self.terminals.index(t), self.roots.index(r)) for t, r in new_edges]
            if not nx.is_directed_acyclic_graph(graph):
                raise ValueError("DQCC selected cyclic reuse edges")
            super()._reorder_by_dag(graph, new_edges)

    return CapturingCircuit


def run(source, info, reference, verify_reference):
    capture = capture_type(reference)
    native, phase = to_native(source, capture, info)
    # Hash the exact converted input, before to_dag adds resets or mutates indices.
    encoded = json.dumps([native.gate_history, native.output_ids, phase.hex()], sort_keys=True, allow_nan=False)
    payload = {"input_sha256": sha256(encoded.encode("ascii")).hexdigest()}
    native.reduce(method=METHOD)
    to_logical = info["native_index_to_logical"]

    def logical_edges(edges):
        return [[to_logical[a], to_logical[b]] for a, b in edges]

    slot_by_gid = {gate["gid"]: gate["which_qubit"][0] for gate in native.gate_history if gate["name"] == "r"}
    slot_by_logical = {q: slot_by_gid[gid] for q, gid in zip(to_logical, native.roots, strict=True)}
    slot_by_logical.update({q: native.width + i for i, q in enumerate(info["inactive_qubits"])})
    payload.update(selected_reuse_edges=logical_edges(native.selected), occupied_width=native.width,
                   logical_to_slot=[slot_by_logical[q] for q in range(source.num_qubits)])
    if verify_reference:
        direct, _ = to_native(source, reference, info)
        direct.reduce(method=METHOD)
        if (native.gate_history, native.output_ids) != (direct.gate_history, direct.output_ids):
            raise ValueError("edge observation changed the native output")
        strategies = {}
        for strategy in ("root", "terminal"):
            alternate, _ = to_native(source, capture, info)
            alternate.reduce(method=f"{METHOD}_{strategy}")
            strategies[strategy] = logical_edges(alternate.selected)
        winner = max(strategies, key=lambda strategy: len(strategies[strategy]))
        if payload["selected_reuse_edges"] != strategies[winner]:
            raise ValueError("default MRV selection differs from the best forced reference strategy")
        payload["reference_audit"] = {"direct_history_equal": True, "root_edges": strategies["root"],
                                      "terminal_edges": strategies["terminal"], "winning_strategy": winner}
    return payload, from_native(native, info, phase, slot_by_logical)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--verify-reference", action="store_true")
    args = parser.parse_args()
    reference = load_reference(args.checkout)
    canonical = Path("source.json").read_bytes()
    source = circuit_from_canonical(canonical)
    try:
        payload, circuit = run(source, _source_record(canonical, source), reference, args.verify_reference)
    except CircuitError as exc:
        print(json.dumps({"unsupported": exc.code, "diagnostic": str(exc)}))
        return
    with Path("native.qpy").open("wb") as stream:
        qpy.dump(circuit, stream)
    print(json.dumps(payload, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
