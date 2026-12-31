"""Explicit ingress for external reuse-plan generators."""
from .chains import ExplicitChainsAdapter, GidNETChainsAdapter, CaQRChainsAdapter, DQCCChainsAdapter
from .dqcc import DQCCAdapter, DQCCPlan
from .qr_map import QRMapAdapter, QRMapPlan
from .caqr import CaQRActivityMismatch, CaQRAdapter, CaQRNativeSR, CaQRPlan, import_caqr_plan
from .decross import DeCrossAdapter, DeCrossPlan

GENERATOR_ADAPTERS = {
    "CaQR": CaQRChainsAdapter,
    "DQCC": DQCCChainsAdapter,
    "GidNET": GidNETChainsAdapter,
    QRMapAdapter.name: QRMapAdapter,
    CaQRAdapter.name: CaQRAdapter,
    DeCrossAdapter.name: DeCrossAdapter,
}

__all__ = ["ExplicitChainsAdapter", "GidNETChainsAdapter", "CaQRChainsAdapter",
           "DQCCChainsAdapter", "DQCCAdapter", "DQCCPlan", "QRMapAdapter", "QRMapPlan", "GENERATOR_ADAPTERS",
           "CaQRActivityMismatch", "CaQRAdapter", "CaQRNativeSR", "CaQRPlan", "import_caqr_plan",
           "DeCrossAdapter", "DeCrossPlan"]
