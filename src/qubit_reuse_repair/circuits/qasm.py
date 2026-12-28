"""Direct OpenQASM ingestion with explicit include provenance."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath
import re
from typing import Any, Mapping, Sequence

from .normalization import CircuitError

# Only directives are interpreted here. Qiskit parses the circuit language.
_TRIVIA = r'(?:\s|//[^\n]*|/\*[\s\S]*?\*/)*'
_HEADER = re.compile(rf'\A{_TRIVIA}OPENQASM\b{_TRIVIA}([0-9]+(?:\.[0-9]+)?){_TRIVIA};')
_DIRECTIVES = re.compile(
    rf'//[^\n]*|/\*[\s\S]*?\*/|\binclude{_TRIVIA}"(?P<include>[^"\r\n]+)"{_TRIVIA};'
    r'|"(?:[^"\\]|\\.)*"'
)
_SAT_N11_SHA256 = "a876bce6261e0c6b2eff07cca8606a6937fe37ba46d8b1c28cc735d9c8fa325e"


@dataclass(frozen=True)
class IncludeFile:
    path: Path
    expected_sha256: str | None = None


@dataclass(frozen=True)
class IncludeRecord:
    name: str
    provider: str
    sha256: str | None = None


@dataclass(frozen=True)
class LoadedQasm:
    circuit: Any
    raw_bytes: bytes
    raw_sha256: str
    qasm_version: str
    parser: str
    parser_version: str
    qiskit_version: str
    includes: tuple[IncludeRecord, ...]
    header_recovered: bool


def _include_name(name: str) -> Path:
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or ":" in name or "\\" in name:
        raise CircuitError("unsupported_include", f"Include must use a relative POSIX path: {name}")
    return Path(*relative.parts)


def load_qasm(
    path: str | Path, *, include_files: Mapping[str, IncludeFile] | None = None,
    include_dirs: Sequence[Path] = (), recover_t03_sat_header: bool = False,
) -> LoadedQasm:
    """Load UTF-8 QASM with no implicit current-directory search."""
    return parse_qasm(Path(path).read_bytes(), include_files=include_files,
                      include_dirs=include_dirs, recover_t03_sat_header=recover_t03_sat_header)


def parse_qasm(
    raw: bytes, *, include_files: Mapping[str, IncludeFile] | None = None,
    include_dirs: Sequence[Path] = (), recover_t03_sat_header: bool = False,
) -> LoadedQasm:
    """Parse captured source bytes. Include overrides are exact and take priority."""
    try:
        source = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CircuitError("invalid_encoding", str(exc)) from exc

    raw_hash = sha256(raw).hexdigest()
    header = _HEADER.match(source)
    recovered = False
    if header is None and recover_t03_sat_header and raw_hash == _SAT_N11_SHA256:
        source = "OPENQASM 2.0;\n" + source
        header = _HEADER.match(source)
        recovered = True
    if header is None:
        raise CircuitError("missing_or_invalid_header", "Expected an explicit OPENQASM version header")
    qasm_version = header[1]
    if qasm_version not in {"2.0", "3", "3.0", "3.1"}:
        raise CircuitError("unsupported_qasm_version", qasm_version)

    overrides = include_files or {}
    records: list[IncludeRecord] = []
    remaining_include_bytes = 4 * 1024 * 1024
    qasm3_input = qasm_version.startswith("3")

    def resolve_directives(text: str, parents: tuple[Path, ...] = ()) -> str:
        def replace(match: re.Match[str]) -> str:
            nonlocal remaining_include_bytes
            name = match["include"]
            if name is None:
                return match[0]
            relative = _include_name(name)
            if qasm3_input:
                if name != "stdgates.inc" or name in overrides or any(
                    (Path(directory) / relative).is_file() for directory in include_dirs
                ):
                    raise CircuitError("unsupported_include", f"QASM3 supports only importer stdgates.inc: {name}")
                records.append(IncludeRecord(name, "qiskit_qasm3_import"))
                return match[0]

            choice = overrides.get(name)
            if choice is not None:
                chosen = choice.path.resolve()
            else:
                candidates = sorted({
                    (Path(directory) / relative).resolve() for directory in include_dirs
                    if (Path(directory) / relative).is_file()
                })
                if not candidates and name == "qelib1.inc":
                    records.append(IncludeRecord(name, "qiskit_builtin"))
                    return match[0]
                if not candidates:
                    raise CircuitError("missing_include", name)
                if len(candidates) != 1:
                    raise CircuitError("ambiguous_include", f"{name}: {', '.join(map(str, candidates))}")
                chosen = candidates[0]
            if chosen in parents:
                raise CircuitError("recursive_include", str(chosen))
            if len(parents) >= 16:
                raise CircuitError("include_limit", "Exceeded 16 levels of QASM2 includes")
            with chosen.open("rb") as stream:
                contents = stream.read(remaining_include_bytes + 1)
            remaining_include_bytes -= len(contents)
            if remaining_include_bytes < 0:
                raise CircuitError("include_limit", "Exceeded 4 MiB of expanded include content")
            digest = sha256(contents).hexdigest()
            if choice is not None and choice.expected_sha256 and digest != choice.expected_sha256:
                raise CircuitError("include_hash_mismatch", str(chosen))
            records.append(IncludeRecord(name, str(chosen), digest))
            # Qiskit treats qelib1.inc specially even with include_path supplied.
            # Inline the exact selected definitions so external qelib files win.
            included = resolve_directives(contents.decode("utf-8-sig"), (*parents, chosen))
            return "\n" + included + "\n"

        return _DIRECTIVES.sub(replace, text)

    try:
        source = resolve_directives(source)
    except (OSError, UnicodeDecodeError) as exc:
        raise CircuitError("include_read_error", str(exc)) from exc

    try:
        import qiskit
        if qasm3_input:
            from qiskit import qasm3
            parser_version = version("qiskit-qasm3-import")
            parser_name = "qiskit.qasm3.loads"
            circuit = qasm3.loads(source)
        else:
            from qiskit import qasm2
            parser_version = qiskit.__version__
            parser_name = "qiskit.qasm2.loads"
            circuit = qasm2.loads(source, include_path=(), strict=True)
    except (PackageNotFoundError, ImportError) as exc:
        raise CircuitError("parser_unavailable", str(exc)) from exc
    except Exception as exc:
        raise CircuitError("parser_error", f"{type(exc).__name__}: {exc}") from exc
    return LoadedQasm(circuit, raw, raw_hash, qasm_version, parser_name, parser_version,
                      qiskit.__version__, tuple(records), recovered)
