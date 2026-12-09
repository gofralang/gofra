"""Resolution of Apple SDK versions (macOS deployment target, SDK version).

Used by both codegen (to emit `.build_version` into Mach-O objects) and
linker (to pass `-platform_version` to `ld`).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from platform import mac_ver
from subprocess import CalledProcessError, TimeoutExpired, run


@dataclass(frozen=True, slots=True)
class AppleSDKVersion:
    """Resolved Apple SDK version: deployment target and SDK version."""

    min_major: int
    min_minor: int
    sdk_major: int
    sdk_minor: int

    @property
    def min_version(self) -> float:
        return float(f"{self.min_major}.{self.min_minor}")

    @property
    def sdk_version(self) -> float:
        return float(f"{self.sdk_major}.{self.sdk_minor}")


def resolve_macos_sdk_version() -> AppleSDKVersion | None:
    """Resolve macOS deployment target and SDK version.

    Priority for the deployment target:
        1. `MACOSX_DEPLOYMENT_TARGET` environment variable (what `clang` uses).
        2. Current host macOS version (`platform.mac_ver()`).

    SDK version is resolved via `xcrun --sdk macosx --show-sdk-version`.

    Returns `None` if neither can be resolved (e.g. not on macOS, or
    Xcode CLT is not installed).
    """
    sdk = _resolve_sdk_version()
    if sdk is None:
        return None

    min_version = _resolve_min_version() or sdk
    return AppleSDKVersion(
        min_major=min_version[0],
        min_minor=min_version[1],
        sdk_major=sdk[0],
        sdk_minor=sdk[1],
    )


def _resolve_min_version() -> tuple[int, int] | None:
    env = os.environ.get("MACOSX_DEPLOYMENT_TARGET")
    if env:
        parsed = _parse_version(env)
        if parsed is not None:
            return parsed

    version = mac_ver()[0]
    if version:
        return _parse_version(version)

    return None


def _resolve_sdk_version() -> tuple[int, int] | None:
    try:
        proc = run(
            ["xcrun", "--sdk", "macosx", "--show-sdk-version"],  # noqa: S607
            check=True,
            capture_output=True,
            text=True,
            timeout=5.0,
        )
    except (OSError, CalledProcessError, TimeoutExpired):
        return None

    return _parse_version(proc.stdout.strip())


def _parse_version(text: str) -> tuple[int, int] | None:
    parts = text.split(".")
    if not parts or not parts[0].isdigit():
        return None
    major = int(parts[0])
    minor = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    return (major, minor)
