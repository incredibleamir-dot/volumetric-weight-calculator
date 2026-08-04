"""CBM and volumetric-weight calculator for freight shipments."""

from .core import (
    AIR_DIVISORS,
    DIMENSIONS_TO_METERS,
    LineItem,
    Result,
    WEIGHTS_TO_KG,
    compute,
    format_summary,
)

__version__ = "1.0.0"
VERSION = __version__

__all__ = [
    "LineItem",
    "Result",
    "DIMENSIONS_TO_METERS",
    "WEIGHTS_TO_KG",
    "AIR_DIVISORS",
    "compute",
    "format_summary",
    "__version__",
    "VERSION",
]