#!/usr/bin/env python3
"""Run/resume the frozen T-03B audit and export a lightweight outcome for every ID."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import shutil
from time import monotonic

from audit_t03b_qasm import (
    POLICY_VERSION, NormalizationLimits, SemanticLimits, contained_path, hashes_by_benchmark,
    include_policy, initial_record, is_semantically_eligible, load_completed_report, read_manifest,
    run_case, write_json,
)

MANIFEST = Path("docs/t03/v2/benchmark_manifest.csv")
DATASET = Path("results/t03_dataset_v2")
AMBIGUOUS = {
    "qasmbench__basis_test_n4__ef9acda3b336",
    "qasmbench__basis_trotter_n4__7cba79cc659a",
    "qasmbench__shor_n5__658d276df0e2",
}
NORMALIZATION = asdict(NormalizationLimits())
SEMANTIC = asdict(SemanticLimits(max_work=50000, local_checks=512, local_qubits=4))
TIMEOUT = 120
BATCH_SIZE = 24


def digest(path):
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def historical_manifest(campaign, root):
    roster = json.loads((campaign / "frozen_roster.json").read_text(encoding="utf-8"))["selected"]
    with (campaign / "screening_162.csv").open(newline="", encoding="utf-8-sig") as stream:
        screen = {row["circuit"]: row for row in csv.DictReader(stream)}
    if len(roster) != 162 or {row["circuit"] for row in roster} != screen.keys():
        raise ValueError("CaQR_162 roster and screening records disagree")
    rows = []
    for row in roster:
        name = row["circuit"]
        record = screen[name]
        expected = record["qasm_sha256"]
        source = contained_path(root, name)
        reason = None
        if not expected:
            reason = "Campaign did not record a source SHA-256"
        elif not source.is_file():
            reason = "Roster source file is missing"
        rows.append(dict(benchmark_id=name, dataset_relative_path=name, sha256=expected,
                         source="CaQR_162", num_qubits=record["declared_qubits"], previous_failure=reason))
    return rows, {
        "roster_sha256": digest(campaign / "frozen_roster.json"),
        "screen_sha256": digest(campaign / "screening_162.csv"),
    }


def reusable(path, protocol, indexed, root, output):
    report = load_completed_report(path)
    if any(report.get(key) != value for key, value in protocol.items()
           if key in {"manifest_sha256", "policy", "normalization_limits", "semantic_limits",
                      "wall_timeout_seconds"}):
        raise ValueError(f"Incompatible prior audit configuration: {path}")
    for record in report["rows"]:
        name = record["benchmark_id"]
        row = indexed[name]
        if (name in AMBIGUOUS or not record.get("normalized_sha256")
                or record.get("qiskit_version") != protocol["qiskit"]):
            continue
        parser_version = protocol["importer"] if record["qasm_version"].startswith("3") else protocol["qiskit"]
        if record["parser_version"] != parser_version or record["raw_sha256"] != row["sha256"]:
            continue
        if digest(contained_path(root, row["dataset_relative_path"])) != row["sha256"]:
            continue
        selected = include_policy(root, row, "small")
        observed = {item["name"]: item["sha256"] for item in record["includes"] if item["sha256"]}
        if observed != {name: item.expected_sha256 for name, item in selected.items()}:
            continue
        if any(digest(item.path) != item.expected_sha256 for item in selected.values()):
            continue
        artifact = output / record["artifact"]
        artifact.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path.parent / record["artifact"], artifact)
        if digest(artifact) != record["normalized_sha256"]:
            raise ValueError(f"Copied prior artifact hash mismatch: {artifact}")
        yield dict(record, reused_from=path.as_posix())


def case_path(output, name):
    return output / "cases" / f"{sha256(name.encode()).hexdigest()}.json"


def run_batches(rows, protocol, root, output, budget, workers, prior):
    deadline = monotonic() + budget
    metadata = output / "protocol.json"
    if metadata.exists():
        if json.loads(metadata.read_text(encoding="utf-8")) != protocol:
            raise ValueError(f"Protocol changed. Use a new output directory: {output}")
    else:
        write_json(metadata, protocol)
    indexed = {row["benchmark_id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("Repeated benchmark ID")
    if prior and not (output / "reuse_checked.json").exists() and budget > 0:
        for result in reusable(prior, protocol, indexed, root, output):
            receipt = case_path(output, result["benchmark_id"])
            if not receipt.exists():
                write_json(receipt, result)
        write_json(output / "reuse_checked.json", {"prior": prior.as_posix()})

    def execute(row):
        # Reserve a complete worker timeout before dispatching any case.
        if monotonic() + TIMEOUT <= deadline:
            return run_case(dict(
                row=row, root=str(root), output=str(output),
                small_qelib=None if row["benchmark_id"] in AMBIGUOUS else "small",
                historical_legacy=protocol["historical_legacy"],
                normalization_limits=NORMALIZATION, semantic_limits=SEMANTIC,
            ), TIMEOUT)
        return None

    pending = [row for row in rows if not case_path(output, row["benchmark_id"]).exists()]
    pending.sort(key=lambda row: row.get("analysis_scope") != "PRIMARY_CANDIDATE")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(pending), BATCH_SIZE):
            batch = pending[start:start + BATCH_SIZE]

            finished = 0
            for future in as_completed([pool.submit(execute, row) for row in batch]):
                result = future.result()
                if result is not None:
                    write_json(case_path(output, result["benchmark_id"]), result)
                    finished += 1
            print(f"Recorded {finished}/{len(batch)} cases in batch {start // BATCH_SIZE + 1}", flush=True)
            if finished < len(batch):
                break

    results = []
    for name, row in indexed.items():
        receipt = case_path(output, name)
        result = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else initial_record(row)
        if result.get("raw_sha256") == row["sha256"] and digest(contained_path(root, row["dataset_relative_path"])) != row["sha256"]:
            raise ValueError(f"Recorded raw input changed: {name}")
        if result.get("normalized_sha256") and digest(output / result["artifact"]) != result["normalized_sha256"]:
            raise ValueError(f"Recorded artifact changed: {name}")
        results.append(result)
    return results


def stage_status(result, stage):
    status = result["stages"].get(stage, "not_run")
    if stage == "artifact_roundtrip" and result.get(stage) == "passed":
        return "passed"
    error = result.get("error")
    if status != "failed" or not error or error["stage"] != stage:
        return status
    code = error["code"]
    if code == "ambiguous_include":
        return "ambiguous_provenance"
    if code == "normalization_timeout":
        return "timeout"
    if code.startswith("unsupported_") or code in {"mid_circuit_measurement", "opaque_gate"}:
        return "unsupported"
    return status


def summarize(rows, results, protocol, output, provenance, reviewed_includes, report_dir, history):
    groups = hashes_by_benchmark(results)
    duplicates = {key: ids for key, ids in groups.items() if len(ids) > 1}
    details = []
    for record, raw in zip(results, rows, strict=True):
        name = raw["benchmark_id"]
        audit = {stage: stage_status(record, stage) for stage in (
            "identity", "parse", "normalization", "artifact_roundtrip", "semantic_validation")}
        normalized = record.get("normalized_sha256", "")
        evidence = provenance.get(name, {})
        provenance_status = evidence.get("status", "collection_recorded")
        if name in AMBIGUOUS:
            provenance_status = "ambiguous_provenance"
        elif stage_status(record, "parse") == "ambiguous_provenance":
            provenance_status = "ambiguous_provenance"
        elif name in reviewed_includes:
            provenance_status = "archive_include_reviewed"
        elif raw.get("collection_batch") in {"t03_mqt_ae_retry_v1", "t03_reference_grcs_v1"} and not evidence:
            provenance_status = "unverified"
        elif protocol["historical_legacy"]:
            provenance_status = "campaign_hash_verified" if audit["identity"] == "passed" else "unverified"
        eligibility = "eligible_for_downstream_screening"
        if not is_semantically_eligible(record) or record.get("manifest_width_mismatches") or provenance_status in {
            "ambiguous_provenance", "partial", "failed", "unverified",
        }:
            eligibility = "held"
        error = record.get("error") or {}
        details.append(dict(
            benchmark_id=name, source=raw["source"], family=raw.get("family_id", ""),
            width=raw.get("num_qubits", ""), parsed_width=record.get("parsed_num_qubits", ""),
            width_group=raw.get("size_group", ""), scope=raw.get("analysis_scope", ""),
            outcome="recorded" if case_path(output, name).exists() else "not_run", **audit,
            provenance=provenance_status, expected_raw_sha256=raw["sha256"],
            normalized_sha256=normalized,
            include_sha256="|".join(item["sha256"] for item in record.get("includes", []) if item["sha256"]),
            duplicate_members=len(duplicates.get(normalized, [])) if normalized else "",
            eligibility=eligibility, error_stage=error.get("stage", ""), error_code=error.get("code", ""),
            worker_status=record["stages"].get("worker", ""), reused_from=record.get("reused_from", ""),
        ))
    write_json(output / "audit.json", dict(protocol=protocol, rows=results, duplicate_groups=duplicates))
    summary = {"protocol": protocol, "duplicate_groups": duplicates, "counts": {}}
    fields = ("outcome", "identity", "parse", "normalization", "artifact_roundtrip",
              "semantic_validation", "provenance", "eligibility", "worker_status")
    for dimension in ("all", "source", "family", "width", "width_group", "scope"):
        counts = {}
        for row in details:
            group = counts.setdefault(row.get(dimension) or "all", Counter())
            group["total"] += 1
            group.update(f"{field}.{row[field]}" for field in fields)
        summary["counts"][dimension] = counts
    if history:
        earlier = json.loads(history.read_text(encoding="utf-8"))
        history_protocol = earlier["protocol"]
        if (history_protocol["policy"] != POLICY_VERSION or history_protocol["normalization_limits"] != NORMALIZATION
                or not history_protocol["historical_legacy"] or history_protocol["qiskit"] != "0.45.3"):
            raise ValueError("CaQR_162 normalization protocol differs")
        for row in earlier["rows"]:
            normalized = row.get("normalized_sha256")
            if normalized and digest(contained_path(history.parent.resolve(), row["artifact"])) != normalized:
                raise ValueError(f"CaQR_162 artifact changed: {row['benchmark_id']}")
        previous = hashes_by_benchmark(earlier["rows"])
        historical_raw = {row["raw_sha256"]: row["benchmark_id"] for row in earlier["rows"]
                          if row["stages"]["identity"] == "passed"}
        summary["historical_overlap"] = {
            "campaign_rows": len(earlier["rows"]), "published_hashes": sum(map(len, previous.values())),
            "matches": {key: {"t03": groups[key], "caqr_162": previous[key]}
                        for key in sorted(groups.keys() & previous.keys())},
            "raw_identity_matches": {
                row["benchmark_id"]: historical_raw[row["raw_sha256"]] for row in results
                if row["stages"]["identity"] == "passed" and row["raw_sha256"] in historical_raw
            },
        }
    if report_dir:
        report_dir.mkdir(parents=True, exist_ok=True)
        with (report_dir / ("caqr162_audit.csv" if protocol["historical_legacy"] else "audit_manifest.csv")).open(
            "w", newline="", encoding="utf-8",
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=details[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(details)
        write_json(report_dir / ("caqr162_summary.json" if protocol["historical_legacy"] else "audit_summary.json"),
                   summary)
    print(summary["counts"]["all"]["all"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=DATASET)
    parser.add_argument("--campaign", type=Path, help="Audit CaQR_162 using its legacy parser and screening hashes")
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--provenance", type=Path)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--budget-seconds", type=int, default=1200)
    parser.add_argument("--workers", type=int, default=3, choices=(1, 2, 3, 4))
    args = parser.parse_args()
    root, output = args.root.resolve(), args.out.resolve()
    if output.is_relative_to(root) or not root.is_dir():
        parser.error("Use an existing input root and a separate output directory")
    qiskit = version("qiskit")
    if args.campaign:
        if qiskit != "0.45.3" or args.prior:
            parser.error("Use legacy Qiskit 0.45.3 and no prior audit for CaQR_162")
        rows, inputs = historical_manifest(args.campaign, root)
    else:
        inputs = {"manifest_sha256": digest(MANIFEST)}
        rows = read_manifest(MANIFEST, MANIFEST.read_bytes())
    protocol = dict(
        **inputs, policy=POLICY_VERSION, python=platform.python_version(), qiskit=qiskit,
        importer=None if args.campaign else version("qiskit-qasm3-import"), historical_legacy=bool(args.campaign),
        normalization_limits=NORMALIZATION, semantic_limits=SEMANTIC, wall_timeout_seconds=TIMEOUT,
        small_qelib="legacy_builtin" if args.campaign else "small_with_explicit_ambiguities",
        ambiguous_ids=[] if args.campaign else sorted(AMBIGUOUS),
    )
    results = run_batches(rows, protocol, root, output, args.budget_seconds, args.workers, args.prior)
    evidence = json.loads(args.provenance.read_text(encoding="utf-8")) if args.provenance else {}
    summarize(rows, results, protocol, output, evidence.get("rows", {}),
              evidence.get("qasmbench", {}).get("rows", {}), args.reports, args.history)


if __name__ == "__main__":
    main()
