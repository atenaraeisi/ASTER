"""Retry only the failed AE export jobs, preserving the original QPY circuits.
Run from ASTER root in the same MQT environment; never overwrites v1 evidence.
A QASM3 export with local lowering is a separate representation, not raw QPY.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, subprocess, sys, time, traceback
from pathlib import Path
from importlib.metadata import version
from collections import Counter

BASE = Path('results/t03_mqt_extension_v1')
DEFAULT_OUT = Path('results/t03_mqt_ae_retry_v1')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def dump_json(p, obj):
    p.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf-8')

def worker(job, folder):
    import numpy as np
    from mqt.bench import BenchmarkLevel, get_benchmark
    from qiskit import qasm3, qpy, QuantumCircuit, transpile
    from qiskit.quantum_info import Operator

    opts = json.loads(job['generator_parameters'])
    opts.pop('level')
    qc = get_benchmark(level=BenchmarkLevel.INDEP, **opts)
    if qc.num_qubits != int(job['requested_size']):
        raise ValueError('Unexpected actual circuit width')
    meta = {'num_qubits': qc.num_qubits, 'num_clbits': qc.num_clbits,
            'original_instruction_count': len(qc.data), 'original_depth': qc.depth()}
    qpy_path = folder / 'original.qpy'
    with qpy_path.open('xb') as f:
        qpy.dump(qc, f)
    with qpy_path.open('rb') as f:
        restored = qpy.load(f)
    if len(restored) != 1 or (restored[0].num_qubits, restored[0].num_clbits, len(restored[0].data)) != (qc.num_qubits, qc.num_clbits, len(qc.data)):
        raise ValueError('QPY roundtrip dimension or instruction-count mismatch')
    meta.update(qpy_sha256=sha(qpy_path), qpy_roundtrip_structure='PASS',
                qpy_circuit_equality=bool(qc == restored[0]), status='QPY_ONLY', error='')
    dump_json(folder / 'metadata.json', meta)

    try:
        fixed = qc.copy()
        changes = []
        for i, item in enumerate(qc.data):
            op = item.operation
            arrays = [p for p in op.params if isinstance(p, np.ndarray) and p.ndim > 0]
            if not arrays:
                continue
            change = {'index': i, 'name': op.name, 'qubits': op.num_qubits,
                      'array_shapes': [list(p.shape) for p in arrays]}
            changes.append(change)
            # Bound local matrix operations. No global circuit decomposition or routing.
            if op.num_qubits > 4 or op.num_clbits or getattr(op, 'condition', None) is not None:
                raise ValueError(f'Unsafe/large matrix-valued operation at {i}: {op.name}')
            local = QuantumCircuit(op.num_qubits)
            local.append(op, range(op.num_qubits))
            lowered = transpile(local, basis_gates=['u', 'cx'], optimization_level=0,
                                seed_transpiler=int(job['seed']))
            if lowered.num_qubits != op.num_qubits or lowered.num_clbits or len(lowered.data) > 128:
                raise ValueError(f'Local decomposition exceeds budget at {i}')
            if not np.allclose(Operator(local).data, Operator(lowered).data, atol=1e-9, rtol=1e-9):
                raise ValueError(f'Local matrix comparison failed at {i} (including phase)')
            gate = lowered.to_gate()
            gate.name = f'ae_matrix_gate_{i}'
            fixed.data[i] = item.replace(operation=gate)
            change.update(local_instruction_count=len(lowered.data), local_matrix_check='PASS')
        meta['matrix_operations'] = changes
        # Keep original gates if export already works; otherwise use only the checked replacements.
        raw = qasm3.dumps(fixed).encode('utf-8')
        if not raw.lstrip().startswith(b'OPENQASM 3'):
            raise ValueError('Unexpected exporter header')
        if len(fixed.data) != len(qc.data):
            raise ValueError('Top-level instruction count changed')
        path = folder / 'candidate.qasm'
        path.write_bytes(raw)
        meta.update(status='QASM3_EXPORTED', qasm_sha256=sha(path),
                    qasm_instruction_count=len(fixed.data), qasm_depth=fixed.depth(),
                    qasm_roundtrip_validation='PENDING_T03B', error='')
    except Exception as e:
        meta.update(status='QPY_ONLY', error=f'{type(e).__name__}: {e}',
                    matrix_operations=locals().get('changes', []))
        traceback.print_exc()
    dump_json(folder / 'metadata.json', meta)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=DEFAULT_OUT)
    p.add_argument('--timeout', type=int, default=120)
    p.add_argument('--worker', type=Path)
    a = p.parse_args()
    if a.worker:
        worker(json.loads((a.worker / 'job.json').read_text(encoding='utf-8')), a.worker)
        return
    if a.timeout <= 0:
        p.error('timeout must be positive')
    versions = {k: version(k) for k in ('mqt.bench', 'qiskit')}
    if versions != {'mqt.bench': '2.4.0', 'qiskit': '2.6.3'}:
        raise SystemExit(f'Unexpected environment: {versions}')
    plan = json.loads((BASE / 'generation_plan.json').read_text(encoding='utf-8-sig'))['jobs']
    with (BASE / 'generation_report.csv').open(encoding='utf-8-sig', newline='') as f:
        failures = {r['benchmark_id'] for r in csv.DictReader(f) if r['status'] == 'FAILED' and r['family_provisional'] == 'ae'}
    jobs = [j for j in plan if j['benchmark_id'] in failures and j['family_provisional'] == 'ae']
    if len(jobs) != 6 or {int(j['requested_size']) for j in jobs} != {12,16,20,24,28,32}:
        raise SystemExit('Original six failed AE jobs not found; inspect generation plan/report')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    dump_json(out / 'retry_plan.json', {'versions': versions, 'source_plan_sha256': sha(BASE / 'generation_plan.json'), 'source_report_sha256': sha(BASE / 'generation_report.csv'), 'jobs': jobs, 'timeout': a.timeout})
    (out / 'requirements.txt').write_bytes(subprocess.check_output([sys.executable, '-m', 'pip', 'freeze']))
    fields = ['benchmark_id','requested_size','num_qubits','num_clbits','status','error','original_instruction_count','original_depth','qpy_roundtrip_structure','qpy_circuit_equality','qpy_sha256','qpy_path','qasm_sha256','qasm_path','qasm_instruction_count','qasm_depth','qasm_roundtrip_validation','matrix_operations','seconds']
    rows = []
    for j in jobs:
        name = j['benchmark_id']; folder = out / name; folder.mkdir()
        dump_json(folder / 'job.json', j)
        start = time.monotonic(); row = {'benchmark_id':name,'requested_size':j['requested_size']}
        with (folder / 'worker.log').open('wb') as log:
            try:
                proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker', str(folder)], stdout=log, stderr=subprocess.STDOUT, timeout=a.timeout)
                if proc.returncode: row.update(status='FAILED', error=f'Worker exit {proc.returncode}; see worker.log')
            except subprocess.TimeoutExpired:
                row.update(status='TIMEOUT', error=f'Exceeded {a.timeout}s; see worker.log')
        if (folder / 'metadata.json').exists():
            meta = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
            if row.get('status') in ('FAILED','TIMEOUT'):
                meta.update(status=row['status'], error=row['error'])
            row.update(meta)
            if row.get('qpy_sha256') and (folder / 'original.qpy').is_file() and sha(folder / 'original.qpy') == row['qpy_sha256']:
                row['qpy_path'] = (folder / 'original.qpy').relative_to(out).as_posix()
            if row.get('status') == 'QASM3_EXPORTED':
                if sha(folder / 'candidate.qasm') != row['qasm_sha256']:
                    raise RuntimeError('QASM hash mismatch')
                row['qasm_path'] = (folder / 'candidate.qasm').relative_to(out).as_posix()
        row['matrix_operations'] = json.dumps(row.get('matrix_operations', []))
        row['seconds'] = round(time.monotonic()-start, 3)
        rows.append(row)
        with (out / 'retry_report.csv').open('w', encoding='utf-8', newline='') as f:
            w=csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
        print(name, row.get('status'), row.get('error',''), flush=True)
    print('Statuses:', dict(Counter(r['status'] for r in rows)))
    print('Report:', out / 'retry_report.csv')

if __name__ == '__main__': main()
