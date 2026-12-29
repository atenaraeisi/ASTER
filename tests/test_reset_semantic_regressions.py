"""Boundary cases and exhaustive small-plan readout checks, legacy and modern Qiskit."""
import itertools
import pytest
pytest.importorskip('qiskit')
from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
from qiskit.circuit import Qubit, Clbit
from qubit_reuse_repair import ReusePlan, StaticPlanMaterializer, ValidityAwareEngine
from qubit_reuse_repair.compiler.reset_lowering import lower_resets_to_measure_x
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance


def readout(qc, n=None):
    return exact_classical_distribution(qc, output_bits=None if n is None else range(n))


def compare(a, b):
    assert total_variation_distance(readout(a), readout(b, a.num_clbits)) < 1e-10


@pytest.mark.parametrize('case,aux_count', [
    ('no_prior_measure', 1), ('overwritten', 1), ('remeasure_stale_owner', 0),
    ('gate_between', 1), ('consecutive', 2), ('barrier', 0), ('aux_collision', 1),
    ('loose_bits', 1), ('conditional_gate', 1),
])
def test_reset_edge_cases(case, aux_count):
    if case == 'aux_collision':
        qc = QuantumCircuit(QuantumRegister(2, 'aster_reset_aux'),
                            ClassicalRegister(3, 'aster_reset_aux_1'))
    elif case == 'loose_bits':
        qc = QuantumCircuit([Qubit(), Qubit()], [Clbit(), Clbit(), Clbit()])
    else:
        qc = QuantumCircuit(2, 3)
    qc.h(0)
    qc.cx(0, 1)  # resetting one wire must preserve correlations with the other
    if case in ('overwritten', 'remeasure_stale_owner', 'gate_between', 'barrier', 'conditional_gate'):
        qc.measure(0, 0)
    if case == 'overwritten':
        qc.x(1); qc.measure(1, 0)
    elif case == 'remeasure_stale_owner':
        qc.measure(0, 1); qc.x(1); qc.measure(1, 0)
    elif case == 'gate_between':
        qc.x(0)
    elif case == 'barrier':
        qc.barrier()
    elif case == 'conditional_gate':
        from qiskit.circuit import InstructionSet
        if hasattr(InstructionSet, "c_if"):
            qc.x(0).c_if(qc.clbits[0], 1)
        else:
            with qc.if_test((qc.clbits[0], True)):
                qc.x(0)
    qc.reset(0)
    if case == 'consecutive':
        qc.reset(0)
    qc.measure(0, 2)
    qc.measure(1, 0)
    lowered = lower_resets_to_measure_x(qc)
    assert lowered.metadata['aster_reset_lowering']['auxiliary_measurement_count'] == aux_count
    assert lowered.qubits == qc.qubits
    assert lowered.clbits[:qc.num_clbits] == qc.clbits
    assert 'reset' not in lowered.count_ops()
    compare(qc, lowered)
    if case == 'aux_collision':
        assert lowered.cregs[-1].name == 'aster_reset_aux_2'
    if case == 'remeasure_stale_owner':
        xs = [i.operation for i in lowered.data if i.operation.name in ('x', 'if_else') and getattr(i.operation, 'condition', None)]
        assert xs[0].condition == (qc.clbits[1], 1)


def small_source(overwrite=False):
    qc = QuantumCircuit(4, 4)
    qc.ry(.71, 0); qc.cx(0, 1)
    qc.ry(.39, 2); qc.cx(1, 2)
    qc.x(3); qc.ry(.23, 3)
    for q, c in ((0, 2), (1, 0), (2, 3), (3, 0 if overwrite else 1)):
        qc.measure(q, c)
    return qc


def plans_for_four():
    seen = set()
    for perm in itertools.permutations(range(4)):
        for width in range(1, 5):
            for cuts in itertools.combinations(range(1, 4), width-1):
                bounds = (0,) + cuts + (4,)
                p = ReusePlan.from_chains(perm[a:b] for a,b in zip(bounds, bounds[1:]))
                if p not in seen:
                    seen.add(p)
                    yield p


@pytest.mark.parametrize('overwrite', [False, True])
def test_exhaustive_small_plans_and_repaired_neighbors(overwrite):
    qc = small_source(overwrite)
    compiler = StaticPlanMaterializer(qc)
    engine = ValidityAwareEngine(compiler.checker)
    valid = [p for p in plans_for_four() if compiler.checker.validate(p).is_valid]
    assert len({p.active_width for p in valid}) >= 2
    reference = readout(qc)
    distributions = {}
    for p in valid:
        dyn = compiler.materialize(p).circuit
        lowered = lower_resets_to_measure_x(dyn)
        distributions[p] = readout(dyn)
        assert total_variation_distance(reference, distributions[p]) < 1e-10
        assert total_variation_distance(reference, readout(lowered, qc.num_clbits)) < 1e-10
    checked_pairs = 0
    for p in valid:
        neighbors, _ = engine.neighbors(p)
        for n in neighbors:
            pair = compiler.materialize_pair(p, n.plan)
            assert pair.original.active_width == pair.repaired.active_width
            assert total_variation_distance(distributions[p], distributions[n.plan]) < 1e-10
            checked_pairs += 1
    assert checked_pairs > 0


@pytest.mark.parametrize('strict', [False, True])
def test_partial_measurement_policy_search_and_compilation_agree(strict):
    qc = QuantumCircuit(4, 3)
    for q in range(4): qc.h(q)
    for q in (0, 1, 3): qc.measure(q, (0, 1, 3).index(q))
    compiler = StaticPlanMaterializer(qc, require_terminal_measurement=strict)
    ck = compiler.checker
    engine = ValidityAwareEngine(ck)
    unmeasured_predecessor = ReusePlan.from_chains([[2, 0], [1, 3]])
    assert ck.is_boundary_legal(2, 0) is (not strict)
    if strict:
        assert ck.validate(unmeasured_predecessor).reason == 'reuse_predecessor_not_terminally_measured'
        with pytest.raises(ValueError, match='reuse_predecessor_not_terminally_measured'):
            compiler.materialize(unmeasured_predecessor)
    else:
        assert ck.validate(unmeasured_predecessor).is_valid
        compare(qc, compiler.materialize(unmeasured_predecessor).circuit)
    parent = ReusePlan.from_chains([[0, 2], [1, 3]])
    assert ck.validate(parent).is_valid
    neighbors, _ = engine.neighbors(parent)
    assert neighbors
    assert any(a == 2 for n in neighbors for a, _ in n.plan.reuse_edges) is (not strict)
    for n in neighbors:
        compare(qc, compiler.materialize(n.plan).circuit)


def test_reuse_of_unmeasured_entangled_ancilla_preserves_classical_readout():
    qc = QuantumCircuit(4, 3)
    qc.h(0)
    qc.cx(0, 1)
    qc.cx(0, 2)
    qc.x(3)
    qc.measure([1, 2, 3], [0, 1, 2])
    plan = ReusePlan.from_chains([[0, 3], [1], [2]])

    result = StaticPlanMaterializer(qc).materialize(plan)
    assert result.emitted_reset_count == 1
    compare(qc, result.circuit)
    lowered = lower_resets_to_measure_x(result.circuit)
    assert lowered.metadata['aster_reset_lowering']['auxiliary_measurement_count'] == 1
    compare(qc, lowered)


def test_exact_audit_detects_wrong_classical_mapping_and_missing_reset():
    qc = QuantumCircuit(2, 2)
    qc.x(0); qc.measure(0, 0); qc.measure(1, 1)
    wrong_mapping = QuantumCircuit(2, 2)
    wrong_mapping.x(0); wrong_mapping.measure(0, 1); wrong_mapping.measure(1, 0)
    assert total_variation_distance(readout(qc), readout(wrong_mapping)) == pytest.approx(1.)
    with_reset = QuantumCircuit(1, 2)
    with_reset.x(0); with_reset.measure(0,0); with_reset.reset(0); with_reset.measure(0,1)
    without_reset = QuantumCircuit(1, 2)
    without_reset.x(0); without_reset.measure(0,0); without_reset.measure(0,1)
    assert total_variation_distance(readout(with_reset), readout(without_reset)) == pytest.approx(1.)
