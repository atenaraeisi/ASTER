"""Process boundary for the external CaQR checkout. Run with the ASTER interpreter."""
from hashlib import sha256
import importlib.metadata
import importlib.util
import io
import json
from pathlib import Path
import platform
import sys


DEPENDENCIES = (
    "qiskit", "qiskit-qasm3-import", "openqasm3", "antlr4-python3-runtime",
    "networkx", "numpy", "scipy", "rustworkx", "dill", "stevedore", "typing-extensions",
)


def run(checkout, operation, options):
    import qiskit
    from qiskit import qpy

    sys.path.insert(0, str(checkout))
    import circuit_analysis
    import quantum_utils
    from caqr.device import DeviceInfo
    from caqr.modes import qs
    from caqr.sr import compiler

    for module, path in ((qs, "caqr/modes/qs.py"), (compiler, "caqr/sr/compiler.py"),
                         (circuit_analysis, "circuit_analysis.py"), (quantum_utils, "quantum_utils.py")):
        if Path(module.__file__).resolve() != (checkout / path).resolve():
            raise ValueError(f"{module.__name__} did not load from the pinned CaQR checkout")
    if qiskit.__version__ != "2.6.3":
        raise ValueError(f"Expected Qiskit 2.6.3, found {qiskit.__version__}")
    if operation == "probe":
        return {"python": platform.python_version(), "qiskit": qiskit.__version__,
                "source_import_verified": True, "shared_interpreter": True,
                "qiskit_file": qiskit.__file__,
                "gidnet_available": importlib.util.find_spec("gidnet") is not None,
                "dependencies": {name: importlib.metadata.version(name) for name in DEPENDENCIES}}

    raw = Path("source.qpy").read_bytes()
    source, = qpy.load(io.BytesIO(raw))
    envelope = {"source_qpy_sha256": sha256(raw).hexdigest()}
    if operation == "qs":
        result = qs.compile_qs(source, **options)
        return {**envelope, "plan": result.plan}
    if operation == "sr":
        seed = options.pop("baseline_seed")
        device = DeviceInfo(**options)
        result = compiler.compile_regular_circuit(source, device, baseline_seed=seed)
        routed = Path("routed.qpy")
        with routed.open("wb") as stream:
            qpy.dump(result.circuit, stream)
        return {**envelope, "report": result.report,
                "routed_qpy_sha256": sha256(routed.read_bytes()).hexdigest()}
    raise ValueError(f"Unknown CaQR operation {operation!r}")


def main():
    checkout, operation = sys.argv[1:]
    try:
        result = run(Path(checkout), operation, json.load(sys.stdin))
        print(json.dumps(result, allow_nan=False))
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
