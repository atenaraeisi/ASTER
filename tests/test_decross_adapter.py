"""The T-04 pass through ASTER's registry, plan contract, and common evaluator."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

pytest.importorskip("qiskit")
pytest.importorskip("qiskit_qubit_reuse")

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, qasm3

from qubit_reuse_repair import (
    DeCrossAdapter, QiskitSabreRouter, RepairConfig, ReuseValidityChecker, RoutingSettings,
    StaticPlanMaterializer, make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.adapters import GENERATOR_ADAPTERS
from qubit_reuse_repair.circuits import CircuitError
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


@pytest.fixture
def bell_pairs():
    circuit = QuantumCircuit(QuantumRegister(2, "left"), QuantumRegister(2, "right"),
                             ClassicalRegister(2, "first"), ClassicalRegister(2, "second"))
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.x(2)
    circuit.ry(0.36, 2)
    circuit.cx(2, 3)
    circuit.measure(range(4), [2, 0, 3, 1])
    return circuit


def assert_readout(source, output):
    assert output.num_clbits == source.num_clbits
    assert total_variation_distance(exact_classical_distribution(source), exact_classical_distribution(output)) < 1e-9


@pytest.mark.parametrize(("mode", "slots", "edges"), [
    ("default", [[0, 2], [1, 3]], [[0, 2], [1, 3]]),
    ("normal", [[0, 2], [1, 3]], [[0, 2], [1, 3]]),
    ("dual", [[2, 0], [3, 1]], [[2, 0], [3, 1]]),
])
def test_native_trace_modes_import_and_readout(bell_pairs, mode, slots, edges):
    assert GENERATOR_ADAPTERS["DeCross"] is DeCrossAdapter
    adapter = DeCrossAdapter()
    result = adapter.generate(bell_pairs, mode=mode)
    replay = DeCrossAdapter().generate(bell_pairs, mode=mode)
    assert replay.native_json == result.native_json
    assert replay.native_circuit == result.native_circuit
    record = result.native_record()
    assert record["layout"]["slots"] == slots
    assert record["layout"]["reuse_edges"] == edges
    assert record["source"]["measurements"] == [[0, 2], [1, 0], [2, 3], [3, 1]]
    assert result.plan.qubits == set(range(4))
    assert result.plan.active_width == result.full_width == result.native_circuit.num_qubits == 2
    assert adapter.to_common(bell_pairs, result.native_json) == result.plan
    assert_readout(bell_pairs, result.native_circuit)
    assert_readout(bell_pairs, adapter.materialize(bell_pairs, result.plan))


def test_import_rejects_changed_source_and_directed_edges(bell_pairs):
    adapter = DeCrossAdapter()
    result = adapter.generate(bell_pairs)
    modified = bell_pairs.copy()
    modified.global_phase += 0.2
    with pytest.raises(ValueError, match="source does not match"):
        adapter.import_plan(modified, result.native_json)
    record = result.native_record()
    record["layout"]["reuse_edges"][0].reverse()
    with pytest.raises(ValueError, match="layout disagrees"):
        adapter.import_plan(bell_pairs, json.dumps(record))


@pytest.mark.parametrize(("instructions", "code"), [
    (lambda qc: [qc.h(0), qc.measure([0, 1], [0, 1])], "decross_inactive_wires"),
    (lambda qc: [qc.h([0, 1]), qc.measure(0, 0)], "decross_incomplete_readout"),
    (lambda qc: [qc.h([0, 1]), qc.measure([0, 1], [0, 0])], "decross_nonunique_readout"),
    (lambda qc: [qc.h([0, 1]), qc.measure(0, 0), qc.measure(0, 1)], "decross_nonunique_readout"),
    (lambda qc: [qc.h([0, 1]), qc.measure(0, 0), qc.x(0)], "mid_circuit_measurement"),
])
def test_preserves_unsupported_input_domain(instructions, code):
    circuit = QuantumCircuit(2, 2)
    instructions(circuit)
    with pytest.raises(CircuitError) as error:
        DeCrossAdapter().generate(circuit)
    assert error.value.code == code


@pytest.mark.parametrize("level", (2, 3))
def test_matched_pipeline_preserves_width_and_readout(bell_pairs, level):
    initial = DeCrossAdapter().generate(bell_pairs)
    result = repair_and_route(
        bell_pairs, initial.plan, config=RepairConfig(search_policy="structural_beam", model="none"),
        backend=QiskitSabreRouter(make_coupling_map("line", physical_qubits=initial.full_width),
                                RoutingSettings(optimization_level=level)),
        evaluation_seed=200, require_terminal_measurement=True,
    )
    assert result.search.original == initial.plan
    checker = ReuseValidityChecker(bell_pairs, require_terminal_measurement=True)
    assert checker.validate(result.search.selected, target_width=initial.plan.active_width).is_valid
    pair = StaticPlanMaterializer(bell_pairs, checker=checker).materialize_pair(initial.plan, result.search.selected)
    assert pair.full_width == initial.full_width
    for materialized, routed in ((pair.original, result.physical.original_route),
                                 (pair.repaired, result.physical.repaired_route)):
        assert routed.seed == 200
        assert materialized.circuit.num_qubits == routed.circuit.num_qubits == initial.full_width
        assert_readout(bell_pairs, materialized.circuit)
        assert_readout(bell_pairs, routed.circuit)


def test_cli_generates_from_qasm3_and_routes(bell_pairs, tmp_path):
    path = tmp_path / "pairs.qasm3"
    path.write_text(qasm3.dumps(bell_pairs), encoding="utf-8")
    root = Path(__file__).resolve().parents[1]
    out = tmp_path / "results"
    process = subprocess.run([sys.executable, "-B", str(root / "examples/repair_and_route_qasm.py"), str(path),
                              "--generator", "DeCross", "--optimization-level", "3", "--out-dir", str(out)],
                             timeout=60, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr
    report = json.loads((out / "routing_report.json").read_text(encoding="utf-8"))
    assert report["initial_generator"]["native_plan"]["layout"]["slots"] == [[0, 2], [1, 3]]
    assert report["hardware"]["physical_qubits"] == 2
    assert (out / "selected_routed.qasm").is_file()
