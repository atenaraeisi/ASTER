"""Pinned, standalone modern CaQR using ASTER's Python environment."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..circuits.normalization import check_static_source
from ..compiler import StaticPlanMaterializer
from ..core import ReusePlan
from ..validity import ReuseValidityChecker
from ..validity.checker import active_qubits_from_circuit
from .chains import ExplicitChainsAdapter


CAQR_COMMIT = "3f9c19db1995ea139627ffc8328a5e1168b15c62"
CAQR_QISKIT = "2.6.3"
CAQR_PYTHON = "3.12"
_WORKER = Path(__file__).with_name("_caqr_worker.py")


class CaQRActivityMismatch(ValueError):
    """CaQR references logical wires outside ASTER's gate-active set."""

    def __init__(self, extra_ids):
        self.extra_ids = tuple(sorted(extra_ids))
        super().__init__(
            f"CaQR counts measurement-only or barrier-only logical IDs {list(self.extra_ids)} "
            "as active; ASTER counts gate-active IDs"
        )


@dataclass(frozen=True)
class CaQRPlan:
    plan: ReusePlan
    full_width: int
    source_qpy_sha256: str
    native_json: str

    def native_record(self) -> dict:
        return json.loads(self.native_json)


@dataclass
class CaQRNativeSR:
    circuit: object
    report: dict
    source_qpy_sha256: str
    routed_qpy_sha256: str
    routed_qpy: bytes


def _int_list(values):
    return isinstance(values, list) and all(type(x) is int for x in values)


def _ids_only(circuit):
    check_static_source(circuit)
    active = active_qubits_from_circuit(circuit)
    referenced = {circuit.find_bit(bit).index for item in circuit.data for bit in item.qubits}
    extra = referenced - active
    if extra:
        raise CaQRActivityMismatch(extra)
    if not active:
        raise ValueError("CaQR integration requires gate-active logical qubits")
    return active


def _source_qpy(source):
    from qiskit import qpy

    with BytesIO() as stream:
        qpy.dump(source, stream)
        return stream.getvalue()


def import_caqr_plan(source, native_record: dict, *, source_qpy_sha256: str) -> CaQRPlan:
    """Validate v1 metadata and dependencies of a source-bound native plan."""
    active = sorted(_ids_only(source))
    if not isinstance(source_qpy_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", source_qpy_sha256):
        raise ValueError("CaQR source QPY digest must be a SHA-256 hex string")
    if sha256(_source_qpy(source)).hexdigest() != source_qpy_sha256:
        raise ValueError("CaQR plan QPY digest differs from the ASTER source")
    record = native_record
    if (not isinstance(record, dict) or record.get("schema") != "caqr/qs-reuse-plan"
            or type(record.get("schema_version")) is not int or record["schema_version"] != 1
            or record.get("algorithm") != "caqr_qs"):
        raise ValueError("Unsupported CaQR reuse-plan schema or algorithm")
    circuit_info = record.get("circuit")
    if not isinstance(circuit_info, dict) or any(
        type(circuit_info.get(field)) is not int or circuit_info[field] != expected
        for field, expected in (("declared_qubits", source.num_qubits),
                                ("classical_bits", source.num_clbits),
                                ("instruction_count", len(source.data)))
    ):
        raise ValueError("CaQR circuit metadata disagrees with the ASTER source")
    inactive = sorted(set(range(source.num_qubits)) - set(active))
    for key, ids in (("logical_qubit_ids", active), ("inactive_logical_qubit_ids", inactive)):
        if not _int_list(record.get(key)) or record[key] != ids:
            raise ValueError(f"CaQR {key} disagrees with the ASTER source")
    mapping = record.get("original_to_compact")
    if (not isinstance(mapping, dict) or any(type(x) is not int for x in mapping.values())
            or mapping != {str(q): slot for slot, q in enumerate(active)}):
        raise ValueError("CaQR original-to-compact mapping disagrees with the logical IDs")
    chains = record.get("chains")
    if not isinstance(chains, list) or not chains or any(not _int_list(c) or not c for c in chains):
        raise ValueError("CaQR chains must be nonempty lists of integer IDs")
    expected_edges = [[a, b] for chain in chains for a, b in zip(chain, chain[1:])]
    edges = record.get("reuse_edges")
    if not isinstance(edges, list) or any(not _int_list(edge) for edge in edges) or edges != expected_edges:
        raise ValueError("CaQR directed reuse edges disagree with the chain order")
    width = record.get("active_width")
    if type(width) is not int or width != len(chains):
        raise ValueError("CaQR active width disagrees with the chain count")
    execution = record.get("execution")
    heads = [c[0] for c in chains]
    if (not isinstance(execution, dict) or execution.get("qiskit_version") != CAQR_QISKIT
            or not _int_list(execution.get("output_wire_ids")) or execution["output_wire_ids"] != heads):
        raise ValueError("CaQR execution metadata disagrees with the SDK or chain heads")
    checker = ReuseValidityChecker(source)
    plan = ReusePlan.from_chains(chains)
    verdict = checker.validate(plan, target_width=width)
    if not verdict.is_valid:
        raise ValueError(f"CaQR plan fails ASTER validity: {verdict.reason}")
    full_width = width + len(inactive)
    if verdict.full_width != full_width:
        raise ValueError("CaQR and ASTER full-width accounting disagree")
    return CaQRPlan(plan, full_width, source_qpy_sha256, json.dumps(record, allow_nan=False))


class CaQRAdapter:
    """Generate QS plans or run native SR without importing CaQR into ASTER."""

    name = "QS-CaQR"
    _chains = ExplicitChainsAdapter(name)

    def __init__(self, checkout: Path, *, timeout: float = 120):
        import qiskit

        if qiskit.__version__ != CAQR_QISKIT or sys.version_info[:2] != (3, 12):
            raise ValueError(f"Modern CaQR requires Python {CAQR_PYTHON} and Qiskit {CAQR_QISKIT}")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("CaQR timeout must be positive and finite")
        self.checkout = Path(checkout).resolve(strict=True)
        self.timeout = timeout
        self._verify_checkout()
        with TemporaryDirectory(prefix="aster-caqr-") as directory:
            receipt = self._worker(Path(directory), "probe")
        if Path(receipt.pop("qiskit_file")).resolve() != Path(qiskit.__file__).resolve():
            raise ValueError("ASTER and the CaQR worker must import the same Qiskit installation")
        self.provenance = {"commit": CAQR_COMMIT, **receipt}

    def circuit_spec(self, source_circuit):
        _ids_only(source_circuit)
        return self._chains.circuit_spec(source_circuit)

    def _run(self, argv, **kwargs):
        try:
            return subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace",
                                  check=True, timeout=self.timeout, **kwargs).stdout
        except subprocess.CalledProcessError as exc:
            # The worker prints the native exception type and message, without local paths in a traceback.
            raise RuntimeError(f"CaQR command exited {exc.returncode}: {exc.stderr.strip()}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"CaQR command exceeded {self.timeout:g} seconds") from exc

    def _verify_checkout(self):
        git = ["git", "--no-optional-locks", "-C", str(self.checkout)]
        head = self._run([*git, "rev-parse", "HEAD"]).strip()
        if head != CAQR_COMMIT:
            raise ValueError(f"CaQR checkout must be at {CAQR_COMMIT}, found {head}")
        if self._run([*git, "status", "--porcelain", "--untracked-files=all", "--",
                      "caqr", "circuit_analysis.py", "quantum_utils.py"]):
            raise ValueError("CaQR compiler source must match the pinned checkout")

    def _worker(self, work, operation, **options):
        # ASTER and the isolated worker use the same interpreter. The worker gets only
        # the explicitly supplied checkout as an external source root.
        return json.loads(self._run(
            [sys.executable, "-I", "-B", str(_WORKER), str(self.checkout), operation],
            cwd=work, input=json.dumps(options, allow_nan=False),
        ))

    def _invoke(self, source, operation, **options):
        from qiskit import qpy

        self._verify_checkout()
        with TemporaryDirectory(prefix="aster-caqr-") as directory:
            work = Path(directory)
            path = work / "source.qpy"
            raw = _source_qpy(source)
            path.write_bytes(raw)
            digest = sha256(raw).hexdigest()
            result = self._worker(work, operation, **options)
            if result.get("source_qpy_sha256") != digest:
                raise ValueError("CaQR worker processed a different QPY source")
            if operation == "qs":
                return result["plan"], digest
            routed = work / "routed.qpy"
            raw = routed.read_bytes()
            routed_digest = sha256(raw).hexdigest()
            if result.get("routed_qpy_sha256") != routed_digest:
                raise ValueError("CaQR native routed QPY digest mismatch")
            with routed.open("rb") as stream:
                circuit, = qpy.load(stream)
            return CaQRNativeSR(circuit, result["report"], digest, routed_digest, raw)

    def generate(self, source_circuit, *, target_qubits: int | None = None,
                 weight1: float = 1, weight2: float = 1, width_basis: str = "declared") -> CaQRPlan:
        self.circuit_spec(source_circuit)
        record, digest = self._invoke(source_circuit, "qs", target_qubits=target_qubits,
                                      weight1=weight1, weight2=weight2, width_basis=width_basis)
        if (record.get("requested_target_width") != target_qubits
                or record.get("parameters") != {"depth_weight": 1, "weight1": weight1,
                                                 "weight2": weight2, "width_basis": width_basis}):
            raise ValueError("CaQR plan parameters differ from the generation request")
        return import_caqr_plan(source_circuit, record, source_qpy_sha256=digest)

    def materialize(self, source_circuit, plan: ReusePlan):
        self.circuit_spec(source_circuit)
        return StaticPlanMaterializer(source_circuit).materialize(plan).circuit

    def run_native_sr(self, source_circuit, *, name: str, physical_qubits: int,
                      coupling_edges, baseline_seed: int = 0) -> CaQRNativeSR:
        """Return the upstream native circuit and metadata for separate evaluation."""
        check_static_source(source_circuit)
        if type(physical_qubits) is not int or physical_qubits < 1:
            raise ValueError("Physical device width must be a positive integer")
        edges = [list(edge) for edge in coupling_edges]
        if any(len(edge) != 2 or not _int_list(edge) or edge[0] == edge[1]
               or any(site not in range(physical_qubits) for site in edge) for edge in edges):
            raise ValueError("Invalid CaQR device coupling edges")
        return self._invoke(source_circuit, "sr", name=name, num_qubits=physical_qubits,
                            coupling_edges=edges, baseline_seed=baseline_seed)
