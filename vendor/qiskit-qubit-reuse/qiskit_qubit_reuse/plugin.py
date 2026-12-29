# Modified for ASTER, 2026-12-29. See ASTER.md for changes.
# This code is part of Qiskit.
#
# (C) Copyright IBM 2022.
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at http://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Qubit Reuse Init plugin."""

from qiskit.transpiler import PassManager
from qiskit.transpiler.preset_passmanagers.plugin import PassManagerStagePlugin

from .qubit_reuse import QubitReuse


def generate_optimization_manager(pass_manager_config, optimization_level=None, type="default"):
    # Run before layout and any wire permutations. Reuse accepts arbitrary
    # gate arity. Later Qiskit stages handle translation to the target.
    return PassManager([QubitReuse(target=pass_manager_config.target, type=type)])


class QubitReusePluginDefault(PassManagerStagePlugin):
    """Plugin for using Qubit Reset and Reuse in Default Mode."""

    def pass_manager(self, pass_manager_config, optimization_level=None):
        """build qubit reuse init plugin stage pass manager. Default Mode."""
        return generate_optimization_manager(
            pass_manager_config=pass_manager_config,
            optimization_level=optimization_level,
        )


class QubitReusePluginNormal(PassManagerStagePlugin):
    """Plugin for using Qubit Reset and Reuse."""

    def pass_manager(self, pass_manager_config, optimization_level=None):
        """build qubit reuse init plugin stage pass manager in Normal Mode."""
        return generate_optimization_manager(
            pass_manager_config=pass_manager_config,
            optimization_level=optimization_level,
            type="normal",
        )


class QubitReusePluginDual(PassManagerStagePlugin):
    """Plugin for using Qubit Reset and Reuse. Dual Mode."""

    def pass_manager(self, pass_manager_config, optimization_level=None):
        """build qubit reuse init plugin stage pass manager in Dual Mode."""
        return generate_optimization_manager(
            pass_manager_config=pass_manager_config,
            optimization_level=optimization_level,
            type="dual",
        )
