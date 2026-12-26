from dataclasses import replace
from hashlib import sha256
import csv
import inspect
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

qiskit = pytest.importorskip("qiskit")
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.circuit import Gate, Parameter
from qiskit.quantum_info import Operator

from qubit_reuse_repair import CaQRChainsAdapter, ReuseValidityChecker, StaticPlanMaterializer
from qubit_reuse_repair.circuits import (CircuitError, IncludeFile, NormalizationLimits, canonical_bytes,
                                         circuit_from_canonical, load_qasm, normalize_circuit,
                                         normalized_sha256, parse_qasm)
from qubit_reuse_repair.compiler.semantic_audit import SemanticLimits, validate_normalization
from qubit_reuse_repair.circuits.normalization import standard_gate_types

ROOT = Path(__file__).resolve().parents[1]
QASM2 = b"""OPENQASM 2.0;
include "qelib1.inc";
qreg q[2]; creg c[2];
h q[0]; cx q[0], q[1]; rz(1) q[1]; barrier q;
measure q[1] -> c[0]; measure q[0] -> c[1];
"""
QASM3 = b"""OPENQASM 3.0;
include "stdgates.inc";
qubit[2] wire; bit[2] out;
h wire[0]; cx wire[0], wire[1]; rz(1) wire[1]; barrier wire;
out[0] = measure wire[1]; out[1] = measure wire[0];
"""


def normalized(raw):
    return normalize_circuit(parse_qasm(raw).circuit).circuit


def test_direct_openqasm_versions_and_bit_order():
    pytest.importorskip("qiskit_qasm3_import")
    original = parse_qasm(QASM3)
    assert original.raw_bytes == QASM3
    assert original.raw_sha256 == sha256(QASM3).hexdigest()
    assert original.parser == "qiskit.qasm3.loads"
    result = normalize_circuit(original.circuit)
    assert canonical_bytes(normalized(QASM2)) == canonical_bytes(result.circuit)
    assert canonical_bytes(normalized(QASM3.replace(b"3.0", b"3.1", 1))) == canonical_bytes(result.circuit)
    assert validate_normalization(original.circuit, result).status == "passed_exact"
    operations = json.loads(canonical_bytes(result.circuit))["operations"]
    assert operations[-3:] == [["barrier", [0, 1], [], []], ["measure", [1], [0], []],
                                ["measure", [0], [1], []]]


def test_hash_ignores_format_and_register_names_and_round_trips(tmp_path):
    other = b"\xef\xbb\xbf// description\r\n" + QASM2.replace(b"q[", b"inputs[") \
        .replace(b"barrier q;", b"barrier inputs ;").replace(b"c[", b"output[")
    first = tmp_path / "source.qasm"
    second = tmp_path / "renamed.qasm"
    first.write_bytes(QASM2)
    second.write_bytes(other)
    a, b = load_qasm(first), load_qasm(second)
    assert a.raw_sha256 != b.raw_sha256
    result = normalize_circuit(a.circuit).circuit
    stream = canonical_bytes(result)
    assert normalized_sha256(result) == normalized_sha256(normalize_circuit(b.circuit).circuit)
    assert stream == canonical_bytes(circuit_from_canonical(stream))
    assert normalized_sha256(result) == sha256(stream).hexdigest()


@pytest.mark.parametrize(("old", "new"), [
    (b"h q[0]", b"x q[0]"),
    (b"cx q[0], q[1]", b"cx q[1], q[0]"),
    (b"rz(1)", b"rz(1.0000000000000002)"),
    (b"measure q[1] -> c[0]", b"measure q[1] -> c[1]"),
    (b"barrier q;", b"barrier q[0];"),
    (b"creg c[2]", b"creg c[3]"),
])
def test_hash_distinguishes_meaningful_changes(old, new):
    assert normalized_sha256(normalized(QASM2)) != normalized_sha256(normalized(QASM2.replace(old, new)))


def test_custom_gate_colliding_with_primitive_name_and_multi_qubit_decomposition():
    source = parse_qasm(b"""OPENQASM 2.0;
gate h(angle) a,b { U(angle,0,0) a; CX a,b; }
qreg q[3]; h(pi/2) q[0],q[1]; CX q[1],q[2];
""").circuit
    source.ccx(2, 0, 1)
    result = normalize_circuit(source)
    assert result.original_metrics.gates == 3
    assert result.normalized_metrics.two_qubit_operations > 2
    assert all(len(item.qubits) < 3 for item in result.circuit.data)
    verdict = validate_normalization(source, result)
    assert verdict.status == "passed_operator"
    local = next(check for check in verdict.checks if check.method == "local_operator")
    assert local.comparisons == local.expected_comparisons == 2


def test_qasm3_custom_gate_and_global_phase():
    pytest.importorskip("qiskit_qasm3_import")
    source = parse_qasm(b"""OPENQASM 3.0;
include "stdgates.inc";
gate composite(theta) a,b { gphase(pi/8); rz(theta) a; cx a,b; }
qubit[2] q; gphase(pi/4); composite(pi/3) q[1],q[0];
""").circuit
    result = normalize_circuit(source)
    assert result.circuit.global_phase == pytest.approx(1.1780972450961724)
    assert [inst.operation.name for inst in result.circuit.data] == ["rz", "cx"]
    assert validate_normalization(source, result).status == "passed_operator"


def test_open_controls_are_expanded_instead_of_hashed_as_closed_controls():
    from qiskit.circuit.library import CXGate

    source = QuantumCircuit(2)
    source.append(CXGate(ctrl_state=0), [0, 1])
    result = normalize_circuit(source)
    assert [item.operation.name for item in result.circuit.data] == ["x", "cx", "x"]
    assert validate_normalization(source, result).status == "passed_operator"


def test_qasm3_physical_layout_is_outside_the_static_logical_contract():
    pytest.importorskip("qiskit_qasm3_import")
    circuit = parse_qasm(b'OPENQASM 3.0; include "stdgates.inc"; x $1;').circuit
    with pytest.raises(CircuitError) as error:
        normalize_circuit(circuit)
    assert error.value.code == "unsupported_physical_layout"


def test_definition_phase_and_measurements_terminal_per_wire():
    local = QuantumCircuit(1, global_phase=0.25)
    local.h(0)
    source = QuantumCircuit(2, 2, global_phase=0.5, metadata={"tag": "source"})
    source.append(local.to_gate(), [1])
    source.measure(1, 0)
    source.barrier(1, 0)
    source.x(0)
    result = normalize_circuit(source)
    assert result.circuit.global_phase == 0.75
    assert result.circuit.metadata == source.metadata
    assert validate_normalization(source, result).status == "passed_operator"
    wrong = result.circuit.copy()
    wrong.global_phase = 0.5
    assert normalized_sha256(wrong) != normalized_sha256(result.circuit)
    assert validate_normalization(source, wrong).status == "failed"
    wrong = result.circuit.copy()
    wrong.data[1] = wrong.data[1].replace(clbits=(wrong.clbits[1],))
    assert validate_normalization(source, wrong).checks[0].status == "failed"


@pytest.mark.parametrize(("code", "statement"), [
    ("unsupported_nonunitary_instruction", "reset q[0];"),
    ("mid_circuit_measurement", "measure q[0] -> c[0]; x q[0];"),
    ("unsupported_classical_condition", "if(c==1) x q[0];"),
    ("unsupported_nonunitary_instruction", "measure q[0] -> c[0]; reset q[1];"),
])
def test_dynamic_qasm2_rejected(code, statement):
    ending = QASM2.index(b"\nh q[0]")
    source = parse_qasm(QASM2[:ending] + b"\n" + statement.encode()).circuit
    with pytest.raises(CircuitError) as error:
        normalize_circuit(source)
    assert error.value.code == code


def test_qasm3_control_flow_and_unbound_parameters():
    pytest.importorskip("qiskit_qasm3_import")
    prefix = b'OPENQASM 3.0; include "stdgates.inc"; qubit q; '
    dynamic = parse_qasm(prefix + b"bit c; c = measure q; if (c == true) { x q; }").circuit
    with pytest.raises(CircuitError):
        normalize_circuit(dynamic)
    symbolic = parse_qasm(prefix + b"input float[64] theta; rx(theta) q;").circuit
    with pytest.raises(CircuitError, match="unbound"):
        normalize_circuit(symbolic)


def test_unbound_parameters_direct_input():
    source = QuantumCircuit(1)
    source.rx(Parameter("angle"), 0)
    with pytest.raises(CircuitError, match="unbound"):
        normalize_circuit(source)


def test_header_recovery_only_recognizes_known_raw_digest():
    broken = QASM2.split(b"\n", 1)[1]
    with pytest.raises(CircuitError) as error:
        parse_qasm(broken, recover_t03_sat_header=True)
    assert error.value.code == "missing_or_invalid_header"


def test_known_header_recovery():
    root = ROOT / "results" / "t03_dataset_v2"
    source = root / "raw/qasmbench/medium/sat_n11/sat_n11.qasm"
    if not source.is_file():
        pytest.skip("Optional raw T-03 dataset absent")
    with pytest.raises(CircuitError, match="header"):
        load_qasm(source)
    loaded = load_qasm(source, recover_t03_sat_header=True,
                       include_files={"qelib1.inc": IncludeFile(root / "raw/qasmbench/qelib1.inc")})
    assert loaded.header_recovered and loaded.qasm_version == "2.0"
    assert loaded.raw_bytes == source.read_bytes()


def test_explicit_qelib_resolution_uses_selected_contents(tmp_path, monkeypatch):
    text = b'OPENQASM 2.0; include "qelib1.inc"; qreg q[1]; x q[0];'
    a, b = tmp_path / "a", tmp_path / "b"
    for folder, body in [(a, "U(0,0,0) t;"), (b, "U(pi,0,pi) t;")]:
        folder.mkdir()
        (folder / "qelib1.inc").write_text(f"gate x t {{ {body} }}")
    monkeypatch.chdir(a)
    for ordering in ((a, b), (b, a)):
        with pytest.raises(CircuitError) as error:
            parse_qasm(text, include_dirs=ordering)
        assert error.value.code == "ambiguous_include"
    chosen = a / "qelib1.inc"
    selected = parse_qasm(text, include_dirs=(b, a), include_files={"qelib1.inc": IncludeFile(chosen)})
    assert selected.includes[0].sha256 == sha256(chosen.read_bytes()).hexdigest()
    assert Operator(selected.circuit).data[0, 0] == pytest.approx(1.0)
    assert abs(Operator(parse_qasm(text).circuit).data[0, 0]) < 1e-12


def test_include_cycle_and_unsupported_qasm3_include(tmp_path):
    entry = tmp_path / "custom.inc"
    entry.write_text('include "custom.inc";')
    with pytest.raises(CircuitError) as error:
        parse_qasm(b'OPENQASM 2.0; include "custom.inc";', include_dirs=(tmp_path,))
    assert error.value.code == "recursive_include"
    with pytest.raises(CircuitError) as error:
        parse_qasm(b'OPENQASM 3.0; include "custom.inc";')
    assert error.value.code == "unsupported_include"


@pytest.mark.parametrize(("code", "limits"), [
    ("instruction_limit", NormalizationLimits(max_instructions=4)),
    ("decomposition_depth_limit", NormalizationLimits(max_depth=0)),
    ("expansion_work_limit", NormalizationLimits(max_expansion_steps=3)),
])
def test_expansion_limits(code, limits):
    source = QuantumCircuit(3)
    source.ccx(0, 1, 2)
    with pytest.raises(CircuitError) as error:
        normalize_circuit(source, limits)
    assert error.value.code == code


def test_timeout_and_opaque_operation(monkeypatch):
    source = QuantumCircuit(3)
    source.append(Gate("opaque", 3, []), [0, 1, 2])
    with pytest.raises(CircuitError) as error:
        normalize_circuit(source)
    assert error.value.code == "opaque_gate"
    from qubit_reuse_repair.circuits import normalization
    ticks = iter([0.0, 2.0])
    monkeypatch.setattr(normalization, "monotonic", lambda: next(ticks))
    with pytest.raises(CircuitError) as error:
        normalize_circuit(source, NormalizationLimits(max_seconds=1))
    assert error.value.code == "normalization_timeout"


def test_probes_repeat_and_detect_non_equivalence():
    source = QuantumCircuit(3)
    source.h(0)
    same = normalize_circuit(source).circuit
    changed = same.copy()
    changed.z(1)  # Leaves the |000>-input output untouched.
    same.z(1)
    same.z(1)
    limits = SemanticLimits(operator_qubits=1, probe_qubits=3)
    assert validate_normalization(source, same, limits).status == "passed_probes"
    report = validate_normalization(source, changed, limits)
    assert report.status == "failed"
    assert report.checks[-1].comparisons == 2
    assert report == validate_normalization(source, changed, limits)
    skipped = validate_normalization(source, same, replace(limits, probe_qubits=1))
    assert skipped.status == "unverified"


def test_existing_adapter_and_materializer_accept_normalized_input():
    q1, q2, out = QuantumRegister(1, "a"), QuantumRegister(1, "b"), ClassicalRegister(1, "out")
    source = QuantumCircuit(q1, q2, out)
    source.h(0)
    source.measure(0, 0)
    source.x(1)
    normalized_source = normalize_circuit(source).circuit
    materializer = StaticPlanMaterializer(normalized_source)
    adapter = CaQRChainsAdapter(compile_plan=materializer)
    plan = adapter.complete_chains(normalized_source, [[0, 1]])
    assert ReuseValidityChecker(normalized_source).validate(plan).is_valid
    compiled = adapter.materialize(normalized_source, plan)
    assert compiled.count_ops()["reset"] == 1
    assert compiled.num_clbits == 1


def test_representation_metrics_on_a_software_fixture():
    tools = runpy.run_path(str(ROOT / "scripts" / "compare_t03b_representations.py"))
    source = QuantumCircuit(2, 1)
    source.h(0)
    source.measure(0, 0)
    source.x(1)
    record, checker, extractor = tools["describe_circuit"](source)
    plan = CaQRChainsAdapter().complete_chains(source, [[0, 1]])
    record["plan"] = tools["describe_plan"](source, checker, extractor, plan, None, 200)
    assert record["plan"]["materialized_width"] == 1
    depth_features = record["plan"]["depth_features"]
    assert depth_features["logical_depth"] == record["plan"]["materialized_depth"]
    assert (depth_features["norm_depth"] is not None) == (qiskit.__version__ == "0.45.3")
    difference = tools["compare_to"](record, record)
    assert difference["width_delta"] == 0
    assert not difference["plan_signature_changed"]
    assert difference["depth_feature_deltas"]["logical_depth"] == 0


def test_batch_keeps_failed_rows_and_records_normalized_duplicates(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    contents = {
        "valid": QASM2, "duplicate": b"// alternate format\n" + QASM2,
        "bad_hash": QASM2, "invalid": b"OPENQASM 2.0; no valid declaration;",
        "unsupported": b"OPENQASM 2.0; qreg q[1]; reset q[0];",
    }
    manifest = inputs / "manifest.csv"
    with manifest.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["benchmark_id", "dataset_relative_path", "sha256", "num_qubits", "num_clbits",
                         "source", "family_id"])
        for name, content in contents.items():
            filename = name + ".qasm"
            (inputs / filename).write_bytes(content)
            writer.writerow([name, filename, "0" * 64 if name == "bad_hash" else sha256(content).hexdigest(),
                             "5", "2", "fixture", "sample_family"])
    out = tmp_path / "output"
    cmd = [sys.executable, "-B", str(ROOT / "scripts" / "audit_t03b_qasm.py"),
           "--manifest", str(manifest), "--root", str(inputs), "--out-dir", str(out)]
    subprocess.run([*cmd, "--all"], check=True, timeout=90)
    report = json.loads((out / "audit.json").read_text())
    rows = {row["benchmark_id"]: row for row in report["rows"]}
    assert set(rows) == contents.keys()
    assert rows["valid"]["stages"]["semantic_validation"] == "passed_exact"
    assert rows["valid"]["parsed_num_qubits"] == rows["valid"]["parsed_num_clbits"] == 2
    assert rows["valid"]["manifest_width_mismatches"] == {"num_qubits": {"expected": 5, "actual": 2}}
    assert rows["valid"]["source"] == "fixture" and rows["valid"]["family_id"] == "sample_family"
    assert report["status"] == "complete"
    assert report["semantic_validation_eligible_ids"] == ["valid", "duplicate"]
    assert report["duplicate_groups"] == {rows["valid"]["normalized_sha256"]: ["valid", "duplicate"]}
    artifact = out / rows["valid"]["artifact"]
    assert normalized_sha256(circuit_from_canonical(artifact.read_bytes())) == rows["valid"]["normalized_sha256"]
    assert rows["valid"]["artifact_roundtrip"] == "passed"
    assert rows["bad_hash"]["error"]["code"] == "raw_hash_mismatch"
    assert rows["invalid"]["error"]["stage"] == "parse"
    assert rows["unsupported"]["error"]["stage"] == "normalization"
    tools = runpy.run_path(str(ROOT / "scripts" / "audit_t03b_qasm.py"))
    assert tools["load_completed_report"](out / "audit.json")["run_id"] == report["run_id"]
    stale = out / "stale.json"
    stale.write_text(json.dumps(dict(report, status="in_progress")), encoding="utf-8")
    with pytest.raises(ValueError, match="completed"):
        tools["load_completed_report"](stale)
    stale.write_text(json.dumps(dict(report, run_id="different_run")), encoding="utf-8")
    with pytest.raises(ValueError, match="stale rows"):
        tools["load_completed_report"](stale)
    artifact.write_bytes(b"corrupted artifact")
    with pytest.raises(ValueError, match="stale or unverified artifact"):
        tools["load_completed_report"](out / "audit.json")
    subprocess.run([*cmd, "--id", "valid", "--timeout", "0.001"], check=True, timeout=30)
    timed = json.loads((out / "audit.json").read_text())
    assert timed["status"] == "complete" and timed["selection"] == "selected"
    assert timed["run_id"] != report["run_id"]
    assert len(timed["rows"]) == 1 and timed["rows"][0]["error"]["code"] == "timeout"
    assert timed["semantic_validation_eligible_ids"] == []


def test_compare_real_interactions_after_json_round_trip():
    tools = runpy.run_path(str(ROOT / "scripts" / "compare_t03b_representations.py"))
    original = QuantumCircuit(3)
    original.cx(0, 1)
    original.cz(1, 2)
    different = QuantumCircuit(3)
    different.cz(1, 2)
    different.cx(1, 0)
    different.cz(1, 2)
    baseline, *_ = tools["describe_circuit"](original)
    changed, *_ = tools["describe_circuit"](different)
    identical = json.loads(json.dumps(baseline))
    compare = tools["compare_to"]
    assert compare(baseline, identical)["ordered_interactions"] == {"added": [], "removed": []}
    report = compare(baseline, changed)
    assert report["ordered_interactions"] == {
        "added": [(1, 0, 1), (1, 2, 2)], "removed": [(0, 1, 1), (1, 2, 1)]
    }
    assert report["semantic_equivalence"] == "not_assessed"


def test_compare_variant_provenance_and_stage_failures(tmp_path, monkeypatch):
    tools = runpy.run_path(str(ROOT / "scripts" / "compare_t03b_representations.py"))
    source_path = tmp_path / "circuit.qasm"
    source_path.write_bytes(QASM2)
    plan_path = tmp_path / "plan.json"

    def run(router=None):
        return tools["describe_variant"](source_path, plan_path, (), None, None, router, 200)

    plan_path.write_bytes(b"[[0,1]]")
    invalid = run()
    assert invalid["status"] == "invalid_plan"
    assert invalid["stages"]["plan_validation"] == "invalid_plan"
    assert invalid["stages"]["materialization"] == "not_run"
    assert invalid["stages"]["routing"] == "not_run"
    assert invalid["variant_provenance"]["input_sha256"] == sha256(QASM2).hexdigest()
    assert invalid["plan_provenance"]["input_sha256"] == sha256(b"[[0,1]]").hexdigest()
    assert invalid["plan_provenance"]["plan_sha256"] == invalid["plan"]["signature"]

    plan_path.write_bytes(b"invalid")
    malformed = run()
    assert malformed["stages"]["plan_input"] == "invalid_plan"
    assert malformed["plan_provenance"]["input_sha256"] == sha256(b"invalid").hexdigest()

    def fail_materialization(*args):
        raise RuntimeError("fixture materialization failure")

    plan_path.write_bytes(b"[[0],[1]]")
    with monkeypatch.context() as context:
        context.setattr(StaticPlanMaterializer, "materialize", fail_materialization)
        failed = run()
    assert failed["status"] == "materialization_failed"
    assert failed["stages"]["plan_validation"] == "passed"
    assert failed["stages"]["materialization"] == "failed"
    assert failed["stages"]["routing"] == "not_run"

    class FailingRouter:
        def route(self, circuit, *, seed):
            raise RuntimeError("fixture routing failure")

    failed = run(FailingRouter())
    assert failed["status"] == "routing_failed"
    assert failed["stages"]["materialization"] == "passed"
    assert failed["stages"]["routing"] == "failed"
    assert failed["plan"]["materialized_width"] == 2


@pytest.fixture
def wide_expansion():
    block = QuantumCircuit(2, global_phase=0.25)
    block.h(0)
    block.cx(0, 1)
    source = QuantumCircuit(12, 2, global_phase=0.5)
    source.x(11)
    source.append(block.to_gate(), [2, 0])
    source.append(block.to_gate(), [3, 5])
    source.measure(2, 1)
    return source, normalize_circuit(source)


def test_large_circuit_exact_and_complete_composition(wide_expansion):
    source, result = wide_expansion
    exact = validate_normalization(result.circuit, result.circuit.copy())
    assert exact.status == "passed_exact"
    report = validate_normalization(source, result)
    assert report.status == "passed_compositional"
    local = next(check for check in report.checks if check.method == "local_operator")
    assert local.status == "passed" and local.comparisons == local.expected_comparisons == 2
    assert not any(check.method in {"full_operator", "statevector_probes"} for check in report.checks)


def test_large_circuit_phase_and_measurement_corruption(wide_expansion):
    source, result = wide_expansion
    corrupted = result.circuit.copy()
    corrupted.global_phase += 0.125
    report = validate_normalization(source, replace(result, circuit=corrupted))
    assert report.status == "failed" and report.checks[-1].method == "phase_accounting"

    # A self-consistent aggregate phase can still be wrong for an individual gate.
    spans = (replace(result.expansions[0], phase=0.375), result.expansions[1])
    report = validate_normalization(source, replace(result, circuit=corrupted, expansions=spans))
    assert report.status == "failed" and report.checks[-1].method == "local_operator"

    corrupted = result.circuit.copy()
    corrupted.data[-1] = corrupted.data[-1].replace(clbits=(corrupted.clbits[0],))
    report = validate_normalization(source, replace(result, circuit=corrupted))
    assert report.status == "failed" and "directives_differ" in report.checks[0].reason


@pytest.mark.parametrize("damage", ["duplicate", "missing", "out_of_order", "out_of_bounds", "overlap"])
def test_large_circuit_checks_every_expansion_span(wide_expansion, damage):
    source, result = wide_expansion
    first, second = result.expansions
    spans = {
        "duplicate": (first, first, second),
        "missing": (first,),
        "out_of_order": (second, first),
        "out_of_bounds": (first, replace(second, output_stop=len(result.circuit.data) + 1)),
        "overlap": (first, replace(second, output_start=first.output_start, work=9)),
    }
    report = validate_normalization(source, replace(result, expansions=spans[damage]),
                                    SemanticLimits(local_checks=1))
    assert report.status == "failed" and report.checks[0].method == "structure"


def test_large_circuit_checks_operands_and_does_not_promote_sampled_spans(wide_expansion):
    source, result = wide_expansion
    second = result.expansions[1]
    corrupted = result.circuit.copy()
    item = corrupted.data[second.output_start]
    corrupted.data[second.output_start] = item.replace(qubits=(corrupted.qubits[11],))
    fail = validate_normalization(source, replace(result, circuit=corrupted), SemanticLimits(local_checks=1))
    assert fail.status == "failed" and "invalid_expansion_operands" in fail.checks[0].reason

    # Incorrect assignment to another wire within the allowed operand set
    # requires the local operator check to catch it.
    corrupted.data[second.output_start] = item.replace(qubits=(corrupted.qubits[5],))
    changed = replace(result, circuit=corrupted)
    partial = validate_normalization(source, changed, SemanticLimits(local_checks=1))
    assert partial.status == "unverified"
    local = next(check for check in partial.checks if check.method == "local_operator")
    assert local.status == "sampled" and local.comparisons == 1 and local.expected_comparisons == 2
    complete = validate_normalization(source, changed)
    assert complete.status == "failed" and complete.checks[-1].method == "local_operator"


@pytest.mark.parametrize("worker_failure", ["timeout", "worker_error"])
def test_audit_worker_keeps_normalized_hash_on_supervisor_failure(tmp_path, monkeypatch, worker_failure):
    tools = runpy.run_path(str(ROOT / "scripts" / "audit_t03b_qasm.py"))
    row = {"benchmark_id": "interrupted", "dataset_relative_path": "source.qasm", "sha256": "a" * 64}
    saved = tools["initial_record"](row)
    digest = "b" * 64
    saved.update(normalized_sha256=digest, artifact_roundtrip="passed")
    saved["stages"].update(identity="passed", parse="passed", normalization="passed",
                           semantic_validation="running")

    def fail(args, *, input, timeout, **kwargs):
        Path(json.loads(input)["checkpoint"]).write_text(json.dumps(saved), encoding="utf-8")
        if worker_failure == "timeout":
            raise subprocess.TimeoutExpired(args, timeout)
        return subprocess.CompletedProcess(args, 1, stderr="fixture worker failure")

    monkeypatch.setattr(subprocess, "run", fail)
    result = tools["run_case"]({"row": row, "output": str(tmp_path)}, 1)
    assert result["stages"]["semantic_validation"] == worker_failure
    assert not result["semantic_validation_eligible"]
    assert tools["hashes_by_benchmark"]([result]) == {digest: ["interrupted"]}


def test_audit_hash_groups_include_all_normally_written_artifacts():
    tools = runpy.run_path(str(ROOT / "scripts" / "audit_t03b_qasm.py"))
    statuses = ["failed", "unverified", "timeout", "worker_error", "passed_probes",
                "passed_exact", "passed_compositional", "passed_operator"]
    rows = [dict(benchmark_id=status, normalized_sha256="hash", artifact_roundtrip="passed",
                 stages=dict(normalization="passed", semantic_validation=status)) for status in statuses]
    assert tools["hashes_by_benchmark"](rows) == {"hash": statuses}
    assert [row["benchmark_id"] for row in rows if tools["is_semantically_eligible"](row)] == statuses[-3:]


def test_audit_roundtrip_failure_keeps_successful_normalization(tmp_path, monkeypatch):
    from dataclasses import asdict

    tools = runpy.run_path(str(ROOT / "scripts" / "audit_t03b_qasm.py"))
    audit = tools["audit_case"]

    def reject_artifact(_content):
        raise ValueError("Invalid canonical fixture")

    monkeypatch.setitem(audit.__globals__, "circuit_from_canonical", reject_artifact)
    (tmp_path / "source.qasm").write_bytes(QASM2)
    row = {"benchmark_id": "input", "dataset_relative_path": "source.qasm", "sha256": sha256(QASM2).hexdigest()}
    checkpoint = tmp_path / "case.json"
    audit(dict(row=row, root=str(tmp_path), output=str(tmp_path), small_qelib=None,
               normalization_limits=asdict(NormalizationLimits())), checkpoint)
    report = json.loads(checkpoint.read_text(encoding="utf-8"))
    assert report["stages"]["normalization"] == "passed"
    assert report["stages"]["artifact_roundtrip"] == "failed"
    assert report["stages"]["semantic_validation"] == "not_run"
    assert report["error"]["stage"] == "artifact_roundtrip"
    assert "normalized_sha256" not in report


@pytest.fixture
def registry_artifact():
    circuit = QuantumCircuit(2, 2, global_phase=0.25)
    registry = standard_gate_types()
    for name, gate_type in registry.items():
        required = [
            parameter for parameter in inspect.signature(gate_type.__init__).parameters.values()
            if parameter.name != "self" and parameter.default is inspect.Parameter.empty
            and parameter.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        gate = gate_type(*(0.125 * (index + 1) for index in range(len(required))))
        assert gate.name == name
        circuit.append(gate, range(gate.num_qubits))
    circuit.barrier(1, 0)
    circuit.measure(1, 0)
    return canonical_bytes(circuit)


def test_canonical_gate_registry_roundtrip(registry_artifact):
    import numpy as np

    circuit = circuit_from_canonical(registry_artifact)
    assert canonical_bytes(circuit) == registry_artifact
    gate_items = circuit.data[:-2]
    assert {item.operation.name for item in gate_items} == set(standard_gate_types())
    for item in gate_items:
        matrix = Operator(item.operation).data
        np.testing.assert_allclose(matrix.conj().T @ matrix, np.eye(matrix.shape[0]), atol=1e-12)


def test_canonical_gate_registry_cross_environment(registry_artifact, tmp_path):
    import numpy as np

    peer = os.environ.get("ASTER_T03B_PEER_PYTHON")
    if not peer:
        pytest.skip("Set ASTER_T03B_PEER_PYTHON to another installed Qiskit environment")
    artifact = tmp_path / "registry.json"
    artifact.write_bytes(registry_artifact)
    check = """
import json
from pathlib import Path
import sys
import qiskit
from qiskit.quantum_info import Operator
from qubit_reuse_repair.circuits import canonical_bytes, circuit_from_canonical
raw = Path(sys.argv[1]).read_bytes()
circuit = circuit_from_canonical(raw)
assert canonical_bytes(circuit) == raw
matrices = {}
for item in circuit.data[:-2]:
    matrix = Operator(item.operation).data
    matrices[item.operation.name] = [matrix.real.tolist(), matrix.imag.tolist()]
print(json.dumps(dict(version=qiskit.__version__, matrices=matrices)))
"""
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    run = subprocess.run([peer, "-B", "-c", check, str(artifact)], env=environment,
                         check=True, capture_output=True, text=True, timeout=30)
    other = json.loads(run.stdout)
    assert other["version"] != qiskit.__version__
    source = circuit_from_canonical(registry_artifact)
    assert set(other["matrices"]) == set(standard_gate_types())
    for item in source.data[:-2]:
        real, imaginary = other["matrices"][item.operation.name]
        np.testing.assert_allclose(Operator(item.operation).data,
                                   np.asarray(real) + 1j * np.asarray(imaginary), atol=1e-12, rtol=1e-12)
