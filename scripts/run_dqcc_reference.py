#!/usr/bin/env python3
"""Re-run MRV on the pinned paper fixtures and check their reported widths."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import sys

from qiskit import QuantumCircuit

from audit_t03b_qasm import write_json
from dqcc_pilot_semantics import readout_distribution
from run_qr_map_pilot import readout
from qubit_reuse_repair import DQCCAdapter
from qubit_reuse_repair.adapters._dqcc_worker import capture_type, load_reference
from qubit_reuse_repair.adapters.dqcc import METHOD
from qubit_reuse_repair.circuits import normalize_circuit


# Table 1 and Appendix C widths for the pinned examples' sizes and layer counts.
EXAMPLES = {
    "Bernstein_Vazirani_algorithm": 2,
    "linearly_entangled_circuit": 2,
    "circularly_entangled_circuit": 3,
    "pairwise_entangled_circuit": 3,
    "fully_entangled_circuit": 6,
    "diamond_structured_circuit": 4,
    "quantum_ripple_carry_adder": 4,
}


def audit(adapter, name, expected, reference):
    relative = f"examples/analytic results/{name}.py"
    blob = subprocess.check_output(["git", "-C", str(adapter.checkout), "rev-parse", f"HEAD:{relative}"], text=True).strip()
    if subprocess.check_output(["git", "--no-optional-locks", "-C", str(adapter.checkout), "status", "--porcelain",
                                "--", relative], text=True):
        raise ValueError(f"Paper fixture differs from the pinned checkout: {relative}")
    with redirect_stdout(StringIO()):
        native = runpy.run_path(str(adapter.checkout / relative))["cir"]
    original = QuantumCircuit(native.width, native.width)
    observed = capture_type(reference)()
    observed.gate_history.extend(deepcopy(native.gate_history))
    for gate in native.gate_history:
        qs = gate["which_qubit"]
        if gate["name"] == "m":
            original.measure(qs[0], qs[0])
        else:
            getattr(original, gate["name"])(*qs)

    native.reduce(method=METHOD)
    observed.reduce(method=METHOD)
    if observed.gate_history != native.gate_history:
        raise ValueError("Edge observation changed a pinned paper fixture's native result")
    source = normalize_circuit(original).circuit
    adapted = adapter.generate(source, verify_reference=True)
    record = adapted.native_record()
    direct_edges = [list(edge) for edge in observed.selected]
    parity = native.width == adapted.full_width and direct_edges == record["native"]["selected_reuse_edges"]
    bits = list(range(original.num_clbits))
    reference_readout = readout_distribution(original, bits)
    semantic = readout(adapted.native_circuit, reference_readout, bits, readout_distribution)
    return {"fixture": relative, "git_blob": blob, "source_width": original.num_qubits,
            "paper_width": expected, "reference_mrv_width": native.width, "reference_edges": direct_edges,
            "adapter_width": adapted.full_width, "adapter_edges": record["native"]["selected_reuse_edges"],
            "normalized_sha256": record["source"]["normalized_sha256"], "native_readout": semantic,
            "paper_width_equal": expected == native.width, "normalized_adapter_equal": parity}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dqcc-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    adapter = DQCCAdapter(args.dqcc_root)
    reference = load_reference(adapter.checkout)
    cases = []
    for name, expected in EXAMPLES.items():
        try:
            result = audit(adapter, name, expected, reference)
            result["audit_status"] = result["native_readout"]["status"]
        except Exception as exc:
            result = {"fixture": name, "audit_status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        cases.append(result)
        print(name, result["audit_status"], result.get("error", ""), flush=True)
    write_json(args.out, {"schema": "aster/dqcc-reference-v1", "experiment": "EXP-038",
                          "generator": adapter.provenance, "cases": cases})
    return int(any(case["audit_status"] == "failed" or not case.get("normalized_adapter_equal") for case in cases))


if __name__ == "__main__":
    raise SystemExit(main())
