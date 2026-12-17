"""ABI specifications for AARCH64 platforms."""

from .aarch64 import AARCH64ABI
from .darwin_aarch64 import DarwinAARCH64ABI

__all__ = ["AARCH64ABI", "DarwinAARCH64ABI"]
