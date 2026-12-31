"""DQCC wire accounting, original strategy behavior and modern integration."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytest.importorskip("qiskit")
np = pytest.importorskip("numpy")

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, qasm3
from qiskit.circuit.library import U1Gate, U2Gate, U3Gate
from qiskit.quantum_info import Operator

from qubit_reuse_repair import (
    DQCCAdapter, QiskitSabreRouter, RepairConfig, ReusePlan, ReuseValidityChecker,
    RoutingSettings, StaticPlanMaterializer, make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.adapters.dqcc import _chains_from_edges
from qubit_reuse_repair.circuits import CircuitError, normalize_circuit, parse_qasm
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


@pytest.fixture(scope="module")
def adapter():
    checkout = os.environ.get("ASTER_DQCC_ROOT")
    if not checkout:
        pytest.skip("Set ASTER_DQCC_ROOT to run the pinned DQCC integration")
    return DQCCAdapter(Path(checkout))


@pytest.fixture
def sparse():
    raw = (b'OPENQASM 3.0; include "stdgates.inc"; qubit[2] a; qubit[4] b; bit[2] d; bit[2] c; '
           b'h a[1]; cx a[1],b[1]; rz(pi/7) b[3]; x b[3]; barrier a, b; '
           b'c[0] = measure b[3]; d[1] = measure a[1]; c[1] = measure b[1];')
    return normalize_circuit(parse_qasm(raw).circuit).circuit


def assert_readout_equal(original, circuit):
    assert total_variation_distance(exact_classical_distribution(original),
                                    exact_classical_distribution(circuit)) < 1e-9


@pytest.mark.parametrize("edges", [[[0, 1], [0, 2]], [[0, 1], [1, 0]], [[0, 3]], [[0, True]]])
def test_edge_validation_rejects_branch_cycle_out_of_range_and_bool(edges):
    with pytest.raises(ValueError):
        _chains_from_edges({0, 1, 2}, edges)


def test_actual_default_tie_preserves_root_and_sparse_ids(adapter, sparse):
    initial = adapter.generate(sparse, verify_reference=True)
    repeat = adapter.generate(sparse)
    assert initial.native_json == repeat.native_json
    assert initial.native_circuit == repeat.native_circuit
    record = initial.native_record()
    assert record["source"]["native_index_to_logical"] == [1, 3, 5]
    assert record["source"]["inactive_qubits"] == [0, 2, 4]
    assert record["source"]["measurements"] == [[5, 2], [1, 1], [3, 3]]
    assert len(record["source"]["omitted_barrier_indices"]) == 1
    assert record["native"]["selected_reuse_edges"] == [[5, 1]]
    assert initial.reference_audit == {"root_edges": [[5, 1]], "terminal_edges": [[1, 5]],
                                       "winning_strategy": "root", "direct_history_equal": True}
    assert initial.plan == ReusePlan.from_chains([[3], [5, 1]])
    assert initial.full_width == initial.native_circuit.num_qubits == 5
    assert adapter.to_common(sparse, initial.native_json) == initial.plan
    assert_readout_equal(sparse, initial.native_circuit)
    assert_readout_equal(sparse, adapter.materialize(sparse, initial.plan))


def test_reference_default_selects_terminal_when_it_is_better(adapter):
    source = QuantumCircuit(5, 5)
    source.h(range(5))
    for qargs in ((0, 1), (2, 3), (4, 3), (1, 4), (2, 3)):
        source.cx(*qargs)
    source.measure(range(5), range(5))
    initial = adapter.generate(source, verify_reference=True)
    assert initial.reference_audit["root_edges"] == [[0, 2]]
    assert initial.native_record()["native"]["selected_reuse_edges"] == [[2, 0], [3, 1]]
    assert initial.reference_audit["winning_strategy"] == "terminal"
    assert initial.full_width == 3
    assert_readout_equal(source, initial.native_circuit)


def test_native_measurement_only_reuse_stays_in_export(adapter, sparse):
    sparse.measure(2, 0)
    initial = adapter.generate(sparse)
    record = initial.native_record()
    assert initial.plan is None
    assert record["aster"]["reason"] == "measurement_only_reuse_boundary"
    assert record["source"]["measurement_only_qubits"] == [2]
    assert any(2 in edge for edge in record["native"]["selected_reuse_edges"])
    assert sorted(q for chain in record["native"]["chains"] for q in chain) == list(range(6))
    assert_readout_equal(sparse, initial.native_circuit)
    with pytest.raises(ValueError, match="measurement_only_reuse_boundary"):
        adapter.to_common(sparse, initial.native_json)


def test_no_gate_active_qubits_has_native_export(adapter):
    source = QuantumCircuit(3, 2)
    source.measure(1, 1)
    initial = adapter.generate(source)
    assert initial.plan is None
    assert initial.native_record()["aster"]["reason"] == "no_gate_active_qubits"
    assert initial.full_width == 3
    assert_readout_equal(source, initial.native_circuit)


def test_native_parameters_relative_phases_and_unmeasured_outputs(adapter):
    source = QuantumCircuit(2, global_phase=0.89)
    source.u(0.34, -0.21, 0.51, 0)
    source.append(U1Gate(0.39), [1])
    source.append(U2Gate(0.13, -0.32), [1])
    source.append(U3Gate(-0.61, 0.32, 1.27), [0])
    source.p(-0.98, 1)
    source.r(0.83, -1.17, 0)
    source.sdg(0)
    source.tdg(1)
    source.sx(1)
    source.sxdg(0)
    source.crx(-0.29, 0, 1)
    source.cry(0.63, 1, 0)
    source.crz(0.93, 0, 1)
    source.ch(0, 1)
    source.cy(0, 1)
    source.cz(0, 1)
    source.swap(0, 1)
    initial = adapter.generate(source)
    assert initial.plan.reuse_edges == ()
    assert initial.native_circuit.count_ops().get("measure", 0) == 0
    assert adapter.materialize(source, initial.plan).count_ops().get("measure", 0) == 0
    slots = initial.native_record()["native"]["logical_to_slot"]
    decoded = QuantumCircuit(2, global_phase=initial.native_circuit.global_phase)
    for item in initial.native_circuit.data:
        if item.operation.name != "reset":
            decoded.append(item.operation, [slots.index(initial.native_circuit.find_bit(q).index) for q in item.qubits])
    np.testing.assert_allclose(Operator(source).data, Operator(decoded).data, atol=1e-12)


def test_export_rejects_changed_source_and_invalid_dependency(adapter, sparse):
    initial = adapter.generate(sparse)
    other = sparse.copy()
    other.global_phase += 0.1
    with pytest.raises(ValueError, match="source identity"):
        adapter.import_plan(other, initial.native_json)
    record = initial.native_record()
    record["native"]["selected_reuse_edges"] = [[1, 3]]
    with pytest.raises(ValueError, match="original circuit dependencies"):
        adapter.import_plan(sparse, json.dumps(record))


@pytest.mark.parametrize(("add", "code"), [
    (lambda q: q.cp(0.5, 0, 1), "dqcc_unsupported_gate"),
    (lambda q: [q.measure(0, 0), q.measure(1, 0)], "dqcc_nonunique_readout"),
    (lambda q: [q.measure(0, 0), q.x(0)], "mid_circuit_measurement"),
    (lambda q: q.reset(0), "unsupported_nonunitary_instruction"),
])
def test_explicit_unsupported_inputs(adapter, add, code):
    source = QuantumCircuit(2, 2)
    add(source)
    with pytest.raises(CircuitError) as caught:
        adapter.generate(source)
    assert caught.value.code == code


@pytest.mark.parametrize("level", [2, 3])
def test_same_plan_through_common_repair_and_routing(adapter, level):
    source = QuantumCircuit(QuantumRegister(8, "q"), ClassicalRegister(8, "c"))
    source.h(range(8))
    for qargs in ((0, 1), (0, 2), (3, 4), (2, 5), (1, 6), (3, 6), (4, 7), (5, 7)):
        source.cz(*qargs)
    source.h(0)
    source.measure(range(8), range(8))
    initial = adapter.generate(source)
    checker = ReuseValidityChecker(source, require_terminal_measurement=True)
    coupling = make_coupling_map("line", physical_qubits=initial.full_width)
    result = repair_and_route(source, initial.plan,
                              config=RepairConfig(search_policy="structural_beam", model="none", max_depth=3),
                              backend=QiskitSabreRouter(coupling, RoutingSettings(optimization_level=level)),
                              require_terminal_measurement=True, evaluation_seed=200)
    assert result.search.original == initial.plan
    assert result.search.changed
    assert checker.validate(result.search.selected, target_width=initial.plan.active_width).is_valid
    pair = StaticPlanMaterializer(source, checker=checker).materialize_pair(initial.plan, result.search.selected)
    assert pair.full_width == initial.full_width < source.num_qubits
    assert_readout_equal(source, initial.native_circuit)
    for materialized, routed in ((pair.original, result.physical.original_route),
                                 (pair.repaired, result.physical.repaired_route)):
        assert routed.seed == 200
        assert materialized.circuit.num_qubits == routed.circuit.num_qubits == initial.full_width
        assert_readout_equal(source, materialized.circuit)
        assert_readout_equal(source, routed.circuit)


def test_common_strict_mode_rejects_discarding_unmeasured_state():
    source = QuantumCircuit(2, 1)
    source.h(0)
    source.x(1)
    source.measure(1, 0)
    with pytest.raises(ValueError, match="reuse_predecessor_not_terminally_measured"):
        repair_and_route(source, ReusePlan.from_chains([[0, 1]]),
                         config=RepairConfig(search_policy="structural_beam", model="none"),
                         backend=QiskitSabreRouter(make_coupling_map("line", physical_qubits=2)),
                         require_terminal_measurement=True)


def test_main_cli_generates_and_exports_dqcc(adapter, sparse, tmp_path):
    source = tmp_path / "sparse.qasm"
    source.write_text(qasm3.dumps(sparse), encoding="utf-8")
    out = tmp_path / "routed"
    script = Path(__file__).resolve().parents[1] / "examples/repair_and_route_qasm.py"
    result = subprocess.run([sys.executable, "-B", str(script), str(source), "--generator", "DQCC",
                             "--dqcc-root", str(adapter.checkout), "--optimization-level", "3", "--out-dir", str(out)],
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    report = json.loads((out / "routing_report.json").read_text(encoding="utf-8"))
    assert report["initial_generator"]["native_plan"]["schema"] == "aster/dqcc-reuse-plan"
    assert report["hardware"]["physical_qubits"] == 5
    assert (out / "selected_routed.qasm").is_file()
