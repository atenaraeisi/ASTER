#!/usr/bin/env python3
"""ASTER T03: new U3R MaxCut QAOA cases inspired by GidNET/DeCross.
Not exact original paper instances. No routing, transpilation or reuse selection.
"""
import argparse
import csv
import hashlib
import json
import math
import random
import sys
from importlib.metadata import version
from pathlib import Path

SIZES = (16, 24, 32)
SEEDS = (20261221, 20261222)
DEPTHS = (1, 2)
PAPER = "https://arxiv.org/abs/2410.08817"
DECROSS = "https://doi.org/10.1103/PhysRevX.13.041057"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    from qiskit import QuantumCircuit, qasm3
    import networkx as nx

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('results/t03_reference_qaoa_v1'))
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error('Output must be new or empty; preserve earlier results.')
    raw = out / 'raw'
    graphs = out / 'graphs'
    raw.mkdir(parents=True, exist_ok=True)
    graphs.mkdir()
    versions = {'python': sys.version, 'qiskit': version('qiskit'), 'networkx': version('networkx')}
    config = {'source': 'ASTER-generated reference-style QAOA', 'papers': [PAPER, DECROSS],
              'sizes': SIZES, 'graph_seeds': SEEDS, 'p': DEPTHS, 'degree': 3,
              'graph_algorithm': 'networkx.random_regular_graph',
              'edge_order': 'lexicographic sorted endpoint pairs',
              'angles': 'independent Python Random derived from n and graph seed; gamma in [0,2pi), beta in [0,pi); no classical optimization; p=1 uses prefix of p=2',
              'hamiltonians': 'HC=sum((I-ZZ)/2), HB=sum(X); global scalar cost phase omitted',
              'versions': versions, 'no_routing_or_transpilation': True}
    (out / 'generation_config.json').write_text(json.dumps(config, indent=2)+'\n', encoding='utf-8')
    fields = ['benchmark_id','family','source','num_qubits','p','graph_seed','angle_seed','graph_id','graph_sha256','graph_path','edges','connected','instruction_count','two_qubit_gate_count','logical_depth','gamma','beta','output','sha256','status','error']
    failures = 0
    with (out / 'generation_report.csv').open('x', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for n in SIZES:
            for seed in SEEDS:
                graph_id = f'u3r_n{n}_s{seed}'
                graph = nx.random_regular_graph(3, n, seed=seed)
                edges = sorted(tuple(sorted(e)) for e in graph.edges())
                assert len(edges) == 3*n//2 and all(d == 3 for _, d in graph.degree())
                angle_seed = seed*1000+n
                rng = random.Random(angle_seed)
                gamma = [rng.uniform(0, 2*math.pi) for _ in DEPTHS]
                beta = [rng.uniform(0, math.pi) for _ in DEPTHS]
                graph_data = (json.dumps({'n': n, 'graph_seed': seed, 'angle_seed': angle_seed, 'edges': edges, 'gamma': gamma, 'beta': beta}, indent=2)+'\n').encode('utf-8')
                graph_path = graphs / (graph_id+'.json')
                graph_path.write_bytes(graph_data)
                for p in DEPTHS:
                    bid = f'ref_qaoa_{graph_id}_p{p}'
                    row = dict(benchmark_id=bid, family='qaoa', source='ASTER-generated U3R reference-style', num_qubits=n,
                               p=p, graph_seed=seed, angle_seed=angle_seed, graph_id=graph_id,
                               graph_sha256=sha(graph_data), graph_path=graph_path.relative_to(out).as_posix(),
                               edges=len(edges), connected=nx.is_connected(graph), gamma=json.dumps(gamma[:p]), beta=json.dumps(beta[:p]))
                    try:
                        qc = QuantumCircuit(n, n, name=bid)
                        qc.h(range(n))
                        for layer in range(p):
                            for u, v in edges:
                                qc.rzz(-gamma[layer], u, v)
                            qc.rx(2*beta[layer], range(n))
                        qc.measure(range(n), range(n))
                        count = len(qc.data)
                        twoq = sum(len(i.qubits)==2 for i in qc.data)
                        assert count == 2*n + p*(n+len(edges)) and twoq == p*len(edges)
                        text = qasm3.dumps(qc).encode('utf-8')
                        path = raw / (bid+'.qasm')
                        path.write_bytes(text)
                        row.update(instruction_count=count, two_qubit_gate_count=twoq,
                                   logical_depth=qc.depth(), output=path.relative_to(out).as_posix(), sha256=sha(text), status='GENERATED', error='')
                    except Exception as exc:
                        failures += 1
                        row.update(status='FAILED', error=f'{type(exc).__name__}: {exc}')
                    writer.writerow(row)
                    f.flush()
                    print(bid, row['status'], flush=True)
    print(f'Generated {len(SIZES)*len(SEEDS)*len(DEPTHS)-failures}/12; report: {out / "generation_report.csv"}')
    return int(bool(failures))

if __name__ == '__main__':
    sys.exit(main())
