"""Generate an ordered ASTER plan using the local modern plugin."""
import argparse
import json
from pathlib import Path

from qubit_reuse_repair.adapters.community import community_plan
from qubit_reuse_repair.circuits.qasm import load_qasm


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=["default", "normal", "dual"], default="default")
    args = parser.parse_args()
    record, _ = community_plan(load_qasm(args.source), args.mode)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(record, file, indent=2)
        file.write("\n")
