"""Adapter regression with a stand-in for the optional external checkout."""
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

pytest.importorskip("qiskit")
import numpy as np


@pytest.mark.parametrize("candidate", [False, True])
def test_gidnet_missing_sequence(monkeypatch, candidate):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from export_reference_plan import generate

    upstream = ModuleType("gidnet.qubitreuse")
    matrix = np.zeros((2, 2))
    matrix[0, 1] = int(candidate)
    upstream.GidNET = lambda qc: SimpleNamespace(
        candidate_matrix_copy=matrix, compute_optimized_reuse_sequences=lambda n: None)
    monkeypatch.setitem(sys.modules, "gidnet", ModuleType("gidnet"))
    monkeypatch.setitem(sys.modules, "gidnet.qubitreuse", upstream)
    qc = SimpleNamespace(num_qubits=2)
    if candidate:
        with pytest.raises(ValueError, match="unexpected missing"):
            generate("GidNET", qc)
    else:
        plan = generate("GidNET", qc)
        assert plan.chains == ((0,), (1,))
        assert not plan.reuse_edges
