"""Compatibility sweep only. Do not mix archived chains with new upstream exports."""
import argparse
import csv
from pathlib import Path
import sys

from qubit_reuse_repair.circuits.qasm import load_qasm
from qubit_reuse_repair.compiler import StaticPlanMaterializer
from qubit_reuse_repair.core import ReusePlan
from qubit_reuse_repair.routing import make_coupling_map
from qubit_reuse_repair.routing.modern import FixedWidthSabreRouter, bfs_subset


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-bytes", type=int, default=32768)
    parser.add_argument("--legacy-instructions", action="store_true")
    args = parser.parse_args()
    limit = args.max_bytes
    device = make_coupling_map("heavy_hex7")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "level", "active", "declared_after_reuse", "status", "reason"])
    for path in sorted(Path("pilot_cases/CaQR_162").glob("*.plan.json")):
        name = path.name.removesuffix(".plan.json")
        for level in (2, 3):
            active = declared = None
            if limit and path.with_name(name + ".qasm").stat().st_size > limit:
                writer.writerow([name, level, None, None, "SKIP", f"source exceeds {limit} bytes"])
                continue
            try:
                qasm = path.with_name(name + ".qasm")
                if args.legacy_instructions:
                    from qiskit import qasm2
                    source = qasm2.loads(qasm.read_text(encoding="utf-8-sig"), include_path=(),
                                         custom_instructions=qasm2.LEGACY_CUSTOM_INSTRUCTIONS, strict=True)
                else:
                    source = load_qasm(qasm).circuit
                plan = ReusePlan.from_json(path.read_text())
                active = plan.active_width
                circuit = StaticPlanMaterializer(source).materialize(plan).circuit
                declared = circuit.num_qubits
                router = FixedWidthSabreRouter(device, bfs_subset(device, active), level=level)
                router.route(circuit, seed=200)
            except Exception as exc:
                writer.writerow([name, level, active, declared, "FAIL", f"{type(exc).__name__}: {exc}"])
            else:
                writer.writerow([name, level, active, declared, "PASS", ""])


if __name__ == "__main__":
    main()
