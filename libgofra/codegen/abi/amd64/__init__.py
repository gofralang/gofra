"""ABI specifications for AMD64 platforms."""

from .amd64 import AMD64ABI
from .darwin_amd64 import DarwinAMD64ABI
from .linux_amd64 import LinuxAMD64ABI
from .systemv_amd64 import SystemVAMD64ABI
from .windows_amd64 import WindowsAMD64ABI

__all__ = [
    "AMD64ABI",
    "DarwinAMD64ABI",
    "LinuxAMD64ABI",
    "SystemVAMD64ABI",
    "WindowsAMD64ABI",
]
