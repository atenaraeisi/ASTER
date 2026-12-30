"""Verify the wider-source exact audit against ASTER's branch simulator."""
import pytest

pytest.importorskip("qiskit")

from qiskit import QuantumCircuit

from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance
from scripts.qr_map_pilot_readout import dynamic_distribution, terminal_distribution


def test_terminal_distribution_translates_wire_and_output_order():
    circuit = QuantumCircuit(3, 3)
    circuit.h(0)
    circuit.cx(0, 2)
    circuit.x(1)
    circuit.measure([0, 2, 1], [1, 0, 2])
    bits = (2, 0, 1)
    expected = exact_classical_distribution(circuit, output_bits=bits)
    assert total_variation_distance(expected, terminal_distribution(circuit, bits)) < 1e-12


def test_dynamic_distribution_sums_scratch_readout_and_resets():
    circuit = QuantumCircuit(2, 3)
    circuit.h(0)
    circuit.cx(0, 1)
    circuit.measure(0, 2)
    circuit.cx(0, 1)
    circuit.h(0)
    circuit.measure(0, 1)
    circuit.reset(0)
    circuit.cx(0, 1)
    circuit.x(0)
    circuit.measure(0, 0)
    bits = (1, 0)
    expected = exact_classical_distribution(circuit, output_bits=bits)
    observed = dynamic_distribution(circuit, bits)
    assert observed[(0, 1)] == pytest.approx(0.5)
    assert observed[(1, 1)] == pytest.approx(0.5)
    assert total_variation_distance(expected, observed) < 1e-12


@pytest.mark.parametrize("audit", (terminal_distribution, dynamic_distribution))
def test_audit_rejects_multiple_writes_to_an_observed_bit(audit):
    circuit = QuantumCircuit(2, 1)
    circuit.measure([0, 1], [0, 0])
    with pytest.raises(ValueError, match="distinct wires and destinations|single-write output bits"):
        audit(circuit, (0,))
