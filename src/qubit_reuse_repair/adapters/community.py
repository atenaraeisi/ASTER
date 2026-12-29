"""Plan extraction from the pinned ASTER adaptation of the community pass."""
from importlib.metadata import version

from .references import COMMUNITY, fingerprint, import_plan


def community_plan(source, mode="default"):
    from qiskit import __version__
    from qiskit.transpiler import PassManager
    from qiskit_qubit_reuse.qubit_reuse import QubitReuse
    from ..validity.checker import active_qubits_from_circuit

    if __version__ != "2.6.3" or version("qiskit-qubit-reuse") != "0.0.2+aster.1":
        raise RuntimeError("Install the bundled plugin in the modern environment")
    circuit = source.circuit
    if len(active_qubits_from_circuit(circuit)) != circuit.num_qubits:
        raise ValueError("Measured-only wires are outside ASTER's active plan")
    manager = PassManager([QubitReuse(None, mode)])
    reduced = manager.run(circuit)
    chains = manager.property_set["reuse_chains"]
    if not chains or len(chains) != reduced.num_qubits:
        raise ValueError("Missing or inconsistent plugin trace")
    record = dict(schema="aster.plan.v1", generator="QiskitReuse", revision=COMMUNITY,
                  generator_qiskit=__version__, mode=mode, seed=None,
                  source_sha256=source.raw_sha256, normalized_sha256=fingerprint(circuit),
                  chains=chains)
    import_plan(record, source)
    return record, reduced
