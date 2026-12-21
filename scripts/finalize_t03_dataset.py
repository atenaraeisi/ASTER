"""Package the audited T-03 raw benchmark collection without rewriting QASM.
Run from the ASTER project root with Python 3.9+. Standard library only.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import zipfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path, PurePosixPath

# Archive SHA-256 values measured on Mohammad's machine.
ARCHIVES = {
    'QASMBench': ('QASMBench-master.zip', 'd3fb6062c44419edaade5cb32fe22dbf2c23d9c940ddbfa16c8deb9cbbaa78fb'),
    'MQT Bench': ('results.zip', '04a7be4d9b8fce04bc8e69efdb18fc7022cb1bdd7737666d3f476c52e8347a28'),
}
ARCHIVE_ALIAS = 'results(1).zip'
RUNS = ('t03_supermarq_raw_v1', 't03_supermarq_variational_v1')
SLUG = {'QASMBench': 'qasmbench', 'MQT Bench': 'mqtbench', 'SupermarQ': 'supermarq'}
# Conservative group IDs for later family-disjoint splitting, not equivalence claims.
FAMILY_GROUPS = {
    'ghz_cat_state': ('ghz', 'ghz_state', 'cat', 'cat_state'),
    'adder': ('adder', 'bigadder'),
    'multiplier': ('multiply', 'multiplier'),
    'qft': ('qft', 'inverseqft'),
    'phase_estimation': ('qpe', 'pea', 'ipea'),
    'vqe': ('vqe', 'vqe_uccsd'),
    'ising_simulation': ('ising', 'hamiltonian_simulation'),
    'quantum_volume': ('qv_n32', 'qv_n100'),
    'factorization': ('factor247', 'qf21', 'shor'),
    'quantum_error_correction': ('qec_en', 'qec_sm', 'qec9xz', 'error_correctiond3'),
    'gcm': ('gcm_h6',),
}
FAMILY_MAP = {name: group for group, names in FAMILY_GROUPS.items() for name in names}
MANIFEST_FIELDS = [
    'benchmark_id', 'source', 'source_version', 'source_archive_sha256',
    'archive_member', 'archive_status', 'category', 'source_relative_path',
    'dataset_relative_path', 'family_original', 'family_id', 'qasm_version',
    'inferred_qasm_version', 'num_qubits', 'size_group', 'analysis_scope',
    'bytes', 'sha256', 'copied_sha256', 'generator_parameters', 'seed',
    'qiskit_version', 'includes', 'include_context_candidates', 'inventory_status',
    'metadata_note', 'copy_status', 'duplicate_group_size', 'repair_status', 'error',
]
ISSUE_FIELDS = ['benchmark_id', 'source', 'source_relative_path', 'issue', 'detail']
SUPPORT_FIELDS = ['source', 'source_relative_path', 'dataset_relative_path', 'sha256',
                  'archive_member', 'archive_status']


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def sha(path):
    with path.open('rb') as f:
        return digest(f)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def json_write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def safe_rel(value):
    rel = PurePosixPath(value.replace('\\', '/'))
    if rel.is_absolute() or '..' in rel.parts or not rel.parts or ':' in rel.parts[0]:
        raise ValueError(f'Unsafe source-relative path: {value}')
    return Path(*rel.parts)


def zip_match(archive, rel, expected):
    suffix = rel.as_posix()
    matches = [info for info in archive.infolist() if not info.is_dir()
               and (info.filename == suffix or info.filename.endswith('/' + suffix))]
    if not matches:
        return '', 'NOT_FOUND'
    matched = []
    for member in matches:
        with archive.open(member) as f:
            if digest(f) == expected:
                matched.append(member.filename)
    if len(matched) == 1:
        return matched[0], 'VERIFIED'
    if not matched:
        return ';'.join(info.filename for info in matches), 'HASH_MISMATCH'
    return ';'.join(matched), 'AMBIGUOUS'


def scope(n):
    if not n:
        return 'WIDTH_REVIEW'
    n = int(n)
    if n <= 5:
        return 'SMALL_VALIDATION'
    if n <= 9:
        return 'SMALL_BENCHMARK'
    if n <= 40:
        return 'PRIMARY_CANDIDATE'
    return 'LARGE_SCALABILITY'


def literal_includes(path):
    """Scan simple literal include directives; not a QASM parser."""
    found = set()
    in_comment = False
    with path.open(encoding='utf-8-sig') as f:
        for line in f:
            if not in_comment and all(x not in line for x in ('include', '/*', '*/')):
                continue
            clean = ''
            for part in re.split(r'(/\*|\*/|//)', line):
                if part == '/*':
                    in_comment = True
                elif part == '*/':
                    in_comment = False
                elif part == '//' and not in_comment:
                    break
                elif not in_comment:
                    clean += part
            found.update(re.findall(r'\binclude\s+"([^"\n]+)"\s*;', clean))
    return sorted(found)


def include_candidates(includes, file_path, source_root, dataset_root, out, support_hashes):
    """Record all candidate ancestor paths; do not select a parser's include policy."""
    result = {}
    parent = file_path.parent
    dirs = [parent, *parent.parents]
    dirs = [d for d in dirs if d == source_root or source_root in d.parents]
    for name in includes:
        candidates = []
        try:
            rel_include = safe_rel(name)
        except ValueError:
            result[name] = {'status': 'REVIEW_NONLOCAL_PATH', 'candidates': []}
            continue
        for folder in dirs:
            candidate = dataset_root / folder.relative_to(source_root) / rel_include
            key = candidate.relative_to(out).as_posix()
            if key in support_hashes:
                candidates.append({'path': key, 'sha256': support_hashes[key]})
        if len(candidates) > 1:
            state = 'MULTIPLE_LOCAL_CANDIDATES'
        elif candidates:
            state = 'LOCAL_CANDIDATE'
        elif name in ('qelib1.inc', 'stdgates.inc'):
            state = 'STANDARD_INCLUDE_CANDIDATE'
        else:
            state = 'UNRESOLVED'
        result[name] = {'status': state, 'candidates': candidates}
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project-root', type=Path, default=Path.cwd())
    ap.add_argument('--downloads', type=Path, default=Path.home() / 'Downloads')
    ap.add_argument('--output', type=Path, default=Path('results/t03_dataset_v1'))
    args = ap.parse_args()
    project = args.project_root.resolve()
    downloads = args.downloads.resolve()
    out = args.output if args.output.is_absolute() else project / args.output
    out = out.resolve()
    inventory_dir = project / 'results/t03_inventory_v1'
    rows = read_csv(inventory_dir / 'inventory.csv')
    roots = {'MQT Bench': downloads / 'results',
             'QASMBench': downloads / 'QASMBench-master/QASMBench-master'}
    runs = {run: project / 'results' / run for run in RUNS}
    for p in [*roots.values(), *runs.values()]:
        if not p.is_dir():
            raise FileNotFoundError(p)
    if out.exists():
        raise FileExistsError(f'Output already exists; choose a fresh --output: {out}')
    if not rows:
        raise ValueError('Inventory contains no rows')
    # Verify both archive identities before creating anything.
    provenance = {}
    for source, (name, expected) in ARCHIVES.items():
        path = downloads / name
        actual = sha(path)
        if actual != expected:
            raise ValueError(f'Source archive SHA-256 changed: {path}\nExpected {expected}\nActual {actual}')
        provenance[source] = {'archive_filename': name, 'archive_sha256': actual,
                              'archive_bytes': path.stat().st_size, 'upstream_version': 'UNKNOWN'}
    alias = downloads / ARCHIVE_ALIAS
    if alias.exists():
        alias_hash = sha(alias)
        provenance['MQT Bench']['archive_alias'] = {
            'filename': alias.name, 'sha256': alias_hash,
            'same_bytes': alias_hash == provenance['MQT Bench']['archive_sha256'],
        }
    provenance['SupermarQ'] = {
        'source_version': sorted(set(r['source_version'] for r in rows if r['source'] == 'SupermarQ')),
        'generator_runs': list(RUNS),
        'note': 'Generated with the package circuit APIs and QASM3 exporter; report and environment preserved.'
    }
    provenance['QASMBench']['source_url'] = 'https://github.com/pnnl/QASMBench'
    provenance['MQT Bench']['note'] = 'Original downloaded benchmark archive; upstream package version not verified.'

    out.mkdir(parents=True, exist_ok=False)
    (out / 'raw').mkdir()
    reports = out / 'reports'
    reports.mkdir()
    # Preserve collection and generation evidence, scripts, and dependency lock snapshots.
    for path in sorted(inventory_dir.glob('*.csv')):
        shutil.copy2(path, reports / ('inventory_' + path.name))
    for run, root in runs.items():
        target = reports / run
        target.mkdir()
        for name in ('generation_report.csv', 'requirements.txt'):
            if (root / name).is_file():
                shutil.copy2(root / name, target / name)
    for name in ('generate_t03_supermarq.py', 'generate_t03_supermarq_variational.py',
                 'inventory_t03_benchmarks.py'):
        src = project / 'scripts' / name
        if src.is_file():
            shutil.copy2(src, reports / name)
    shutil.copy2(Path(__file__).resolve(), reports / 'finalize_t03_dataset.py')
    requirements = runs[RUNS[0]] / 'requirements.txt'
    if requirements.is_file():
        provenance['SupermarQ']['environment_snapshot_sha256'] = sha(requirements)
    for directory, name in [('t03_mqt_conversion_v1', 'conversion_report.csv'),
                            ('t03_mqt_semantic_v1', 'semantic_validation.csv')]:
        path = project / 'results' / directory / name
        if path.is_file():
            shutil.copy2(path, reports / ('previous_' + name))

    support = []
    support_hashes = {}
    issues = []
    manifest = []
    counts_by_hash = Counter(r['sha256'] for r in rows if r.get('sha256'))
    seen_ids = set()
    with ExitStack() as stack:
        zips = {source: stack.enter_context(zipfile.ZipFile(downloads / pair[0]))
                for source, pair in ARCHIVES.items()}
        for source, archive in zips.items():
            comment = archive.comment.decode('utf-8', errors='replace').strip()
            provenance[source]['archive_comment'] = comment
            if re.fullmatch(r'[0-9a-fA-F]{40}', comment):
                provenance[source]['possible_git_commit_from_archive_comment'] = comment.lower()
            source_root = roots[source]
            dataset_root = out / 'raw' / SLUG[source]
            files = set(source_root.rglob('*.inc'))
            for name in ('LICENSE', 'NOTICE', 'README.md'):
                if (source_root / name).is_file():
                    files.add(source_root / name)
            for path in sorted(files):
                rel = path.relative_to(source_root)
                dest = dataset_root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                expected = sha(path)
                shutil.copy2(path, dest)
                if sha(dest) != expected:
                    raise IOError(f'Supporting file copy mismatch: {path}')
                member, status = zip_match(archive, rel, expected)
                key = dest.relative_to(out).as_posix()
                support_hashes[key] = expected
                support.append(dict(source=source, source_relative_path=rel.as_posix(),
                                    dataset_relative_path=key, sha256=expected,
                                    archive_member=member, archive_status=status))
                if status != 'VERIFIED':
                    issues.append(dict(benchmark_id='', source=source, source_relative_path=rel.as_posix(),
                                       issue='SUPPORT_ARCHIVE_' + status, detail=member))

        for i, old in enumerate(rows, 1):
            source = old['source']
            rel = safe_rel(old['source_relative_path'])
            category = old.get('category', '')
            if source == 'SupermarQ':
                root = runs[category]
                dataset_root = out / 'raw' / SLUG[source] / category
            else:
                root = roots[source]
                dataset_root = out / 'raw' / SLUG[source]
            src = root / rel
            dest = dataset_root / rel
            path_id = hashlib.sha256(f'{source}/{category}/{rel.as_posix()}'.encode()).hexdigest()[:12]
            bid = f'{SLUG[source]}__{src.stem}__{path_id}'
            if bid in seen_ids:
                raise ValueError(f'Duplicate benchmark ID: {bid}')
            seen_ids.add(bid)
            family = old.get('family_provisional', '').lower()
            row = {k: '' for k in MANIFEST_FIELDS}
            row.update(benchmark_id=bid, source=source, source_version=old['source_version'],
                       source_archive_sha256=provenance[source].get('archive_sha256', ''),
                       category=category, source_relative_path=rel.as_posix(),
                       family_original=family, family_id=FAMILY_MAP.get(family, family or 'UNKNOWN'),
                       qasm_version=old.get('qasm_version', ''), num_qubits=old.get('num_qubits', ''),
                       size_group=old.get('size_group', ''), analysis_scope=scope(old.get('num_qubits')),
                       bytes=old.get('bytes', ''), sha256=old.get('sha256', ''),
                       generator_parameters=old.get('generator_parameters', ''), seed=old.get('seed', ''),
                       qiskit_version=old.get('qiskit_version', ''), inventory_status=old['status'],
                       duplicate_group_size=counts_by_hash.get(old.get('sha256', ''), 0),
                       repair_status='NOT_EVALUATED')

            def issue(kind, detail):
                issues.append(dict(benchmark_id=bid, source=source, source_relative_path=rel.as_posix(),
                                   issue=kind, detail=detail))

            if old['status'] != 'INVENTORIED':
                if source == 'QASMBench' and src.name == 'sat_n11.qasm' and not old.get('qasm_version'):
                    row['inferred_qasm_version'] = '2.0'
                    row['metadata_note'] = ('Missing OPENQASM header in original; likely QASM2 syntax. '
                                            'Preserve raw bytes; header handling deferred to T-03B.')
                    issue('MISSING_OPENQASM_HEADER', row['metadata_note'])
                else:
                    row['metadata_note'] = old.get('error') or 'Inventory metadata requires review.'
                    issue(old['status'], row['metadata_note'])

            try:
                if not row['sha256'] or sha(src) != row['sha256']:
                    raise ValueError('Source file SHA-256 differs from inventory or is unavailable')
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    raise FileExistsError(dest)
                partial = dest.with_name(dest.name + '.partial')
                try:
                    shutil.copy2(src, partial)
                    actual = sha(partial)
                    if actual != row['sha256']:
                        raise IOError('Copied file SHA-256 differs from inventory')
                    partial.replace(dest)
                finally:
                    if partial.exists():
                        partial.unlink()
                row['copied_sha256'] = actual
                row['dataset_relative_path'] = dest.relative_to(out).as_posix()
                row['copy_status'] = 'COPIED_VERIFIED'
            except Exception as exc:
                row['copy_status'] = 'COPY_FAILED'
                row['error'] = f'{type(exc).__name__}: {exc}'
                issue('COPY_FAILED', row['error'])

            if row['copy_status'] == 'COPIED_VERIFIED':
                try:
                    includes = literal_includes(dest)
                    contexts = include_candidates(includes, src, root, dataset_root, out, support_hashes)
                    row['includes'] = json.dumps(includes)
                    row['include_context_candidates'] = json.dumps(contexts, sort_keys=True)
                    for name, info in contexts.items():
                        if info['status'] in ('UNRESOLVED', 'REVIEW_NONLOCAL_PATH'):
                            issue('INCLUDE_' + info['status'], name)
                except Exception as exc:
                    issue('INCLUDE_SCAN_FAILED', f'{type(exc).__name__}: {exc}')
                if source in zips:
                    try:
                        member, status = zip_match(zips[source], rel, row['sha256'])
                    except Exception as exc:
                        member, status = '', 'ARCHIVE_READ_FAILED'
                        issue(status, str(exc))
                    row['archive_member'], row['archive_status'] = member, status
                    if status != 'VERIFIED':
                        issue('ARCHIVE_' + status, member)
                else:
                    row['archive_status'] = 'GENERATED_REPORT'
            manifest.append(row)
            print(f'[{i}/{len(rows)}] {source}: {rel.name} {row["copy_status"]}', flush=True)

    # Include any failed generation attempts instead of silently excluding them.
    for old in read_csv(inventory_dir / 'generation_failures.csv'):
        issues.append(dict(benchmark_id=old['benchmark_id'], source='SupermarQ',
                           source_relative_path=old['run'], issue=old['status'], detail=old['error']))
    write_csv(out / 'benchmark_manifest.csv', manifest, MANIFEST_FIELDS)
    write_csv(out / 'collection_issues.csv', issues, ISSUE_FIELDS)
    write_csv(out / 'support_files.csv', support, SUPPORT_FIELDS)
    json_write(out / 'sources.json', provenance)
    json_write(out / 'family_mapping.json', FAMILY_GROUPS)
    summary = {
        'raw_candidates': len(manifest),
        'source_counts': dict(Counter(r['source'] for r in manifest)),
        'copy_status': dict(Counter(r['copy_status'] for r in manifest)),
        'archive_status': dict(Counter(r['archive_status'] for r in manifest)),
        'analysis_scope_counts': dict(Counter(r['analysis_scope'] for r in manifest)),
        'family_count': len(set(r['family_id'] for r in manifest)),
        'exact_byte_duplicate_groups': sum(n > 1 for n in counts_by_hash.values()),
        'collection_issues': dict(Counter(i['issue'] for i in issues)),
        'support_files': len(support),
        'excluded_transpiled_variants': len(read_csv(inventory_dir / 'transpiled_exclusions.csv')),
    }
    json_write(out / 'summary.json', summary)
    (out / 'README.md').write_text(
        '# ASTER T-03: Raw benchmark collection\n\n'
        'All collected candidate circuits retain their original bytes; generated SupermarQ QASM3 files '
        'retain their first exported representation. The collection is independent of ASTER performance.\n\n'
        '- `benchmark_manifest.csv`: one row per inventoried raw candidate, with stable IDs and original source labels.\n'
        '- `raw/`: copied files and preserved source-relative include files.\n'
        '- `sources.json`: local archive identity and generator provenance. Upstream versions are not inferred from hashes.\n'
        '- `collection_issues.csv`: metadata, source matching and copy issues (including headerless SAT).\n'
        '- `support_files.csv`: copied includes and documentation; `include_context_candidates` records possible '
        'include locations without choosing precedence.\n'
        '- `family_mapping.json`: conservative split groups, not claims of functional equivalence.\n'
        '- `reports/`: inventory, exclusions, generation reports and available scripts/environment evidence.\n\n'
        'Width is provisional literal-declaration metadata; no QASM parsing, gate lowering, semantic validation, '
        'Reuse Plan generation or routing was done. SHA-256 is for raw bytes only. Exact duplicates are reported, '
        'not physically deleted. No circuits are selected based on measured repair benefits. Scope labels are planning '
        'labels, not acceptance decisions: 2–5 small validation, 6–9 small benchmark, 10–40 primary candidates, '
        '41+ scalability. Header repair, include-resolution policy, normalized hashes and eligibility are T-03B work.\n\n'
        '## Summary\n\n```json\n' + json.dumps(summary, indent=2) + '\n```\n', encoding='utf-8')
    print('\n' + json.dumps(summary, indent=2))
    print(f'\nDataset: {out}')
    if summary['copy_status'].get('COPY_FAILED'):
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
