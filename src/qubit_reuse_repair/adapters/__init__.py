"""Explicit ingress for external reuse-plan generators."""
from .chains import ExplicitChainsAdapter, GidNETChainsAdapter, CaQRChainsAdapter, DQCCChainsAdapter
from .qr_map import QRMapAdapter, QRMapPlan
from .caqr import CaQRActivityMismatch, CaQRAdapter, CaQRNativeSR, CaQRPlan, import_caqr_plan

GENERATOR_ADAPTERS = {
    "CaQR": CaQRChainsAdapter,
    "DQCC": DQCCChainsAdapter,
    "GidNET": GidNETChainsAdapter,
    QRMapAdapter.name: QRMapAdapter,
    CaQRAdapter.name: CaQRAdapter,
}

__all__ = ["ExplicitChainsAdapter", "GidNETChainsAdapter", "CaQRChainsAdapter",
           "DQCCChainsAdapter", "QRMapAdapter", "QRMapPlan", "GENERATOR_ADAPTERS",
           "CaQRActivityMismatch", "CaQRAdapter", "CaQRNativeSR", "CaQRPlan", "import_caqr_plan"]
