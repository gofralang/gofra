"""Darwin SDK integration."""

from __future__ import annotations

from dataclasses import dataclass
from os import environ
from subprocess import TimeoutExpired, run
from typing import TYPE_CHECKING, NamedTuple

from libgofra.driver.diagnostics import DiagnosticSink

if TYPE_CHECKING:
    from libgofra.driver.diagnostics import DiagnosticSink


class _Version(NamedTuple):
    major: int
    minor: int

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}"


@dataclass(frozen=True, slots=True)
class AppleSDKVersion:
    """Resolved Apple SDK version: deployment target and SDK version."""

    target: str
    min: _Version
    sdk: _Version


_DEFAULT_MACOS_MIN_VERSION = _Version(major=11, minor=0)

# TODO(@kirillzhosul): Cached without context
_cached_version: AppleSDKVersion | None = None


def get_macos_deployment_version(sink: DiagnosticSink) -> AppleSDKVersion | None:
    """Resolve macOS deployment target and SDK version.

    SDK version is resolved via `xcrun --sdk macosx --show-sdk-version`.

    Returns `None` if neither can be resolved (e.g. not on macOS, or Xcode CLT is not installed).
    """
    global _cached_version  # noqa: PLW0603

    if _cached_version:
        return _cached_version

    if not (sdk_version := _get_sdk_version_from_xcrun(sdk="macosx", sink=sink)):
        return None

    if not (min_version := _get_macos_min_sdk_version(sink)):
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


def _get_macos_min_sdk_version(sink: DiagnosticSink) -> _Version | None:
    if version := _get_macos_min_sdk_version_from_environment():
        return version

    sink.info(
        f"MACOSX_DEPLOYMENT_TARGET not set, using default {_DEFAULT_MACOS_MIN_VERSION}",
    )
    return _DEFAULT_MACOS_MIN_VERSION


def _get_macos_min_sdk_version_from_environment() -> _Version | None:
    deployment_target = environ.get("MACOSX_DEPLOYMENT_TARGET", default=None)
    if deployment_target is None:
        return None

    return _try_parse_sdk_version(deployment_target)


def _get_sdk_version_from_xcrun(sdk: str, sink: DiagnosticSink) -> _Version | None:
    if raw := _get_raw_sdk_version_from_xcrun(sdk=sdk, sink=sink):
        return _try_parse_sdk_version(raw)
    return None


def _try_parse_sdk_version(text: str) -> _Version | None:
    """Parse `<major>[.<minor>[.<patch>...]]` into `_Version`.

    Accepts leading/trailing whitespace. Extra components after `minor`
    (patch, build) are ignored. Non-numeric components after the first
    cause the minor to default to 0 (e.g. `14.5beta` -> `14.0`).
    Returns `None` if the major component is missing or not numeric.
    """
    text = text.strip()
    if not text:
        return None

    parts = text.split(".")
    major_part = parts[0]
    if not major_part.isdigit():
        return None

    major = int(major_part)
    minor = 0
    if len(parts) > 1 and parts[1].isdigit():
        minor = int(parts[1])

    return _Version(major=major, minor=minor)
