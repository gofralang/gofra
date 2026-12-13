"""ABI specifications for different platforms."""

from .aarch64 import (
    AARCH64ABI,
    DarwinAARCH64ABI,
)
from .abi import ABI
from .amd64 import (
    AMD64ABI,
    DarwinAMD64ABI,
    LinuxAMD64ABI,
    SystemVAMD64ABI,
    WindowsAMD64ABI,
)

__all__ = [
    "AARCH64ABI",
    "ABI",
    "AMD64ABI",
    "DarwinAARCH64ABI",
    "DarwinAMD64ABI",
    "LinuxAMD64ABI",
    "SystemVAMD64ABI",
    "WindowsAMD64ABI",
]
