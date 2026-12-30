"""Contract and real two-environment QR-Map integration tests."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytest.importorskip("qiskit")

from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, qasm2, qasm3
from qiskit.circuit import Parameter

from qubit_reuse_repair import (
    CaQRChainsAdapter, DQCCChainsAdapter, GidNETChainsAdapter, QRMapAdapter, QiskitSabreRouter,
    RepairConfig, ReusePlan, ReuseValidityChecker, StaticPlanMaterializer, StructuralScorer,
    make_coupling_map, repair_and_route,
)
from qubit_reuse_repair.adapters import GENERATOR_ADAPTERS
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


@pytest.fixture(scope="module")
def adapter():
    checkout = os.environ.get("ASTER_QR_MAP_ROOT")
    python = os.environ.get("ASTER_QR_MAP_PYTHON")
    if not checkout and not python:
        pytest.skip("Set ASTER_QR_MAP_ROOT and ASTER_QR_MAP_PYTHON to test the pinned QR-Map CLI")
    if not checkout or not python:
        pytest.fail("Set both ASTER_QR_MAP_ROOT and ASTER_QR_MAP_PYTHON")
    return QRMapAdapter(Path(checkout), Path(python))


def envelope(width, active, slots):
    chains = [chain for chain in slots if chain[0] in active]
    return {
        "schema": "qr-map/reuse-plan", "schema_version": 1,
        "generator": {"name": "qr-map", "version": "0.1.0", "pivot_rule": "most",
                      "direction": "auto", "max_consecutive_reuses": None, "basis_gates": None},
        "source": {"declared_width": width, "active_qubits": active, "sha256": None},
        "chains": chains, "reuse_edges": [[a, b] for chain in chains for a, b in zip(chain, chain[1:])],
        "active_width": len(chains), "full_width": len(slots),
        "layout": {"kind": "linear_slots", "slots": slots,
                   "logical_to_slot": {str(q): i for i, chain in enumerate(slots) for q in chain}},
    }


@pytest.fixture
def independent_pairs():
    circuit = QuantumCircuit(QuantumRegister(3, "left"), QuantumRegister(2, "right"),
                             ClassicalRegister(5, "readout"))
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.h(3)
    circuit.cx(3, 4)
    circuit.measure(range(5), range(5))
    return circuit


def test_native_slot_order_direction_ids_and_width(adapter, independent_pairs):
    slots = [[4, 1], [2], [3, 0]]
    record = envelope(5, [0, 1, 3, 4], slots)
    imported = adapter.import_plan(independent_pairs, json.dumps(record))
    assert imported.plan.chains == ((3, 0), (4, 1))
    assert imported.plan.reuse_edges == ((3, 0), (4, 1))
    assert imported.plan.qubits == {0, 1, 3, 4}
    assert imported.plan.active_width == 2
    assert imported.full_width == 3
    assert imported.native_record() == record
    circuit = adapter.materialize(independent_pairs, imported.plan)
    assert circuit.num_qubits == 3
    assert circuit.count_ops()["measure"] == 5


def test_real_qpy_preserves_global_ids_across_registers(adapter, independent_pairs):
    imported = adapter.generate(independent_pairs)
    record = imported.native_record()
    assert imported.plan.qubits == {0, 1, 3, 4}
    assert record["source"]["active_qubits"] == [0, 1, 3, 4]
    assert [2] in record["layout"]["slots"]
    assert imported.full_width == imported.plan.active_width + 1


@pytest.mark.parametrize(("field", "value", "message"), [
    ("schema", "not-qr-map", "unsupported.*schema"),
    ("schema_version", 2, "unsupported.*schema"),
    ("schema_version", True, "unsupported.*schema"),
    ("schema_version", 1.0, "unsupported.*schema"),
    ("active_width", 2.0, "invalid.*active_width"),
    ("active_width", 3, "width_mismatch"),
    ("full_width", 4, "full width"),
    ("extra", None, "Additional properties"),
    ("reuse_edges", [[1, 4], [3, 0]], "directed reuse edges"),
    ("chains", [[3, 0], [4]], "active slots"),
])
def test_invalid_schema_or_plan_is_rejected(adapter, independent_pairs, field, value, message):
    record = envelope(5, [0, 1, 3, 4], [[4, 1], [3, 0], [2]])
    record[field] = value
    with pytest.raises(ValueError, match=message):
        adapter.to_common(independent_pairs, json.dumps(record))


def test_malformed_missing_and_duplicate_fields(adapter, independent_pairs):
    record = envelope(5, [0, 1, 3, 4], [[4, 1], [3, 0], [2]])
    with pytest.raises(ValueError, match="duplicate JSON field"):
        adapter.to_common(independent_pairs, '{"schema": null,' + json.dumps(record)[1:])
    with pytest.raises(ValueError, match="Expecting property name"):
        adapter.to_common(independent_pairs, "{")
    del record["layout"]
    with pytest.raises(ValueError, match="layout.*required"):
        adapter.to_common(independent_pairs, json.dumps(record))


@pytest.mark.parametrize(("active", "slots", "message"), [
    ([0, 1, 3], [[4, 1], [3, 0], [2]], "active logical IDs differ"),
    ([0, 1, 3, 4], [[4, 1], [3, 0]], "cover each declared"),
    ([0, 1, 3, 4], [[4, 1], [3, 0], [2], [4]], "cover each declared"),
    ([0, 1, 3, 4], [[4, 1], [3, 0, 2]], "inactive wires"),
    ([0, 1, 3, 4], [[0, 1], [3], [4], [2]], "illegal_reuse_boundary"),
    ([0, 1, 3, 4], [[0, 3], [4, 1], [2]], "dependency_cycle"),
])
def test_coverage_dependencies_and_cycles(adapter, independent_pairs, active, slots, message):
    record = envelope(5, active, slots)
    with pytest.raises(ValueError, match=message):
        adapter.import_plan(independent_pairs, json.dumps(record))


def test_provenance_fields_and_routing_rejected_on_mismatch(adapter, independent_pairs):
    record = envelope(5, [0, 1, 3, 4], [[4, 1], [3, 0], [2]])
    record["source"]["sha256"] = "a" * 64
    with pytest.raises(ValueError, match="SHA-256"):
        adapter.import_plan(independent_pairs, json.dumps(record), source_sha256="b" * 64)
    record["generator"]["basis_gates"] = ["cx", "u"]
    with pytest.raises(ValueError, match="basis translation"):
        adapter.import_plan(independent_pairs, json.dumps(record), source_sha256="a" * 64)
    record["generator"]["basis_gates"] = None
    record["layout"]["logical_to_slot"]["0"] = 0
    with pytest.raises(ValueError, match="logical-to-slot lookup"):
        adapter.import_plan(independent_pairs, json.dumps(record), source_sha256="a" * 64)
    record["layout"]["logical_to_slot"]["0"] = 1
    record["routing"] = {"kind": "qiskit_coupling_map", "method": "basic", "seed": 0, "site_count": 3,
                         "coupling_edges": [[0, 1], [1, 2]], "initial_slot_to_site": [0, 1, 2],
                         "final_slot_to_site": [0, 2, 3], "explicit_swap_count": 0, "source_swap_count": 0}
    with pytest.raises(ValueError, match="routing placement"):
        adapter.import_plan(independent_pairs, json.dumps(record), source_sha256="a" * 64)
    record["routing"]["final_slot_to_site"] = [0, 2, 1]
    assert adapter.import_plan(independent_pairs, json.dumps(record),
                               source_sha256="a" * 64).native_record() == record


@pytest.mark.parametrize(("instructions", "message"), [
    (lambda qc: qc.measure(0, 0), "active_qubits must be nonempty"),
    (lambda qc: qc.ccx(0, 1, 2), "one- or two-qubit"),
    (lambda qc: qc.rx(Parameter("a"), 0), "unbound parameters"),
    (lambda qc: qc.reset(0), "reset"),
    (lambda qc: qc.measure([0, 1], [0, 0]), "distinct measured wires"),
])
def test_unsupported_circuits_fail_before_generation(adapter, instructions, message):
    circuit = QuantumCircuit(3, 3)
    instructions(circuit)
    with pytest.raises(ValueError, match=message):
        adapter.generate(circuit)


@pytest.fixture
def graph_circuit():
    circuit = QuantumCircuit(8, 8)
    circuit.h(range(8))
    for pair in ((0, 1), (0, 2), (3, 4), (2, 5), (1, 6), (3, 6), (4, 7), (5, 7)):
        circuit.cz(*pair)
    circuit.h(0)  # Make readout depend on the entangling gates.
    circuit.measure(range(8), range(8))
    return circuit


def test_real_qr_map_repair_materialization_routing_and_readout(adapter, graph_circuit):
    pytest.importorskip("qiskit_qasm3_import")
    assert GENERATOR_ADAPTERS["QR-Map"] is QRMapAdapter
    original = graph_circuit
    initial = adapter.generate(original)
    assert initial.native_record() == adapter.generate(original).native_record()
    assert "routing" not in initial.native_record()
    native = adapter.generate(original, native_routing_seed=200)
    assert native.plan == initial.plan
    assert native.native_record()["routing"]["initial_slot_to_site"] == list(range(initial.full_width))
    assert initial.full_width < original.num_qubits

    router = QiskitSabreRouter(make_coupling_map("line", physical_qubits=initial.full_width))
    kwargs = dict(
        config=RepairConfig(search_policy="structural_beam", model="none", max_depth=3),
        backend=router, evaluation_seed=200, scorer=StructuralScorer.from_circuit(original),
    )
    run = repair_and_route(original, initial.plan, **kwargs)
    repeat = repair_and_route(original, initial.plan, **kwargs)
    assert run.search.changed
    assert run.search.selected == repeat.search.selected
    assert run.final_plan == repeat.final_plan
    assert run.final_routed_circuit == repeat.final_routed_circuit
    checker = ReuseValidityChecker(original)
    pair = StaticPlanMaterializer(original, checker=checker).materialize_pair(initial.plan, run.search.selected)
    bits = tuple(range(original.num_clbits))
    reference = exact_classical_distribution(original)
    for materialized, routed in ((pair.original, run.physical.original_route),
                                 (pair.repaired, run.physical.repaired_route)):
        assert checker.validate(materialized.original_plan, target_width=initial.plan.active_width).is_valid
        assert materialized.circuit.num_qubits == routed.circuit.num_qubits == initial.full_width
        assert routed.seed == 200
        assert routed.swap_count == routed.circuit.count_ops().get("swap", 0)
        for circuit in (materialized.circuit, routed.circuit):
            assert total_variation_distance(reference, exact_classical_distribution(circuit, output_bits=bits)) < 1e-9
    native_readout = exact_classical_distribution(qasm3.loads(native.native_routed_qasm3), output_bits=bits)
    assert total_variation_distance(reference, native_readout) < 1e-9


def test_cli_generator_selection_persists_native_layout(adapter, graph_circuit, tmp_path):
    source = tmp_path / "graph.qasm"
    qasm2.dump(graph_circuit, source)
    out = tmp_path / "out"
    launch = Path(__file__).resolve().parents[1] / "examples" / "repair_and_route_qasm.py"
    subprocess.run([sys.executable, "-B", str(launch), str(source), "--generator", "QR-Map",
                    "--qr-map-root", str(adapter.checkout), "--qr-map-python", str(adapter.python),
                    "--out-dir", str(out)], check=True, capture_output=True, timeout=60)
    report = json.loads((out / "routing_report.json").read_text(encoding="utf-8"))
    native = report["initial_generator"]["native_plan"]
    assert report["initial_generator"]["provenance"]["commit"] == adapter.provenance["commit"]
    assert native["layout"]["slots"]
    assert report["hardware"]["physical_qubits"] == native["full_width"]
    assert report["search"]["changed"]
    assert (out / "selected_routed.qasm").is_file()


@pytest.mark.parametrize("adapter_type", [CaQRChainsAdapter, DQCCChainsAdapter, GidNETChainsAdapter])
def test_existing_generator_lookup_keeps_explicit_plan_adapter(adapter_type, independent_pairs):
    compiler = StaticPlanMaterializer(independent_pairs)
    adapter = adapter_type(compile_plan=compiler)
    chosen = GENERATOR_ADAPTERS[adapter.name](compile_plan=compiler)
    original = ReusePlan.from_chains([[4, 1], [3, 0]])
    plan = chosen.to_common(independent_pairs, original)
    assert plan == original
    assert chosen.materialize(independent_pairs, plan) == compiler.materialize(plan).circuit
