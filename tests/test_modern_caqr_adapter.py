"""Modern CaQR contract and pinned same-environment worker checks."""
from hashlib import sha256
import io
import os
from pathlib import Path

import pytest

qiskit = pytest.importorskip("qiskit")

from qiskit import ClassicalRegister, QuantumCircuit, qpy

from qubit_reuse_repair import ReuseValidityChecker
from qubit_reuse_repair.adapters import CaQRActivityMismatch, CaQRAdapter, GENERATOR_ADAPTERS, import_caqr_plan
from qubit_reuse_repair.adapters.caqr import CAQR_COMMIT, CAQR_QISKIT
from qubit_reuse_repair.circuits import load_qasm
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


@pytest.fixture
def sparse():
    circuit = QuantumCircuit(7, 3)
    circuit.h(1)
    circuit.cx(1, 4)
    circuit.x(6)
    circuit.measure([6, 4, 1], [2, 1, 0])
    return circuit


@pytest.fixture
def record(sparse):
    return {
        "schema": "caqr/qs-reuse-plan", "schema_version": 1, "algorithm": "caqr_qs",
        "logical_qubit_ids": [1, 4, 6], "inactive_logical_qubit_ids": [0, 2, 3, 5],
        "original_to_compact": {"1": 0, "4": 1, "6": 2}, "chains": [[6, 1], [4]],
        "reuse_edges": [[6, 1]], "active_width": 2, "requested_target_width": None,
        "circuit": {"declared_qubits": 7, "classical_bits": 3, "instruction_count": 6},
        "execution": {"qiskit_version": "2.6.3", "output_wire_ids": [6, 4]},
    }


def digest(circuit):
    with io.BytesIO() as stream:
        qpy.dump(circuit, stream)
        return sha256(stream.getvalue()).hexdigest()


@pytest.fixture(scope="module")
def adapter():
    root = os.environ.get("ASTER_CAQR_ROOT")
    if not root:
        pytest.skip("Set ASTER_CAQR_ROOT to run the pinned modern CaQR integration tests")
    return CaQRAdapter(Path(root))


def test_native_order_and_original_ids_are_preserved(sparse, record):
    result = import_caqr_plan(sparse, record, source_qpy_sha256=digest(sparse))
    assert result.full_width == 6
    assert result.plan.chains == ((4,), (6, 1))
    assert result.plan.reuse_edges == ((6, 1),)
    assert result.native_record() == record
    assert result.native_record()["chains"] == [[6, 1], [4]]
    assert GENERATOR_ADAPTERS["QS-CaQR"] is CaQRAdapter
    assert GENERATOR_ADAPTERS["CaQR"] is not CaQRAdapter


@pytest.mark.parametrize("field,bad", [
    ("schema_version", True), ("reuse_edges", [[1, 6]]), ("active_width", 3),
    ("logical_qubit_ids", [0, 1, 2]), ("inactive_logical_qubit_ids", [0, 2, 3]),
    ("original_to_compact", {"1": False, "4": 1, "6": 2}),
])
def test_bad_envelope_metadata_fails(sparse, record, field, bad):
    record[field] = bad
    with pytest.raises(ValueError):
        import_caqr_plan(sparse, record, source_qpy_sha256=digest(sparse))


def test_digest_prevents_reusing_plan_on_a_different_source(sparse, record):
    bound = digest(sparse)
    sparse.data[0] = sparse.data[2].replace(qubits=(sparse.qubits[1],))
    with pytest.raises(ValueError, match="digest differs"):
        import_caqr_plan(sparse, record, source_qpy_sha256=bound)


def test_shared_gate_reuse_fails_independent_validity(sparse, record):
    record.update(chains=[[1, 4], [6]], reuse_edges=[[1, 4]],
                  execution={"qiskit_version": "2.6.3", "output_wire_ids": [1, 6]})
    with pytest.raises(ValueError, match="ASTER validity"):
        import_caqr_plan(sparse, record, source_qpy_sha256=digest(sparse))


@pytest.mark.parametrize("reference", ["measurement", "barrier"])
def test_auxiliary_only_logical_wire_is_rejected_explicitly(reference, sparse, record):
    if reference == "measurement":
        sparse.add_register(ClassicalRegister(1, "extra"))
        sparse.measure(2, 3)
    else:
        sparse.barrier(2)
    with pytest.raises(CaQRActivityMismatch) as error:
        import_caqr_plan(sparse, record, source_qpy_sha256=digest(sparse))
    assert error.value.extra_ids == (2,)


def test_pinned_worker_preserves_sparse_ids_and_fixed_width(adapter, sparse):
    result = adapter.generate(sparse, target_qubits=2, width_basis="active")
    repeat = adapter.generate(sparse, target_qubits=2, width_basis="active")
    assert result == repeat
    assert adapter.provenance["source_import_verified"]
    assert adapter.provenance["shared_interpreter"]
    assert adapter.provenance["commit"] == CAQR_COMMIT
    assert adapter.provenance["qiskit"] == qiskit.__version__ == CAQR_QISKIT
    assert result.source_qpy_sha256 == digest(sparse)
    assert result.plan.qubits == {1, 4, 6}
    assert result.plan.active_width == 2
    assert result.full_width == 6
    assert ReuseValidityChecker(sparse).validate(result.plan, target_width=2).is_valid
    compiled = adapter.materialize(sparse, result.plan)
    assert compiled.num_qubits == 6
    assert total_variation_distance(exact_classical_distribution(sparse),
                                    exact_classical_distribution(compiled)) < 1e-12


def test_golden_bv10_plan_on_pinned_worker(adapter):
    source = load_qasm(adapter.checkout / "benchmarks" / "bv_n10.qasm").circuit
    result = adapter.generate(source)
    assert result.plan.chains == (tuple(range(9)), (9,))
    assert result.plan.active_width == result.full_width == 2


def test_native_sr_artifact_keeps_the_physical_trace(adapter, sparse):
    result = adapter.run_native_sr(sparse, name="line2", physical_qubits=2, coupling_edges=[(0, 1), (1, 0)])
    assert result.circuit.num_qubits == 2
    assert result.report["metric_definitions"]["device"]["coupling_edges"] == [[0, 1], [1, 0]]
    assert sorted(result.report["scheduled_input_instruction_indices"]) == [0, 1, 2]
    assert result.report["mapping_history"]
    assert sha256(result.routed_qpy).hexdigest() == result.routed_qpy_sha256
    assert total_variation_distance(exact_classical_distribution(sparse),
                                    exact_classical_distribution(result.circuit)) < 1e-12
