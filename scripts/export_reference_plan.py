"""Generate one plan from a pinned, trusted upstream checkout in a fresh process."""
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
import qiskit

from qubit_reuse_repair.adapters.chains import CaQRChainsAdapter
from qubit_reuse_repair.circuits.qasm import load_qasm
from qubit_reuse_repair.compiler import StaticPlanMaterializer
from qubit_reuse_repair.core import ReusePlan

from qubit_reuse_repair.adapters.references import REFERENCES, fingerprint


def dqcc(source):
    from quantum.circuit import Circuit

    pairs = []

    class Capture(Circuit):
        def _reorder_by_dag(self, graph, new_edges):
            # Capture before upstream remaps indices in place.
            index = {g["gid"]: g["which_qubit"][0] for g in self.gate_history}
            pairs.extend((index[a], index[b]) for a, b in new_edges)
            super()._reorder_by_dag(graph, new_edges)

    c = Capture()
    for item in source.data:
        name = item.operation.name
        ids = [source.find_bit(q).index for q in item.qubits]
        if name == "measure":
            continue
        if name == "cx":
            c.cx(ids)
        elif name in {"x", "y", "z", "h", "s", "t"}:
            getattr(c, name)(ids[0])
        else:
            raise ValueError(f"unqualified DQCC operation {name}")
    c.measure()
    c.reduce(method="minimum_remaining_values")
    successors = dict(pairs)
    heads = set(range(source.num_qubits)) - set(successors.values())
    chains = []
    for head in sorted(heads):
        chain = [head]
        while chain[-1] in successors:
            chain.append(successors.pop(chain[-1]))
        chains.append(chain)
    if successors or len(chains) != c.width or len(pairs) != source.num_qubits - c.width:
        raise ValueError("inconsistent DQCC edges")
    return ReusePlan.from_chains(chains)


def generate(name, qc):
    if name == "QS-CaQR":
        from caqr.modes import qs
        return CaQRChainsAdapter().generate(qc, qs)
    if name == "DQCC":
        return dqcc(qc)
    if name == "GidNET":
        from gidnet.qubitreuse import GidNET
        generator = GidNET(qc)
        chains = generator.compute_optimized_reuse_sequences(10)
        # The pinned API returns None for an empty initial candidate matrix.
        # Keep such cases in the denominator, but never mask an unexpected None.
        if chains is None:
            matrix = generator.candidate_matrix_copy
            if matrix.shape != (qc.num_qubits, qc.num_qubits) or np.any(matrix):
                raise ValueError("unexpected missing GidNET sequences")
            chains = [[i] for i in range(qc.num_qubits)]
        return ReusePlan.from_chains([[int(q) for q in chain] for chain in chains])
    import main as caqr
    captured = []
    caqr.get_circuit = lambda _: qc.copy()
    caqr.output_qasm = lambda _, path, mapping: captured.append(mapping)
    sys.argv = ["main.py", "-b", "input/source.qasm"]
    caqr.main()
    mapping, = captured
    return CaQRChainsAdapter().complete_chains(qc, [[q, *tail] for q, tail in mapping.items()])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", choices=REFERENCES)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=200)
    args = parser.parse_args()
    if qiskit.__version__ != "0.45.3":
        parser.error("use the separate generators environment")
    root = args.checkout.resolve()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    sha = git("rev-parse", "HEAD")
    if sha != REFERENCES[args.generator] or git("status", "--porcelain", "--untracked-files=no"):
        parser.error("expected a clean pinned reference")
    loaded = load_qasm(args.source)
    qc = loaded.circuit
    n = qc.num_qubits
    tail = qc.data[-n:]
    if (loaded.qasm_version != "2.0" or len(qc.qregs) != 1 or len(qc.cregs) != 1
            or qc.num_clbits != n or len(tail) != n
            or any(t.operation.name != "measure" or t.qubits != (qc.qubits[i],)
                   or t.clbits != (qc.clbits[i],) for i, t in enumerate(tail))
            or any(t.operation.name in {"measure", "barrier", "reset"} for t in qc.data[:-n])
            or {q for t in qc.data[:-n] for q in t.qubits} != set(qc.qubits)):
        parser.error("expected flat all-active static QASM2 with ordered final q[i] -> c[i]")
    StaticPlanMaterializer(qc)
    sys.path.insert(0, str(root))
    np.random.seed(args.seed)
    random.seed(args.seed)
    plan = generate(args.generator, qc)
    StaticPlanMaterializer(qc).materialize(plan)
    record = dict(schema="aster.plan.v1", generator=args.generator, revision=sha,
                  generator_qiskit=qiskit.__version__, seed=args.seed,
                  reuse_edges=len(plan.reuse_edges),
                  source_sha256=loaded.raw_sha256, normalized_sha256=fingerprint(qc),
                  chains=plan.chains)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
