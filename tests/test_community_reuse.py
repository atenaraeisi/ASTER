import json
from pathlib import Path

import pytest

qiskit = pytest.importorskip("qiskit")
pytest.importorskip("qiskit_qubit_reuse")
from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister, transpile
from qiskit.transpiler import CouplingMap, TranspilerError
from qiskit_qubit_reuse.qubit_reuse import QubitReuse
from qubit_reuse_repair.adapters.community import community_plan
from qubit_reuse_repair.adapters.references import import_plan
from qubit_reuse_repair.circuits.qasm import load_qasm, parse_qasm
from qubit_reuse_repair.compiler import StaticPlanMaterializer
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution as dist
from qubit_reuse_repair.compiler.semantic_audit import total_variation_distance as tvd

MODES = ("normal", "dual", "default")
PROBE = Path(__file__).resolve().parents[1] / "examples/t04a/probe.qasm"


@pytest.mark.parametrize("mode", MODES)
def test_trace(mode):
    source = load_qasm(PROBE)
    record, reduced = community_plan(source, mode)
    plan = import_plan(json.loads(json.dumps(record)), source)
    assert plan.chains == (((2, 0), (3, 1)) if mode == "dual" else ((0, 2), (1, 3)))
    assert reduced.num_qubits == plan.active_width == 2
    assert reduced.count_ops()["reset"] == 2
    with pytest.raises(ValueError):
        import_plan(dict(record, mode="fake"), source)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("level", [2, 3])
def test_plugin_registration(mode, level):
    q = QuantumCircuit(5, 5)
    q.h(0)
    q.cx(0, 1)
    q.x(2)
    q.cx(2, 3)
    q.ccx(2, 3, 4)
    q.measure(range(5), reversed(range(5)))
    name = "qubit_reuse" + ("" if mode == "default" else "_" + mode)
    out = transpile(q, init_method=name, optimization_level=level, seed_transpiler=200,
                    basis_gates=["cx", "x", "sx", "rz"], coupling_map=CouplingMap.from_line(6))
    assert out.count_ops().get("reset", 0) > 0
    assert tvd(dist(q), dist(out)) < 1e-10


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("seed", range(8))
def test_exact_readout(mode, seed):
    import random
    rng = random.Random(seed)
    q = QuantumCircuit(QuantumRegister(5, "a"), ClassicalRegister(2, "left"),
                       ClassicalRegister(3, "right"))
    for i in range(5):
        q.ry(rng.random() * 3, i)
    for _ in range(seed + 1):
        q.cx(*rng.sample(range(5), 2))
    q.measure(range(5), rng.sample(range(5), 5))
    source = parse_qasm(qiskit.qasm2.dumps(q).encode())
    record, reduced = community_plan(source, mode)
    assert reduced.cregs == q.cregs
    compiled = StaticPlanMaterializer(source.circuit).materialize(import_plan(record, source))
    assert tvd(dist(q), dist(reduced)) < 1e-10
    assert tvd(dist(q), dist(compiled.circuit)) < 1e-10


@pytest.mark.parametrize("bad", ["reset", "overwrite", "partial", "dynamic"])
def test_fail_closed(bad):
    q = QuantumCircuit(2, 2)
    q.h(0)
    if bad == "reset":
        q.reset(0)
    if bad == "dynamic":
        with q.if_test((q.clbits[0], True)):
            q.x(1)
    q.measure(0, 0)
    if bad != "partial":
        q.measure(1, 0 if bad == "overwrite" else 1)
    with pytest.raises(TranspilerError):
        QubitReuse(None)(q)
