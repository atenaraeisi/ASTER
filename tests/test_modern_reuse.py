import json
from pathlib import Path

import pytest

qiskit = pytest.importorskip("qiskit")
from qiskit import QuantumCircuit
from qiskit.transpiler import CouplingMap

from qubit_reuse_repair.adapters.references import import_plan, REFERENCES
from qubit_reuse_repair.circuits.qasm import load_qasm
from qubit_reuse_repair.compiler import StaticPlanMaterializer
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution as distribution
from qubit_reuse_repair.compiler.semantic_audit import total_variation_distance
from qubit_reuse_repair.routing.modern import VERSION, FixedWidthSabreRouter, bfs_subset

pytestmark = pytest.mark.skipif(qiskit.__version__ != VERSION, reason="pinned modern stack")
ROOT = Path(__file__).resolve().parents[1] / "examples/t04a"


@pytest.mark.parametrize("level", [2, 3])
def test_inserted_swaps_and_native_depth(level):
    qc = QuantumCircuit(3, 3)
    qc.h(0)
    qc.cx(0, 1)
    qc.cx(1, 2)
    qc.cx(0, 2)
    qc.measure(range(3), range(3))
    router = FixedWidthSabreRouter(CouplingMap.from_line(6), [3, 2, 1], level=level)
    result = router.route(qc, seed=200)
    assert result.swap_count > 0 and "swap" not in result.operation_counts
    assert result.audit["post_routing_ids"] == result.audit["final_ids"] == [1, 2, 3]
    assert result.routed_depth == result.circuit.depth()
    assert result.audit["final_two_qubit_gates"] == result.circuit.count_ops()["cx"]
    assert total_variation_distance(distribution(qc), distribution(result.circuit)) < 1e-10


@pytest.mark.parametrize("generator", REFERENCES)
@pytest.mark.parametrize("level", [2, 3])
def test_cross_version_exports(generator, level):
    loaded = load_qasm(ROOT / "probe.qasm")
    record = json.loads((ROOT / f"{generator}.json").read_text())
    plan = import_plan(record, loaded)
    compiled = StaticPlanMaterializer(loaded.circuit).materialize(plan)
    device = CouplingMap.from_heavy_hex(7)
    ids = bfs_subset(device, plan.active_width)
    out = FixedWidthSabreRouter(device, ids, level=level).route(compiled.circuit, seed=200)
    assert out.circuit.num_qubits == plan.active_width == 2
    assert out.audit["measurements"] == 4
    assert total_variation_distance(distribution(loaded.circuit), distribution(out.circuit)) < 1e-10
    for field in ("revision", "source_sha256", "normalized_sha256"):
        with pytest.raises(ValueError):
            import_plan({**record, field: "wrong"}, loaded)


def test_idle_tail_only_and_invalid_subgraphs():
    device = CouplingMap.from_line(6)
    for ids in ([], [0, 2], [1, 1], [6]):
        with pytest.raises(ValueError):
            FixedWidthSabreRouter(device, ids, level=2)
    qc = QuantumCircuit(4, 2)
    qc.x(0)
    qc.swap(0, 1)
    qc.measure([0, 1], [0, 1])
    router = FixedWidthSabreRouter(device, [2, 3], level=2)
    result = router.route(qc, seed=200)
    assert result.swap_count == 0
    assert result.circuit.num_qubits == 2
    assert total_variation_distance(distribution(qc), distribution(result.circuit)) < 1e-10
    qc.measure(3, 0)
    with pytest.raises(ValueError, match="non-idle"):
        router.route(qc, seed=200)
    with pytest.raises(ValueError, match="exceeds"):
        router.route(QuantumCircuit(1), seed=200)


def test_one_wire():
    qc = QuantumCircuit(1, 1)
    qc.x(0)
    qc.measure(0, 0)
    out = FixedWidthSabreRouter(CouplingMap.from_line(5), [4], level=3).route(qc, seed=200)
    assert out.audit["final_ids"] == [4] and out.swap_count == 0
