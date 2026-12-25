#!/usr/bin/env python3
"""Matched before/after compiler, depth, exact readout and frozen Ridge audit.

Run with Python 3.10/3.11 and Qiskit 0.45.3. Never fits or changes checkpoints.
Includes all discovered local plan files by default; records missing/rejected cases.
The reference pool is fixed to the common successfully compiled plans, not a
reproduction of historical training pools. No physical-gain claim is made.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    keys = sorted({key for row in rows for key in row})
    with path.open('w', newline='', encoding='utf-8') as f:
        if keys:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader(); writer.writerows(rows)


def error(exc):
    return f'{type(exc).__name__}: {exc}'


def run(args):
    import qiskit
    if qiskit.__version__ != '0.45.3':
        raise RuntimeError(f'Expected Qiskit 0.45.3; got {qiskit.__version__}')
    from qiskit import QuantumCircuit
    import qubit_reuse_repair as new
    from qubit_reuse_repair.compiler.semantic_audit import exact_classical_distribution, total_variation_distance
    from qubit_reuse_repair.features.legacy_reset import normalize_reset_for_depth as normalize_new
    snapshot = ROOT/'scripts/audit_reference/original_source.zip'
    sys.path.insert(0, str(snapshot))
    import aster_baseline as old
    from aster_baseline.features.legacy_reset import normalize_reset_for_depth as normalize_old
    import importlib
    versions = [('old', old, normalize_old), ('new', new, normalize_new)]
    checkpoints = sorted((ROOT/'pilot_models').glob('*_one_step_*.json'))
    cases = [(ROOT/'examples/sample_static.qasm', ROOT/'examples/sample_plan.json')]
    for plan in sorted((ROOT/'pilot_cases').rglob('*.plan.json')):
        cases.append((plan.with_name(plan.name.removesuffix('.plan.json')+'.qasm'), plan))
    if args.case_limit:
        cases = cases[:args.case_limit]
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    rows, score_rows, ranking, case_rows, reset_rows = [], [], [], [], []
    route_cases = 0
    for i, (qasm, plan_file) in enumerate(cases):
        label = str(plan_file.relative_to(ROOT))
        case = {'case':label, 'source':str(qasm.relative_to(ROOT))}
        if not qasm.exists():
            case_rows.append({**case,'status':'missing_source'}); continue
        try:
            source = QuantumCircuit.from_qasm_file(str(qasm))
            original = new.ReusePlan.from_json(plan_file.read_text(encoding='utf-8-sig'))
            compilers = {name: pkg.StaticPlanMaterializer(source) for name,pkg,_ in versions}
        except Exception as exc:
            case_rows.append({**case,'status':'setup_error','error':error(exc)}); continue
        case.update(source_sha256=sha(qasm), plan_sha256=sha(plan_file), source_width=source.num_qubits,
                    active_width=original.active_width)
        plans = {original.signature:original.chains}
        for name,pkg,_ in versions:
            checker = compilers[name].checker
            base = pkg.ReusePlan.from_chains(original.chains)
            verdict = checker.validate(base)
            case[name+'_original_status'] = verdict.reason
            if verdict.is_valid and args.neighbors:
                try:
                    ns, stats = pkg.ValidityAwareEngine(checker).neighbors(base,max_attempts_per_operator=args.attempts)
                    case[name+'_accepted_neighbors_within_cap'] = len(ns)
                    # No score/gain selection. Fixed signature order; union across revisions.
                    for n in sorted(ns,key=lambda n:n.plan.signature)[:args.neighbors]:
                        plans[n.plan.signature] = n.plan.chains
                except Exception as exc:
                    case[name+'_neighbor_error'] = error(exc)
        route_this = args.route_limit == 0 or route_cases < args.route_limit
        if route_this: route_cases += 1
        source_dist = None
        if source.num_qubits <= args.semantic_qubits:
            try: source_dist = exact_classical_distribution(source,max_qubits=args.semantic_qubits)
            except Exception as exc: case['source_semantic_error'] = error(exc)
        raw_depths = {name:{} for name,_,_ in versions}
        for sig,chains in sorted(plans.items()):
            row = {**case,'signature':sig,'chains':json.dumps(chains),'is_original':sig==original.signature}
            for name,pkg,normalize in versions:
                p = pkg.ReusePlan.from_chains(chains)
                compiler = compilers[name]
                verdict = compiler.checker.validate(p)
                row[name+'_validity'] = verdict.reason
                if not verdict.is_valid: continue
                try:
                    result = compiler.materialize(p); dyn = result.circuit
                    lowered = normalize(dyn)
                    ld, nd = (float(dyn.depth() or 0),float(lowered.depth() or 0))
                    row.update({name+'_logical_depth':ld,name+'_norm_depth':nd,
                                name+'_reset_count':result.emitted_reset_count,
                                name+'_aux_measurements':int(lowered.count_ops().get('measure',0))-result.compiled_measurement_count,
                                name+'_width':result.full_width})
                    raw_depths[name][sig] = (ld,nd)
                except Exception as exc:
                    row[name+'_compile_error'] = error(exc); continue
                if source_dist is not None:
                    try:
                        dp = exact_classical_distribution(dyn,max_qubits=args.semantic_qubits)
                        lp = exact_classical_distribution(lowered,output_bits=range(source.num_clbits),max_qubits=args.semantic_qubits)
                        row[name+'_source_tvd'] = total_variation_distance(source_dist,dp)
                        row[name+'_lowered_tvd'] = total_variation_distance(dp,lp)
                    except Exception as exc: row[name+'_semantic_error'] = error(exc)
                if route_this:
                    try:
                        router = pkg.QiskitSabreRouter(pkg.make_coupling_map('heavy_hex7'))
                        obs = router.route(dyn,seed=args.seed)
                        row[name+'_routed_depth'] = obs.routed_depth
                        row[name+'_swap_count'] = obs.swap_count
                    except Exception as exc: row[name+'_routing_error'] = error(exc)
            for key in ('logical_depth','norm_depth','reset_count','aux_measurements','width','routed_depth','swap_count'):
                if 'old_'+key in row and 'new_'+key in row:
                    row['delta_'+key] = row['new_'+key]-row['old_'+key]
            rows.append(row)
        common = sorted(set(raw_depths['old']) & set(raw_depths['new']))
        case['common_compiled_plans'] = len(common)
        case['status'] = 'processed'
        case_rows.append(case)
        if original.signature not in common or len(common)<2: continue
        for checkpoint_path in checkpoints:
            cp = json.loads(checkpoint_path.read_text(encoding='utf-8-sig'))
            objective = cp['objective']
            scores = {}
            for name,pkg,_ in versions:
                try:
                    prefix = pkg.__name__
                    local_plans = [pkg.ReusePlan.from_chains(plans[s]) for s in common]
                    origin = pkg.ReusePlan.from_chains(original.chains)
                    extractor = pkg.StructuralFeatureExtractor(source)
                    def depths(p): return raw_depths[name][p.signature]
                    if cp['protocol']=='materializer25_rawdelta_group_ridge_v1':
                        cls = importlib.import_module(prefix+'.search.materializer_ridge').MaterializerDeltaRidge
                        def provider(p):
                            ld,nd=depths(p); return {**extractor.extract(p),'logical_depth':ld,'norm_depth':nd}
                    elif cp['protocol']=='fixed_train_family_cv_25delta_ridge_v1':
                        cls = importlib.import_module(prefix+'.search.train_only').TrainOnlyDeltaRidge
                        bridge = importlib.import_module(prefix+'.features.pilot_bridge').PilotFeatureBridge
                        provider = bridge(extractor,depths,local_plans)
                    else: raise ValueError('unsupported checkpoint protocol')
                    model = cls(cp,provider,objective=objective)
                    scores[name] = {p.signature:model.score(origin,p,objective)[0] for p in local_plans}
                except Exception as exc:
                    ranking.append({'case':label,'checkpoint':checkpoint_path.name,'version':name,'error':error(exc)})
            if set(scores) != {'old','new'}: continue
            for sig in common:
                score_rows.append({'case':label,'checkpoint':checkpoint_path.name,'signature':sig,
                    'old_score':scores['old'][sig],'new_score':scores['new'][sig],
                    'score_delta':scores['new'][sig]-scores['old'][sig]})
            order = {name:sorted(common,key=lambda sig:(-vals[sig],sig)) for name,vals in scores.items()}
            ranking.append({'case':label,'checkpoint':checkpoint_path.name,'common_pool_size':len(common),
                            'same_ranking':order['old']==order['new'],'same_top1':order['old'][0]==order['new'][0],
                            'max_abs_score_delta':max(abs(scores['new'][s]-scores['old'][s]) for s in common)})
        if (i+1)%10==0: print(f'{i+1}/{len(cases)} cases visited',flush=True)
    # Directed reset regression numerical evidence, including stale ownership.
    for scenario in ('remeasure_stale_owner','overwritten','no_prior_measure','consecutive','gate_between'):
        qc=QuantumCircuit(2,3); qc.h(0); qc.cx(0,1)
        if scenario not in ('no_prior_measure','consecutive'): qc.measure(0,0)
        if scenario=='remeasure_stale_owner': qc.measure(0,1); qc.x(1); qc.measure(1,0)
        if scenario=='overwritten': qc.x(1); qc.measure(1,0)
        if scenario=='gate_between': qc.x(0)
        qc.reset(0)
        if scenario=='consecutive': qc.reset(0)
        qc.measure(0,2); qc.measure(1,0)
        row={'case':scenario,'logical_depth':qc.depth(),'reset_count':qc.count_ops().get('reset',0)}
        expected=exact_classical_distribution(qc)
        for name,_,norm in versions:
            try:
                lowered=norm(qc)
                row[name+'_norm_depth']=lowered.depth()
                row[name+'_aux_measurements']=lowered.count_ops().get('measure',0)-qc.count_ops().get('measure',0)
                row[name+'_tvd']=total_variation_distance(expected,exact_classical_distribution(lowered,output_bits=range(qc.num_clbits)))
            except Exception as exc: row[name+'_error']=error(exc)
        reset_rows.append(row)
    for filename,data in [('cases.csv',case_rows),('depth_comparison.csv',rows),('ridge_scores.csv',score_rows),('ridge_rankings.csv',ranking),('reset_regressions.csv',reset_rows)]:
        write_csv(out/filename,data)
    summary={'qiskit_version':qiskit.__version__,'python_version':sys.version,'baseline_sha256':sha(snapshot),
             'checkpoints':{p.name:sha(p) for p in checkpoints},'settings':vars(args),
             'cases_listed':len(cases),'cases_processed':sum(c['status']=='processed' for c in case_rows),
             'cases_missing_or_setup_error':sum(c['status']!='processed' for c in case_rows),
             'plan_rows':len(rows),'route_case_count':route_cases,
             'old_valid_new_rejected':sum(r.get('old_validity')=='ok_static' and r.get('new_validity')!='ok_static' for r in rows),
             'depth_changes':{k:sum(r.get('delta_'+k,0)!=0 for r in rows) for k in ('logical_depth','norm_depth','routed_depth','aux_measurements')},
             'matched_depth_rows':{k:sum('delta_'+k in r for r in rows) for k in ('logical_depth','norm_depth','routed_depth','aux_measurements')},
             'new_semantic_failures':sum(any(r.get('new_'+k,0)>1e-10 for k in ('source_tvd','lowered_tvd')) for r in rows)+sum(r.get('new_tvd',0)>1e-10 for r in reset_rows),
             'new_execution_errors':sum(any(k.startswith('new_') and k.endswith('_error') for k in r) for r in rows+case_rows+reset_rows),
             'source_semantic_errors':sum('source_semantic_error' in r for r in case_rows),
             'new_semantic_rows':sum('new_source_tvd' in r for r in rows),
             'new_semantic_not_run_rows':sum(r.get('new_validity')=='ok_static' and 'new_source_tvd' not in r for r in rows),
             'new_valid_rows':sum(r.get('new_validity')=='ok_static' for r in rows),
             'new_routing_rows':sum('new_routed_depth' in r for r in rows),
             'old_execution_errors':sum(any(k.startswith('old_') and k.endswith('_error') for k in r) for r in rows+case_rows+reset_rows),
             'ridge_ranking_comparisons':sum('same_ranking' in r for r in ranking),
             'ridge_ranking_changes':sum(r.get('same_ranking') is False for r in ranking),
             'ridge_top1_changes':sum(r.get('same_top1') is False for r in ranking),
             'ridge_errors':sum('error' in r for r in ranking),
             'scope':'Matched sampled plan/reference pools only; no training parity or physical gain certification. Missing sources, rejected plans, routing failures and untested cases are not successes.'}
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    print(json.dumps(summary,indent=2))
    # Exit 1 for a new implementation failure, 2 for missing/incomplete
    # comparison evidence, 0 for successful execution within the declared scope.
    if summary['new_semantic_failures'] or summary['new_execution_errors']:
        return 1
    if (summary['cases_missing_or_setup_error'] or summary['ridge_errors'] or
            summary['source_semantic_errors'] or not summary['new_semantic_rows'] or
            not summary['matched_depth_rows']['norm_depth']):
        return 2
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out-dir',default='reports/materializer_revision_local')
    p.add_argument('--case-limit',type=int,default=0,help='0: all available cases')
    p.add_argument('--neighbors',type=int,default=2,help='deterministic neighbors per version')
    p.add_argument('--attempts',type=int,default=60)
    p.add_argument('--route-limit',type=int,default=10,help='0: route all processed cases')
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--semantic-qubits',type=int,default=6)
    args=p.parse_args()
    if min(args.case_limit,args.neighbors,args.route_limit)<0 or args.attempts<1 or args.semantic_qubits<1:
        p.error('invalid audit limits')
    return run(args)

if __name__=='__main__': raise SystemExit(main())
