"""Phase 6 END-TO-END demo: model-free Search -> Materializer -> SABRE -> Guard.

For now only structural_beam/random_uniform can be selected from this CLI.
Ridge-based search is available in the Python API when you explicitly supply
compatible trained model + feature extraction; no silent pseudo-Ridge fallback.

Example (PowerShell):
  python examples/repair_and_route_qasm.py examples/sample_static.qasm `
    examples/sample_plan.json --policy random_uniform --objective swap_count `
    --topology line --physical-qubits 3 --out-dir phase6_e2e_demo
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from route_qasm_pair import add_router_args,create_router,prepare_out_dir,save_routes,print_result
from qubit_reuse_repair.adapters import CaQRAdapter, DeCrossAdapter, DQCCAdapter, GENERATOR_ADAPTERS, QRMapAdapter
from qubit_reuse_repair.adapters.decross import MODES as DECROSS_MODES


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('qasm',type=Path)
    p.add_argument('original_plan',type=Path,nargs='?',help='Explicit ASTER chains JSON')
    p.add_argument('--generator',choices=tuple(GENERATOR_ADAPTERS),
                   help='Generate with QR-Map, QS-CaQR, DQCC or DeCross, or select an explicit-chain adapter')
    p.add_argument('--qr-map-root',type=Path,help='Pinned QR-Map checkout')
    p.add_argument('--qr-map-python',type=Path,help='QR-Map worker Python')
    p.add_argument('--caqr-root',type=Path,help='Pinned local modern CaQR checkout')
    p.add_argument('--caqr-target-width',type=int,help='Optional QS-CaQR target width')
    p.add_argument('--caqr-width-basis',choices=('declared','active'),help='QS-CaQR target-width convention')
    p.add_argument('--dqcc-root',type=Path,help='Pinned DQCC checkout for native MRV generation')
    p.add_argument('--decross-mode',choices=DECROSS_MODES,help='DeCross pass mode (default: compare normal and dual)')
    p.add_argument('--policy',choices=('structural_beam','random_uniform'),default='structural_beam')
    p.add_argument('--search-seed',type=int,default=2026)
    p.add_argument('--budget',type=int,default=120)
    p.add_argument('--max-depth',type=int,default=5)
    p.add_argument('--beam-width',type=int,default=5)
    p.add_argument('--raw-budget',type=int,default=2400)
    p.add_argument('--max-attempts-per-operator',type=int,default=180)
    add_router_args(p)
    args=p.parse_args()
    from qiskit import QuantumCircuit
    from qubit_reuse_repair import (ReusePlan,RepairConfig,SearchLimits,repair_and_route)
    if not args.qasm.is_file():
        p.error('Source QASM must exist')
    if args.dqcc_root and (args.generator != DQCCAdapter.name or args.original_plan
                           or args.qr_map_root or args.qr_map_python):
        p.error('--dqcc-root requires --generator DQCC and replaces original_plan')
    if args.decross_mode is not None and args.generator != DeCrossAdapter.name:
        p.error('--decross-mode requires --generator DeCross')
    generator = None
    if args.generator != CaQRAdapter.name and any(
        value is not None for value in (args.caqr_root, args.caqr_target_width, args.caqr_width_basis)
    ):
        p.error('CaQR arguments require --generator QS-CaQR')
    if args.generator == DeCrossAdapter.name:
        from qubit_reuse_repair.circuits import CircuitError, load_qasm, normalize_circuit

        if args.original_plan or args.qr_map_root or args.qr_map_python:
            p.error('DeCross generates its own initial plan from the source')
        adapter = GENERATOR_ADAPTERS[args.generator]()
        try:
            circuit = normalize_circuit(load_qasm(args.qasm, include_dirs=(args.qasm.resolve().parent,)).circuit).circuit
            initial = adapter.generate(circuit, mode=args.decross_mode or 'default')
        except CircuitError as exc:
            p.error(f'{exc.code}: {exc}')
        plan = initial.plan
        generator = {'provenance': adapter.provenance, 'native_plan': initial.native_record()}
    elif args.generator == CaQRAdapter.name:
        from qubit_reuse_repair.circuits import load_qasm, normalize_circuit

        if args.original_plan or args.caqr_root is None or args.qr_map_root or args.qr_map_python:
            p.error('QS-CaQR requires --caqr-root in place of original_plan or QR-Map arguments')
        circuit = normalize_circuit(load_qasm(args.qasm, include_dirs=(args.qasm.parent,)).circuit).circuit
        adapter = CaQRAdapter(args.caqr_root)
        initial = adapter.generate(circuit, target_qubits=args.caqr_target_width,
                                   width_basis=args.caqr_width_basis or 'declared')
        plan = initial.plan
        generator = {'provenance': adapter.provenance, 'native_plan': initial.native_record(),
                     'source_qpy_sha256': initial.source_qpy_sha256, 'full_width': initial.full_width}
    elif args.dqcc_root:
        from qubit_reuse_repair.circuits import load_qasm, normalize_circuit

        circuit = normalize_circuit(load_qasm(args.qasm, include_dirs=(args.qasm.resolve().parent,)).circuit).circuit
        adapter = DQCCAdapter(args.dqcc_root)
        initial = adapter.generate(circuit)
        if initial.plan is None:
            p.error(f"Native DQCC plan is outside ASTER's plan domain: {initial.native_record()['aster']['reason']}")
        plan = initial.plan
        generator = {'provenance': adapter.provenance, 'native_plan': initial.native_record()}
    elif args.generator == QRMapAdapter.name:
        from qubit_reuse_repair.circuits import normalize_circuit

        if args.original_plan or not (args.qr_map_root and args.qr_map_python):
            p.error('QR-Map requires --qr-map-root and --qr-map-python in place of original_plan')
        circuit = normalize_circuit(QuantumCircuit.from_qasm_file(str(args.qasm))).circuit
        adapter = GENERATOR_ADAPTERS[args.generator](args.qr_map_root, args.qr_map_python)
        initial = adapter.generate(circuit)
        plan = initial.plan
        generator = {'provenance': adapter.provenance, 'native_plan': initial.native_record()}
    else:
        if not args.original_plan or not args.original_plan.is_file() or args.qr_map_root or args.qr_map_python:
            p.error('An explicit original plan JSON must exist for this mode')
        circuit=QuantumCircuit.from_qasm_file(str(args.qasm))
        plan=ReusePlan.from_json(args.original_plan.read_text(encoding='utf-8-sig'))
        if args.generator:
            plan = GENERATOR_ADAPTERS[args.generator]().to_common(circuit, plan)
    # All legal moves preserve active width and inactive declared qubits.
    inactive=circuit.num_qubits-len(plan.qubits)
    backend,cmap=create_router(args,plan.active_width+inactive)
    config=RepairConfig(objective=args.objective,search_policy=args.policy,model='none',
                        budget=args.budget,max_depth=args.max_depth,beam_width=args.beam_width,
                        search_seed=args.search_seed,final_selection=args.mode)
    limits=SearchLimits(raw_attempt_budget=args.raw_budget,
                       max_attempts_per_operator=args.max_attempts_per_operator)
    prepare_out_dir(args.out_dir,args.overwrite)
    outcome=repair_and_route(circuit,plan,config=config,backend=backend,limits=limits,
                             evaluation_seed=args.seed,control_second_seed=args.control_second_seed,
                             require_terminal_measurement=bool(args.dqcc_root) or args.generator == DeCrossAdapter.name)
    print('Search:',args.policy,'scored:',outcome.search.n_scored,'stop:',outcome.search.stop_reason)
    print('Original plan:',outcome.search.original.chains)
    print('Proposed plan:',outcome.search.selected.chains)
    print_result(outcome.physical)
    report={
        'schema':'phase6_search_route_v1',
        'source_qasm':str(args.qasm),
        'source_qasm_sha256':hashlib.sha256(args.qasm.read_bytes()).hexdigest(),
        'hardware':{'topology':args.topology,'physical_qubits':cmap.size(),
                    'directed_edges':list(map(list,cmap.get_edges()))},
        'routing_settings':backend.settings.to_dict(),
        'search':outcome.search.to_dict(),
        'timing':outcome.to_dict()['timing'],
        'selection':outcome.physical.to_dict(),
        'is_independent_model_validation':False,
        'warning':'model-free pilot, not trained Ridge; do not report as ML gain',
    }
    if generator is not None:
        report['initial_generator'] = generator
    save_routes(outcome.physical,args.out_dir,report=report)


if __name__=='__main__':main()
