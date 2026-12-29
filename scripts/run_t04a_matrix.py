"""Run from the ASTER root with two Python interpreters and five trusted checkouts."""
import argparse
import csv
from pathlib import Path
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JOBS = {"CaQR": "caqr", "QS-CaQR": "project", "SR-CaQR": "project",
        "DQCC": "dqcc", "GidNET": "gidnet", "community": "community", "adapted": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["legacy", "modern", "caqr", "project", "dqcc", "gidnet", "community", "out"]:
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for env in ["legacy", "modern"]:
        for name, key in JOBS.items():
            if env == "legacy" and name == "adapted":
                continue
            root = getattr(args, key).resolve() if key else ROOT / "vendor/qiskit-qubit-reuse"
            path = args.out / f"{env}-{name}.csv"
            with path.open("x", encoding="utf-8", newline="") as stream:
                subprocess.run([str(getattr(args, env).absolute()), "scripts/audit_t04a_compatibility.py",
                                name, str(root)], cwd=ROOT, check=True, stdout=stream, timeout=180,
                               env=dict(os.environ, PYTHONPATH=str(ROOT/"src"), PYTHONUTF8="1"))
            with path.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            expected = {"community": 9, "adapted": 9, "SR-CaQR": 6}.get(name, 3)
            version = "0.45.3" if env == "legacy" else "2.6.3"
            if len(rows) != expected or any(row["qiskit"] != version for row in rows):
                raise ValueError(f"Unexpected result count or environment in {path}")
            print(env, name, sum(row["status"] == "PASS" for row in rows), "/", len(rows))


if __name__ == "__main__":
    main()
