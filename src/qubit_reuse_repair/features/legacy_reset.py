"""Compatibility wrapper for the canonical reset-lowering implementation."""
from ..compiler.reset_lowering import lower_resets_to_measure_x


def normalize_reset_for_depth(qc):
    """Historical API name; now delegates to the shared reset-lowering path."""
    return lower_resets_to_measure_x(qc)
