"""Darwin SDK (MacOS) build target helpers and resolvers."""

from .sdk import AppleSDKVersion, get_macos_deployment_version
from .syslibroot import get_syslibroot

__all__ = ["AppleSDKVersion", "get_macos_deployment_version", "get_syslibroot"]
