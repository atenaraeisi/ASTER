"""Run the pinned standalone DQCC MRV in the current Python environment."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Any

from ..circuits import CircuitError, canonical_bytes
from ..compiler import StaticPlanMaterializer
from ..core import ReusePlan
from ..validity import ReuseValidityChecker
from ..validity.checker import _circuit_to_graph, active_qubits_from_circuit
from .chains import DQCCChainsAdapter

DQCC_URL = "https://github.com/zhangmunannoe/Dynamic-Quantum-Circuit-Compilation.git"
DQCC_COMMIT = "88e39cf39ec6169fdacebb38faf076c9166209a0"
SCHEMA = "aster/dqcc-reuse-plan"
METHOD = "minimum_remaining_values"
CONFIGURATION = {
    "method": METHOD,
    "strategy": "reference_default",
    "strategy_order": ["root", "terminal"],
    "strategy_tie": "root",
    "candidate_tie": "first_native_index",
    "additional_non_reusable_qubits": None,
    "draw": False,
}
DEPENDENCIES = (
    "qiskit", "qiskit-qasm3-import", "openqasm3", "antlr4-python3-runtime",
    "numpy", "scipy", "pandas", "networkx", "matplotlib", "dill", "rustworkx",
    "stevedore", "typing-extensions",
)


@dataclass(frozen=True)
class DQCCPlan:
    """DQCC's original selection, its native circuit, and ASTER's import verdict."""

    plan: ReusePlan | None
    full_width: int
    native_json: str
    native_circuit: Any = None
    reference_audit: dict | None = None

    def native_record(self) -> dict:
        return json.loads(self.native_json)


def _source_record(canonical: bytes, source) -> dict:
    from ..circuits.normalization import bit_indices

    if not source.num_qubits:
        raise CircuitError("dqcc_no_declared_qubits", "DQCC integration requires at least one declared wire")
    active = active_qubits_from_circuit(source)
    measured = {}
    destinations = set()
    barriers = []
    for index, item in enumerate(source.data):
        if item.operation.name == "barrier":
            barriers.append(index)
        elif item.operation.name == "measure":
            (q,), (c,) = bit_indices(source, item.qubits), bit_indices(source, item.clbits)
            if q in measured or c in destinations:
                raise CircuitError("dqcc_nonunique_readout", "DQCC requires distinct measured wires and destinations")
            measured[q] = c
            destinations.add(c)
    occupied = active | measured.keys()
    return {
        "normalized_sha256": sha256(canonical).hexdigest(),
        "declared_width": source.num_qubits,
        "classical_width": source.num_clbits,
        "active_qubits": sorted(active),
        "measurement_only_qubits": sorted(measured.keys() - active),
        "inactive_qubits": sorted(set(range(source.num_qubits)) - occupied),
        "native_index_to_logical": sorted(occupied),
        "measurements": [[q, c] for q, c in measured.items()],
        "omitted_barrier_indices": barriers,
    }


def _chains_from_edges(ids, edges) -> ReusePlan:
    outgoing = {}
    incoming = set()
    for edge in edges:
        if (not isinstance(edge, list) or len(edge) != 2
                or any(type(q) is not int or q not in ids for q in edge)):
            raise ValueError("invalid DQCC logical reuse edge")
        a, b = edge
        if a in outgoing or b in incoming:
            raise ValueError("DQCC edges branch or repeat")
        outgoing[a] = b
        incoming.add(b)
    chains = []
    for head in sorted(ids - incoming):
        chain = [head]
        while chain[-1] in outgoing:
            chain.append(outgoing[chain[-1]])
        chains.append(chain)
    if sum(map(len, chains)) != len(ids):
        raise ValueError("DQCC edges contain a cycle")
    return ReusePlan.from_chains(chains)


def _common_record(source, info, edges, full_plan) -> dict:
    active = set(info["active_qubits"])
    if not active:
        return {"status": "unsupported", "reason": "no_gate_active_qubits"}
    if any(not active.issuperset(edge) for edge in edges):
        return {"status": "unsupported", "reason": "measurement_only_reuse_boundary"}
    chains = [chain for chain in full_plan.chains if chain[0] in active]
    plan = DQCCChainsAdapter().to_common(source, chains)
    verdict = ReuseValidityChecker(source, require_terminal_measurement=True).validate(
        plan, target_width=plan.active_width)
    if not verdict.is_valid or verdict.full_width != full_plan.active_width:
        raise ValueError(f"DQCC plan fails ASTER validity or width validation: {verdict.reason}")
    return {"status": "ok", "active_width": plan.active_width, "full_width": verdict.full_width,
            "plan": plan.to_dict(), "signature": plan.signature}


def _unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate DQCC JSON field")
    return result


class DQCCAdapter:
    """Generate plans from a read-only checkout or import a versioned export."""

    name = "DQCC"

    def __init__(self, checkout: Path, *, timeout: float = 120):
        self.checkout = Path(checkout).resolve(strict=True)
        self.timeout = timeout
        self._check_checkout()
        self.provenance = {
            "repository": DQCC_URL, "commit": DQCC_COMMIT, "configuration": deepcopy(CONFIGURATION),
            "python": platform.python_version(), "dependencies": {name: version(name) for name in DEPENDENCIES},
        }
        if (self.provenance["python"], self.provenance["dependencies"]["qiskit"]) != ("3.12.10", "2.6.3"):
            raise RuntimeError("DQCC integration requires Python 3.12.10 and Qiskit 2.6.3")

    def _run(self, args, **kwargs) -> str:
        try:
            return subprocess.run(args, check=True, capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=self.timeout, **kwargs).stdout
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"DQCC command exited {exc.returncode}: {exc.stderr.strip()}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"DQCC command exceeded {self.timeout:g} seconds") from exc

    def _check_checkout(self):
        git = ["git", "--no-optional-locks", "-C", str(self.checkout)]
        head = self._run([*git, "rev-parse", "HEAD"]).strip()
        if head != DQCC_COMMIT:
            raise ValueError(f"DQCC checkout must be at {DQCC_COMMIT}, found {head}")
        if self._run([*git, "status", "--porcelain", "--untracked-files=all", "--", "quantum"]):
            raise ValueError("DQCC quantum source must match the pinned checkout")

    def circuit_spec(self, source_circuit):
        return DQCCChainsAdapter().circuit_spec(source_circuit)

    def generate(self, source_circuit, *, verify_reference: bool = False) -> DQCCPlan:
        """Run original MRV and capture its pre-renumbering edges in a fresh process."""
        from qiskit import qpy

        self._check_checkout()
        canonical = canonical_bytes(source_circuit)
        info = _source_record(canonical, source_circuit)
        with TemporaryDirectory(prefix="aster-dqcc-") as directory:
            work = Path(directory)
            (work / "source.json").write_bytes(canonical)
            args = [sys.executable, "-I", "-B", "-m", "qubit_reuse_repair.adapters._dqcc_worker",
                    str(self.checkout)]
            if verify_reference:
                args.append("--verify-reference")
            env = {**os.environ, "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(work / "matplotlib")}
            payload = json.loads(self._run(args, cwd=work, env=env))
            if "unsupported" in payload:
                raise CircuitError(payload["unsupported"], payload["diagnostic"])
            with (work / "native.qpy").open("rb") as stream:
                (native,) = qpy.load(stream)

        audit = payload.pop("reference_audit", None)
        edges = payload["selected_reuse_edges"]
        full_plan = _chains_from_edges(set(range(source_circuit.num_qubits)), edges)
        active = set(info["active_qubits"])
        record = {"schema": SCHEMA, "schema_version": 1, "generator": self.provenance, "source": info,
                  "native": {**payload, "chains": json.loads(full_plan.to_json()),
                             "gate_active_width": sum(bool(active.intersection(chain)) for chain in full_plan.chains),
                             "full_width": native.num_qubits},
                  "aster": _common_record(source_circuit, info, edges, full_plan)}
        imported = self.import_plan(source_circuit, json.dumps(record, sort_keys=True, allow_nan=False))
        return DQCCPlan(imported.plan, imported.full_width, imported.native_json, native, audit)

    def import_plan(self, source_circuit, native_json: str) -> DQCCPlan:
        """Validate version, circuit identity, logical coverage, reuse and both widths."""
        record = json.loads(native_json, object_pairs_hook=_unique_fields)
        if (not isinstance(record, dict) or record.get("schema") != SCHEMA
                or type(record.get("schema_version")) is not int or record["schema_version"] != 1):
            raise ValueError("unsupported DQCC reuse-plan schema")
        generator = record["generator"]
        if (generator["repository"], generator["commit"], generator["configuration"]) != (
                DQCC_URL, DQCC_COMMIT, CONFIGURATION):
            raise ValueError("DQCC generator does not match the pinned MRV configuration")
        if (generator["python"] != "3.12.10" or generator["dependencies"].get("qiskit") != "2.6.3"
                or any(not isinstance(generator["dependencies"].get(name), str) for name in DEPENDENCIES)):
            raise ValueError("DQCC export is missing its supported environment provenance")
        info = _source_record(canonical_bytes(source_circuit), source_circuit)
        if record["source"] != info:
            raise ValueError("DQCC source identity does not match the ASTER input")
        native = record["native"]
        if not isinstance(native["input_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", native["input_sha256"]):
            raise ValueError("DQCC export is missing its native input digest")
        edges = native["selected_reuse_edges"]
        full_plan = _chains_from_edges(set(range(source_circuit.num_qubits)), edges)
        measured = {q for q, _ in info["measurements"]}
        occupied = set(info["native_index_to_logical"])
        if any(a not in measured or b not in occupied for a, b in edges):
            raise ValueError("DQCC reuse requires a measured predecessor and an occupied successor")
        if edges:
            from networkx import is_directed_acyclic_graph

            graph, inputs, outputs = _circuit_to_graph(source_circuit, omit_final_measurements=False)
            graph.add_edges_from((outputs[a], inputs[b]) for a, b in edges)
            if not is_directed_acyclic_graph(graph):
                raise ValueError("DQCC selection violates original circuit dependencies")
        slots = native["logical_to_slot"]
        active = set(info["active_qubits"])
        if (any(type(native[key]) is not int for key in ("gate_active_width", "occupied_width", "full_width"))
                or len(slots) != source_circuit.num_qubits or any(type(slot) is not int for slot in slots)
                or set(slots) != set(range(full_plan.active_width))
                or any(len({slots[q] for q in chain}) != 1 for chain in full_plan.chains)
                or native["chains"] != json.loads(full_plan.to_json())
                or native["gate_active_width"] != sum(bool(active.intersection(chain)) for chain in full_plan.chains)
                or native["occupied_width"] != len(occupied) - len(edges)
                or native["full_width"] != full_plan.active_width):
            raise ValueError("DQCC chains, slot assignments or reported widths disagree")
        common = _common_record(source_circuit, info, edges, full_plan)
        if record["aster"] != common:
            raise ValueError("DQCC export disagrees with the checked ASTER plan")
        plan = ReusePlan.from_dict(common["plan"]) if common["status"] == "ok" else None
        return DQCCPlan(plan, full_plan.active_width, native_json)

    def to_common(self, source_circuit, native_json: str) -> ReusePlan:
        imported = self.import_plan(source_circuit, native_json)
        if imported.plan is None:
            raise ValueError(imported.native_record()["aster"]["reason"])
        return imported.plan

    def materialize(self, source_circuit, plan: ReusePlan):
        return StaticPlanMaterializer(source_circuit, require_terminal_measurement=True).materialize(plan).circuit
