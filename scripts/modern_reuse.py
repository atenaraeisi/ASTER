"""Matched opt=2/3 fixed-width evaluation of one reference export."""
import argparse
import json
from pathlib import Path

from qubit_reuse_repair.adapters.references import import_plan
from qubit_reuse_repair.circuits.qasm import load_qasm
from qubit_reuse_repair.core import RepairConfig
from qubit_reuse_repair.routing import repair_and_route, make_coupling_map
from qubit_reuse_repair.routing.modern import FixedWidthSabreRouter, bfs_subset


def evaluate(source, record, seed, search_seed):
    plan = import_plan(record, source)
    device = make_coupling_map("heavy_hex7")
    allowed = bfs_subset(device, plan.active_width)
    config = RepairConfig(search_policy="structural_beam", model="none", search_seed=search_seed)
    runs = {}
    candidate = None
    for level in (2, 3):
        result = repair_and_route(
            source.circuit, plan, config=config,
            backend=FixedWidthSabreRouter(device, allowed, level=level),
            evaluation_seed=seed, control_second_seed=seed + 1,
        )
        if candidate is not None and candidate != result.search.selected:
            raise RuntimeError("search changed between optimization levels")
        candidate = result.search.selected
        runs[str(level)] = result.to_dict()
    return dict(schema="aster.modern.v1", source=record, topology="heavy_hex7",
                search_seed=search_seed, runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=200)
    parser.add_argument("--search-seed", type=int, default=2026)
    args = parser.parse_args()
    output = evaluate(load_qasm(args.source), json.loads(args.record.read_text(encoding="utf-8")),
                      args.seed, args.search_seed)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(output, f, indent=2, allow_nan=False)
