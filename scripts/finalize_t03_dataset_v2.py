#!/usr/bin/env python3
"""Merge frozen T03 raw candidates; no parsing, normalization, or selection."""
import argparse, csv, hashlib, json, shutil, tempfile
from pathlib import Path, PurePosixPath
from collections import Counter, defaultdict


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(p, rows, fields):
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)


def dump(p, obj):
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def rel(s):
    p = PurePosixPath(s.replace('\\','/'))
    if not p.parts or p.is_absolute() or '..' in p.parts or ':' in p.parts[0]:
        raise ValueError(f'Unsafe path: {s}')
    return Path(*p.parts)


def verify(p, expected):
    if not expected or sha(p).lower() != expected.lower():
        raise ValueError(f'Hash mismatch: {p}')


def require(ok, msg):
    if not ok: raise ValueError(msg)


def copy(src, dst, expected):
    verify(src, expected); dst.parent.mkdir(parents=True, exist_ok=True)
    require(not dst.exists(), f'Existing destination: {dst}')
    shutil.copy2(src, dst); verify(dst, expected)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results', type=Path, default=Path('results'))
    args = ap.parse_args(); root = args.results.resolve()
    base = root/'t03_dataset_v1'; dest = root/'t03_dataset_v2'
    require(not dest.exists(), f'Output already exists: {dest}')
    mqt = root/'t03_mqt_extension_v1'; ae = root/'t03_mqt_ae_retry_v1'
    qa = root/'t03_reference_qaoa_v1'; gr = root/'t03_reference_grcs_v1'
    old = read(base/'benchmark_manifest.csv'); support = read(base/'support_files.csv')
    mr = read(mqt/'generation_report.csv'); ar = read(ae/'retry_report.csv')
    qr = read(qa/'generation_report.csv'); rr = read(gr/'generation_report.csv')
    require(len(old)==178 and len(support)==5, 'Unexpected v1 inventory')
    good = [r for r in mr if r['status']=='GENERATED']; bad = [r for r in mr if r['status']=='FAILED']
    require(len(mr)==48 and len(good)==42 and len(bad)==6, 'Unexpected MQT report')
    require(len(ar)==6 and all(r['status']=='QASM3_EXPORTED' for r in ar), 'AE retry incomplete')
    badmap = {r['benchmark_id']:r for r in bad}
    require(len(badmap)==6 and set(badmap)=={r['benchmark_id'] for r in ar} and all(r['family_provisional']=='ae' for r in bad), 'AE ID mismatch')
    require(len(qr)==len(rr)==12 and all(r['status']=='GENERATED' for r in qr+rr), 'Reference report incomplete')
    for r in old:
        require(r['copy_status']=='COPIED_VERIFIED', 'Unverified v1 row'); verify(base/rel(r['dataset_relative_path']),r['sha256']); verify(base/rel(r['dataset_relative_path']),r['copied_sha256'])
    for r in support: verify(base/rel(r['dataset_relative_path']),r['sha256'])
    fields = list(old[0])+['collection_batch','provenance_report','original_artifact_path','original_artifact_sha256','source_variant','semantic_status']
    rows=[]; evidence=[]; issues=read(base/'collection_issues.csv')
    groups=json.loads((base/'family_mapping.json').read_text(encoding='utf-8-sig'))
    for k, names in {'phase_estimation':['qpeinexact'],'vqe':['vqe_su2'],'adder':['cdkm_ripple_carry_adder'],'amplitude_estimation':['ae'],'qaoa':['qaoa','qaoa_u3r'],'random_circuit':['randomcircuit','grcs']}.items():
        groups[k]=sorted(set(groups.get(k,[])+names))
    fmap={name:k for k,names in groups.items() for name in names}
    with tempfile.TemporaryDirectory(prefix='.t03_v2_',dir=root) as tmp:
        out=Path(tmp)/'dataset'; shutil.copytree(base,out)
        for r in old:
            r.update(collection_batch='t03_dataset_v1', semantic_status='PENDING_T03B', family_id=fmap.get(r['family_original'],r['family_id']))
            verify(out/rel(r['dataset_relative_path']),r['sha256']); rows.append(r)
        for r in support: verify(out/rel(r['dataset_relative_path']),r['sha256'])
        # Preserve reports, plans, QPY, logs, graph JSON and original GRCS text.
        # QASM files are copied only once to raw/ and linked by manifest.
        for batch in (mqt,ae,qa,gr):
            for p in sorted(batch.rglob('*')):
                if not p.is_file() or p.suffix.lower()=='.qasm': continue
                target=Path('reports')/'extension_evidence'/batch.name/p.relative_to(batch)
                h=sha(p); copy(p,out/target,h)
                evidence.append(dict(batch=batch.name,source_relative_path=p.relative_to(batch).as_posix(),dataset_relative_path=target.as_posix(),sha256=h))
        def evidence_path(batch,p,h):
            p=rel(p); verify(batch/p,h)
            target=Path('reports')/'extension_evidence'/batch.name/p
            verify(out/target,h); return target.as_posix()
        def add(r,batch,path,h,source,family,variant,**extra):
            bid=r['benchmark_id']; n=int(r['num_qubits']); require(10<=n<=40,'Unexpected width')
            src=batch/rel(path); target=Path('raw')/batch.name/(bid+'.qasm')
            require(rel(bid).name==bid,'Unsafe ID'); copy(src,out/target,h)
            require(src.read_bytes().lstrip().startswith(b'OPENQASM 3'),f'Not QASM3: {src}')
            row={k:'' for k in fields}
            row.update(benchmark_id=bid,source=source,category='generated_extension',source_relative_path=path,dataset_relative_path=target.as_posix(),family_original=family,family_id=fmap.get(family,family),qasm_version='3.0',num_qubits=n,size_group='10-20' if n<=20 else '21-30' if n<=30 else '31-40',analysis_scope='PRIMARY_CANDIDATE',bytes=src.stat().st_size,sha256=h.lower(),copied_sha256=h.lower(),inventory_status='INVENTORIED',copy_status='COPIED_VERIFIED',repair_status='NOT_EVALUATED',semantic_status='PENDING_T03B',collection_batch=batch.name,source_variant=variant,archive_status='GENERATED_REPORT',includes='stdgates.inc',provenance_report=(Path('reports')/'extension_evidence'/batch.name/('retry_report.csv' if batch==ae else 'generation_report.csv')).as_posix())
            row.update(extra); rows.append(row); print(bid,'COPIED_VERIFIED')
        for r in good:
            add(r,mqt,r['relative_path'],r['sha256'],'MQT Bench',r['family_provisional'],'INDEP_opt0',source_version=r['source_version'],qiskit_version=r['qiskit_version'],seed=r['seed'],generator_parameters=r['generator_parameters'])
        for r in ar:
            orig=badmap[r['benchmark_id']]; p=evidence_path(ae,r['qpy_path'],r['qpy_sha256'])
            add(r,ae,r['qasm_path'],r['qasm_sha256'],'MQT Bench','ae','INDEP_opt0_local_matrix_export',source_version=orig['source_version'],qiskit_version=orig['qiskit_version'],seed=orig['seed'],generator_parameters=orig['generator_parameters'],original_artifact_path=p,original_artifact_sha256=r['qpy_sha256'],metadata_note='Initial QASM3 export failed; recovered via locally checked matrix gate replacements; full roundtrip pending.')
            issues.append(dict(benchmark_id=r['benchmark_id'],source='MQT Bench',source_relative_path=r['qasm_path'],issue='INITIAL_EXPORT_FAILURE_RECOVERED',detail='Original failure and recovery reports retained; semantic roundtrip pending T03B.'))
        config=json.loads((qa/'generation_config.json').read_text(encoding='utf-8-sig'))
        for r in qr:
            p=evidence_path(qa,r['graph_path'],r['graph_sha256'])
            add(r,qa,r['output'],r['sha256'],'Reference QAOA','qaoa_u3r','reference_style_not_original_paper_instance',qiskit_version=config['versions']['qiskit'],seed=r['graph_seed'],generator_parameters=json.dumps({k:r[k] for k in ('p','graph_seed','angle_seed','graph_id','gamma','beta','connected','edges')}),original_artifact_path=p,original_artifact_sha256=r['graph_sha256'])
        for r in rr:
            p=evidence_path(gr,'original/'+PurePosixPath(r['source_member']).name,r['source_sha256'])
            add(r,gr,'raw/'+r['output_file'],r['output_sha256'],'Reference GRCS','grcs','official_source_transcribed_terminal_readout',source_version=r['source_commit'],source_archive_sha256=r['archive_sha256'],archive_member=r['source_member'],archive_status='ORIGINAL_MEMBER_HASH_VERIFIED',generator_parameters=json.dumps({k:r[k] for k in ('grid','maxcycle','instance','measurement_policy')}),original_artifact_path=p,original_artifact_sha256=r['source_sha256'],metadata_note='Official GRCS gate sequence; terminal measurements added; cycle index is not logical depth.')
        require(len(rows)==250 and len({r['benchmark_id'] for r in rows})==250,'Candidate count or ID collision')
        expected=Counter({'MQT Bench':64,'QASMBench':132,'SupermarQ':30,'Reference QAOA':12,'Reference GRCS':12})
        require(Counter(r['source'] for r in rows)==expected,'Source count mismatch')
        require(len(list((out/'raw').rglob('*.qasm')))==250,'Raw file count mismatch')
        hashes=defaultdict(list)
        for r in rows: hashes[r['sha256'].lower()].append(r)
        duplicates=[]
        for h, members in hashes.items():
            for r in members:
                r['duplicate_group_size']=len(members)
                if len(members)>1: duplicates.append(dict(sha256=h,benchmark_id=r['benchmark_id'],dataset_relative_path=r['dataset_relative_path']))
        write(out/'benchmark_manifest.csv',rows,fields)
        write(out/'collection_issues.csv',issues,['benchmark_id','source','source_relative_path','issue','detail'])
        write(out/'extension_evidence.csv',evidence,['batch','source_relative_path','dataset_relative_path','sha256'])
        write(out/'exact_byte_duplicates.csv',duplicates,['sha256','benchmark_id','dataset_relative_path'])
        dump(out/'family_mapping.json',groups)
        sources=json.loads((base/'sources.json').read_text(encoding='utf-8-sig'))
        dump(out/'sources.json',{'v1_sources':sources,'extension_batches':{b.name:{'evidence_root':f'reports/extension_evidence/{b.name}'} for b in (mqt,ae,qa,gr)},'reference_qaoa':config,'reference_grcs':{'repository':'https://github.com/sboixo/GRCS','commits':sorted({r['source_commit'] for r in rr})}})
        summary=dict(raw_candidates=len(rows),source_counts=dict(expected),analysis_scope_counts=dict(Counter(r['analysis_scope'] for r in rows)),family_count=len({r['family_id'] for r in rows}),exact_byte_duplicate_groups=sum(len(v)>1 for v in hashes.values()),unique_raw_byte_hashes=len(hashes),copy_status=dict(Counter(r['copy_status'] for r in rows)),extension_evidence_files=len(evidence),collection_issues=dict(Counter(r['issue'] for r in issues)),support_files=len(support),excluded_transpiled_variants=120,semantic_validation='PENDING_T03B',repairability='NOT_EVALUATED')
        require(summary['analysis_scope_counts'].get('PRIMARY_CANDIDATE')==148,'Unexpected primary count')
        dump(out/'summary.json',summary)
        (out/'README.md').write_text('# ASTER T03 dataset v2\n\n250 raw candidates; v1 preserved separately. No performance-based selection. All raw copies checked against recorded SHA-256. Exact byte duplicate aliases retained and listed; canonical deduplication and semantics pending T03B. Extension evidence includes original AE QPY, GRCS text, QAOA graph data and failure logs. Original report paths are relative to their original batches; use manifest for relocated QASM paths. Reference QAOA is newly generated, not exact paper instances; GRCS has added terminal measurements. Family grouping is provisional and conservative. Repairability pending T05.\n',encoding='utf-8')
        require(not dest.exists(),'Destination appeared during merge'); out.rename(dest)
    print(json.dumps(summary,indent=2)); print('Dataset:',dest)

if __name__=='__main__': main()
