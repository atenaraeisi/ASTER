"""Audit the regular SR reproduction separately from common-plan generators."""
from pathlib import Path
import subprocess
import sys

import qiskit

from qubit_reuse_repair.adapters.references import REFERENCES
from qubit_reuse_repair.circuits.qasm import load_qasm
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution as distribution
from qubit_reuse_repair.compiler.semantic_audit import total_variation_distance


def main():
    root = Path(sys.argv[1]).resolve()
    sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"])
    if dirty or sha != REFERENCES["QS-CaQR"]:
        raise ValueError("unexpected CaQR-main checkout")
    sys.path.insert(0, str(root))
    from caqr.device import DeviceInfo
    from caqr.sr.compiler import compile_regular_circuit

    source = load_qasm(Path(__file__).resolve().parents[1] / "examples/t04a/probe.qasm").circuit
    width = int(sys.argv[2])
    edges = [(i, i + 1) for i in range(width - 1)]
    device = DeviceInfo("line", width, edges + [(b, a) for a, b in edges])
    out = compile_regular_circuit(source, device, baseline_seed=200)
    tvd = total_variation_distance(distribution(source), distribution(out.circuit))
    print(qiskit.__version__, out.circuit.num_qubits, out.circuit.count_ops(), tvd)
    if tvd > 1e-10 or out.circuit.num_qubits != device.num_qubits:
        raise RuntimeError("SR probe failed")


if __name__ == "__main__":
    main()
