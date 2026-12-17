"""Darwin SDK integration."""

from __future__ import annotations

from dataclasses import dataclass
from os import environ
from subprocess import TimeoutExpired, run
from typing import TYPE_CHECKING

from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.platforms.darwin.libresolver import (
    libresolver_resolve_max_version_from_lib_args,
)

from ._version import Version

if TYPE_CHECKING:
    from pathlib import Path

    from libgofra.driver.diagnostics import DiagnosticSink


@dataclass(frozen=True, slots=True)
class AppleSDKVersion:
    """Resolved Apple SDK version: deployment target and SDK version."""

    target: str
    min: Version
    sdk: Version


_DEFAULT_MACOS_MIN_VERSION = Version(major=11, minor=0)

# TODO(@kirillzhosul): Cached without context
_cached_version: AppleSDKVersion | None = None


def get_macos_deployment_version(
    sink: DiagnosticSink,
    libraries: list[str] | None = None,
    libraries_search_paths: list[Path] | None = None,
    *,
    use_cache: bool = True,
) -> AppleSDKVersion | None:
    """Resolve macOS deployment target and SDK version.

    SDK version is resolved via `xcrun --sdk macosx --show-sdk-version`.

    Returns `None` if neither can be resolved (e.g. not on macOS, or Xcode CLT is not installed).
    """
    global _cached_version  # noqa: PLW0603

    if use_cache and _cached_version:
        return _cached_version

    if not (sdk_version := _get_sdk_version_from_xcrun(sdk="macosx", sink=sink)):
        return None

    if not (
        min_version := _get_macos_min_sdk_version(
            sink,
            libraries,
            libraries_search_paths,
        )
    ):
        return None

    version = AppleSDKVersion(
        target="macosx",
        min=min_version,
        sdk=sdk_version,
    )

    _cached_version = version
    return version


def _get_raw_sdk_version_from_xcrun(
    sdk: str,
    *,
    sink: DiagnosticSink,
    timeout: float = 30.0,
) -> str | None:
    """Acquire system library root from running external `xcrun` command (Xcode CLT)."""
    command = ("xcrun", "-sdk", sdk, "--show-sdk-version")
    sink.command(command)

    try:
        process = run(
            command,
            check=False,
            capture_output=True,
            timeout=timeout,
            text=True,
        )
    except TimeoutExpired:
        sink.warning(f"`xcrun` timed out after {int(timeout)}s: {command}")
        return None
    except FileNotFoundError:
        sink.warning("`xcrun` not found; install Xcode Command Line Tools")
        return None
    if process.returncode:
        sink.warning(f"`xcrun` exit code: {process.returncode}")
        return None

    return process.stdout.strip()


def _get_macos_min_sdk_version(
    sink: DiagnosticSink,
    libraries: list[str] | None = None,
    libraries_search_paths: list[Path] | None = None,
) -> Version | None:
    if version := _get_macos_min_sdk_version_from_environment():
        return version

    if max_lib_versions := libresolver_resolve_max_version_from_lib_args(
        libraries or [],
        libraries_search_paths or [],
    ):
        sink.info(
            f"derived MACOSX_DEPLOYMENT_TARGET={max_lib_versions} from linked dylibs",
        )
        return max_lib_versions

    sink.info(
        f"MACOSX_DEPLOYMENT_TARGET not set, using default {_DEFAULT_MACOS_MIN_VERSION}",
    )
    return _DEFAULT_MACOS_MIN_VERSION


def _get_macos_min_sdk_version_from_environment() -> Version | None:
    deployment_target = environ.get("MACOSX_DEPLOYMENT_TARGET", default=None)
    if deployment_target is None:
        return None

    return Version.parse(deployment_target)


def _get_sdk_version_from_xcrun(sdk: str, sink: DiagnosticSink) -> Version | None:
    if raw := _get_raw_sdk_version_from_xcrun(sdk=sdk, sink=sink):
        return Version.parse(raw)
    return None
