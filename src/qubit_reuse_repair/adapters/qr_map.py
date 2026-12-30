"""Use the pinned standalone QR-Map CLI across Qiskit environments."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..circuits.normalization import bit_indices, check_static_source
from ..compiler import StaticPlanMaterializer
from ..core import ReusePlan
from ..validity import ReuseValidityChecker
from .chains import ExplicitChainsAdapter

QR_MAP_URL = "https://github.com/atenaraeisi/QR-Map.git"
QR_MAP_COMMIT = "0f3df5be9b26e4704079538ffff089027fcc29f3"
QR_MAP_VERSION = "0.1.0"
QR_MAP_QISKIT = "2.6.3"


@dataclass(frozen=True)
class QRMapPlan:
    """Canonical ASTER plan with the original QR-Map envelope as provenance."""

    plan: ReusePlan
    full_width: int
    native_json: str
    native_routed_qasm3: str | None = None

    def native_record(self) -> dict:
        return json.loads(self.native_json)


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate JSON field {key!r}")
        fields[key] = value
    return fields


class QRMapAdapter:
    """Generate or import v1 plans without applying QR-Map's physical placement."""

    name = "QR-Map"
    _chains = ExplicitChainsAdapter(name)

    def __init__(self, checkout: Path, python: Path, *, timeout: float = 120):
        from jsonschema import Draft202012Validator, validators

        self.checkout = Path(checkout).resolve(strict=True)
        # A POSIX venv's bin/python may be a symlink to its base interpreter.
        self.python = Path(os.path.abspath(python))
        if not self.python.is_file():
            raise FileNotFoundError(f"QR-Map Python executable not found: {self.python}")
        self.timeout = timeout
        # Git status is read-only here, including when a stat refresh is possible.
        git = ["git", "--no-optional-locks", "-C", str(self.checkout)]
        head = self._run([*git, "rev-parse", "HEAD"]).strip()
        if head != QR_MAP_COMMIT:
            raise ValueError(f"QR-Map checkout must be at {QR_MAP_COMMIT}, found {head}")
        if self._run([*git, "status", "--porcelain", "--untracked-files=all", "--", "src", "schema"]):
            raise ValueError("QR-Map source and schema must match the pinned checkout")
        schema = self.checkout / "schema" / "reuse-plan-v1.schema.json"
        self.schema_sha256 = sha256(schema.read_bytes()).hexdigest()
        strict_integers = Draft202012Validator.TYPE_CHECKER.redefine(
            "integer", lambda _checker, value: type(value) is int)
        validator = validators.extend(Draft202012Validator, type_checker=strict_integers)
        self._schema_validator = validator(json.loads(schema.read_text(encoding="utf-8")))
        self._worker_env = {**os.environ, "PYTHONPATH": str(self.checkout / "src")}
        with TemporaryDirectory(prefix="aster-qr-map-") as work:
            worker = self._worker(
                ["-c", "import json, platform, qiskit, qr_map; "
                 "from importlib.metadata import version; "
                 "dependencies = ('numpy', 'scipy', 'dill', 'rustworkx', 'stevedore', 'typing-extensions'); "
                 "print(json.dumps([platform.python_version(), qiskit.__version__, qr_map.__version__, qr_map.__file__, "
                 "{name: version(name) for name in dependencies}]))"], Path(work))
        python_version, qiskit_version, qr_map_version, module_file, dependencies = json.loads(worker)
        if Path(module_file).resolve() != (self.checkout / "src" / "qr_map" / "__init__.py").resolve():
            raise ValueError(f"QR-Map worker imported {module_file} instead of the pinned checkout")
        if (qiskit_version, qr_map_version) != (QR_MAP_QISKIT, QR_MAP_VERSION):
            raise ValueError(f"QR-Map worker requires qr-map {QR_MAP_VERSION} and Qiskit {QR_MAP_QISKIT}, "
                             f"found qr-map {qr_map_version} and Qiskit {qiskit_version}")
        self.provenance = {
            "repository": QR_MAP_URL, "commit": head, "schema_sha256": self.schema_sha256,
            "version": qr_map_version, "qiskit": qiskit_version, "python": python_version,
            "dependencies": dependencies, "source_import_verified": True,
        }

    def _run(self, argv, **kwargs) -> str:
        try:
            result = subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace",
                                    timeout=self.timeout, check=True, **kwargs)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"QR-Map command exited {exc.returncode}: {exc.stderr.strip()}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"QR-Map command exceeded {self.timeout:g} seconds") from exc
        except OSError as exc:
            raise RuntimeError(f"Unable to run QR-Map command: {exc}") from exc
        return result.stdout

    def _worker(self, args, work: Path) -> str:
        return self._run([str(self.python), "-B", "-s", *args], cwd=work, env=self._worker_env)

    @staticmethod
    def _check_source(source):
        check_static_source(source)
        measured, written = set(), set()
        for item in source.data:
            if item.operation.name == "measure":
                (q,), (c,) = bit_indices(source, item.qubits), bit_indices(source, item.clbits)
                if q in measured or c in written:
                    raise ValueError("QR-Map requires distinct measured wires and classical destinations")
                measured.add(q)
                written.add(c)
            elif item.operation.name != "barrier" and len(item.qubits) not in (1, 2):
                raise ValueError("QR-Map requires one- or two-qubit gates. Normalize the ASTER source first.")

    def circuit_spec(self, source_circuit):
        return self._chains.circuit_spec(source_circuit)

    def generate(self, source_circuit, *, native_routing_seed: int | None = None) -> QRMapPlan:
        """Taper one logical circuit. Request native routing only for a native evaluation."""
        from qiskit import qpy

        self._check_source(source_circuit)
        self.circuit_spec(source_circuit)
        with TemporaryDirectory(prefix="aster-qr-map-") as directory:
            work = Path(directory)
            qpy_path = work / "source.qpy"
            with qpy_path.open("wb") as stream:
                qpy.dump(source_circuit, stream)
            digest = sha256(qpy_path.read_bytes()).hexdigest()
            routed = work / "native.qasm3"
            args = ["-m", "qr_map", qpy_path.name]
            if native_routing_seed is not None:
                args.extend(["--routed", routed.name, "--seed", str(native_routing_seed)])
            raw = self._worker(args, work)
            imported = self.import_plan(source_circuit, raw, source_sha256=digest)
            native_qasm = routed.read_text(encoding="utf-8") if native_routing_seed is not None else None
        return QRMapPlan(imported.plan, imported.full_width, raw, native_qasm)

    def to_common(self, source_circuit, native_plan: str, *, source_sha256: str | None = None) -> ReusePlan:
        return self.import_plan(source_circuit, native_plan, source_sha256=source_sha256).plan

    def import_plan(self, source_circuit, native_json: str, *, source_sha256: str | None = None) -> QRMapPlan:
        """Validate a QR-Map envelope and retain its original slot order and routing metadata."""
        from jsonschema import ValidationError

        if not isinstance(native_json, str):
            raise TypeError("expected QR-Map JSON text")
        record = json.loads(native_json, object_pairs_hook=_unique_fields)
        if (not isinstance(record, dict) or record.get("schema") != "qr-map/reuse-plan"
                or type(record.get("schema_version")) is not int or record["schema_version"] != 1):
            raise ValueError("unsupported QR-Map reuse-plan schema")
        try:
            self._schema_validator.validate(record)
        except ValidationError as exc:
            location = ".".join(map(str, exc.absolute_path)) or "<root>"
            raise ValueError(f"invalid QR-Map JSON at {location}: {exc.message}") from exc
        generator = record["generator"]
        if generator["version"] != QR_MAP_VERSION:
            raise ValueError(f"unsupported QR-Map generator version {generator['version']!r}")
        if generator["basis_gates"] is not None:
            raise ValueError("unsupported QR-Map basis translation. Normalize the source in ASTER first.")

        self._check_source(source_circuit)
        spec = self.circuit_spec(source_circuit)
        source = record["source"]
        if source["sha256"] != source_sha256:
            raise ValueError("QR-Map source SHA-256 differs from the expected input digest")
        if (source["declared_width"] != spec.n_declared_qubits
                or source["active_qubits"] != sorted(spec.active_qubits)):
            raise ValueError("QR-Map source width or active logical IDs differ from the ASTER circuit")

        slots = record["layout"]["slots"]
        logical_to_slot = {str(q): i for i, chain in enumerate(slots) for q in chain}
        if (len(logical_to_slot) != sum(map(len, slots))
                or set(logical_to_slot) != {str(q) for q in range(spec.n_declared_qubits)}):
            raise ValueError("QR-Map slots must cover each declared logical qubit exactly once")
        if logical_to_slot != record["layout"]["logical_to_slot"]:
            raise ValueError("QR-Map logical-to-slot lookup disagrees with slot order")
        if any(len(chain) > 1 and not spec.active_qubits.issuperset(chain) for chain in slots):
            raise ValueError("QR-Map inactive wires must occupy singleton slots")
        cap = generator["max_consecutive_reuses"]
        if cap is not None and any(len(chain) - 1 > cap for chain in slots):
            raise ValueError("QR-Map slot exceeds the generator reuse cap")
        chains = [chain for chain in slots if chain[0] in spec.active_qubits]
        if record["chains"] != chains:
            raise ValueError("QR-Map chains disagree with the active slots")
        edges = [[a, b] for chain in chains for a, b in zip(chain, chain[1:])]
        if record["reuse_edges"] != edges:
            raise ValueError("QR-Map directed reuse edges disagree with the ordered chains")
        plan = self._chains.to_common(source_circuit, chains)
        verdict = ReuseValidityChecker(source_circuit).validate(plan, target_width=record["active_width"])
        if not verdict.is_valid:
            raise ValueError(f"QR-Map plan fails ASTER validity: {verdict.reason}")
        if verdict.full_width != record["full_width"] or len(slots) != record["full_width"]:
            raise ValueError("QR-Map full width disagrees with ASTER width or slot count")

        if "routing" in record:
            routing = record["routing"]
            placements = [routing["initial_slot_to_site"], routing["final_slot_to_site"]]
            if (any(len(placement) != len(slots) for placement in placements)
                    or any(site >= routing["site_count"]
                           for row in [*placements, *routing["coupling_edges"]] for site in row)):
                raise ValueError("QR-Map routing placement or coupling site is out of range")
        return QRMapPlan(plan, record["full_width"], native_json)

    def materialize(self, source_circuit, plan: ReusePlan):
        return StaticPlanMaterializer(source_circuit).materialize(plan).circuit
