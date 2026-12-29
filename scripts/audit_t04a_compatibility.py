"""One isolated process per pinned generator and environment. See reports/t04a."""
import argparse
import contextlib
import csv
import json
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
import qiskit
from qiskit import QuantumCircuit
from qubit_reuse_repair.adapters.references import COMMUNITY, REFERENCES
from qubit_reuse_repair.compiler import StaticPlanMaterializer
from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution as dist
from qubit_reuse_repair.compiler.semantic_audit import total_variation_distance as tvd
from qubit_reuse_repair.core import ReusePlan
from export_reference_plan import generate

PINS = {**REFERENCES, "SR-CaQR": REFERENCES["QS-CaQR"],
        "community": COMMUNITY.split("+")[0], "adapted": COMMUNITY}


def run(name, source, variant):
    if name == "SR-CaQR":
        from caqr.device import DeviceInfo
        from caqr.sr.compiler import compile_regular_circuit
        w = int(variant)
        edges = [(i, i + 1) for i in range(w - 1)]
        device = DeviceInfo("line", w, edges + [(b, a) for a, b in edges])
        native = compile_regular_circuit(source.copy(), device, baseline_seed=200).circuit
        if native.num_qubits != w:
            raise ValueError("unexpected physical width")
        return native, None
    if name in ("community", "adapted"):
        from qiskit.transpiler import PassManager
        from qiskit_qubit_reuse.qubit_reuse import QubitReuse
        pm = PassManager([QubitReuse(None, variant)])
        native = pm.run(source.copy())
        plan = ReusePlan.from_chains(pm.property_set["reuse_chains"]) if name == "adapted" else None
        return native, plan
    return None, generate(name, source.copy())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=PINS)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    name = args.name
    root = args.checkout.resolve()
    if name != "adapted":
        def git(*params):
            return subprocess.check_output(["git", "-C", str(root), *params], text=True).strip()
        if git("rev-parse", "HEAD") != PINS[name] or git("status", "--porcelain", "--untracked-files=no"):
            raise ValueError("check upstream checkout")
    elif root != Path(__file__).resolve().parents[1] / "vendor/qiskit-qubit-reuse":
        raise ValueError("use bundled adaptation")
    sys.path.insert(0, str(root))
    variants = {"SR-CaQR": ["2", "3"], "community": ["normal", "dual", "default"],
                "adapted": ["normal", "dual", "default"]}.get(name, ["default"])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["generator", "revision", "qiskit", "variant", "case", "status",
                     "width", "chains", "native_tvd", "materialized_tvd", "exception"])
    for variant in variants:
        for case in ("bell_pairs", "independent", "connected"):
            random.seed(200)
            np.random.seed(200)
            q = QuantumCircuit(4, 4)
            q.h(0)
            q.cx(0, 1) if case != "independent" else q.x(1)
            q.h(2)
            q.cx(2, 3) if case != "independent" else q.h(3)
            if case == "connected":
                q.cx(1, 2)
                q.cx(3, 0)
            q.measure(range(4), range(4))
            width = chains = native_tvd = compiled_tvd = error = ""
            status = "PASS"
            try:
                with contextlib.redirect_stdout(sys.stderr):
                    native, plan = run(name, q, variant)
                    if native is not None:
                        width = native.num_qubits
                        native_tvd = tvd(dist(q), dist(native))
                    if plan is not None:
                        chains = json.dumps(plan.chains)
                        compiled = StaticPlanMaterializer(q).materialize(plan).circuit
                        if native is not None and width != compiled.num_qubits:
                            raise ValueError("trace width mismatch")
                        width = compiled.num_qubits
                        compiled_tvd = tvd(dist(q), dist(compiled))
                    if any(not (0 <= x < 1e-10) for x in (native_tvd, compiled_tvd) if x != ""):
                        raise ValueError("readout mismatch")
            except Exception as exc:
                status = "FAIL"
                error = f"{type(exc).__name__}: {exc}"
            writer.writerow([name, PINS[name], qiskit.__version__, variant, case, status,
                             width, chains, native_tvd, compiled_tvd, error])


if __name__ == "__main__":
    main()
