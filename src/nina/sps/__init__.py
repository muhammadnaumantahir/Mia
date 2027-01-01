"""Self-Programming System (SPS) framework for Nina."""

from .architecture import (
    LayerDefinition,
    SPS_ARCHITECTURE_VERSION,
    SPS_LAYERS,
    get_layer,
)

__all__ = [
    "LayerDefinition",
    "SPS_ARCHITECTURE_VERSION",
    "SPS_LAYERS",
    "get_layer",
]
