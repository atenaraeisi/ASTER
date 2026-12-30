"""Explicit ingress for external reuse-plan generators."""
from .chains import ExplicitChainsAdapter, GidNETChainsAdapter, CaQRChainsAdapter, DQCCChainsAdapter
from .qr_map import QRMapAdapter, QRMapPlan

GENERATOR_ADAPTERS = {
    "CaQR": CaQRChainsAdapter,
    "DQCC": DQCCChainsAdapter,
    "GidNET": GidNETChainsAdapter,
    QRMapAdapter.name: QRMapAdapter,
}

__all__ = ["ExplicitChainsAdapter", "GidNETChainsAdapter", "CaQRChainsAdapter",
           "DQCCChainsAdapter", "QRMapAdapter", "QRMapPlan", "GENERATOR_ADAPTERS"]
