"""Darwin system library root helper."""

from __future__ import annotations

from os import environ
from pathlib import Path
from subprocess import TimeoutExpired, run
from typing import TYPE_CHECKING

from libgofra.driver.diagnostics import DiagnosticSink

if TYPE_CHECKING:
    from libgofra.driver.diagnostics import DiagnosticSink


def get_syslibroot(
    sdk: str,
    sink: DiagnosticSink,
) -> Path | None:
    """Acquire system library root path flag for linker (for searching for system libraries).

    Priority of resolving:
      1. Environment `SDKROOT`
      2. `xcrun` call

    :param sdk: SDK to use, e.g `macosx`
    :param sink: Diagnostics sink for reporting commands ran
    """
    if syslibroot := _get_syslibroot_from_env():
        return syslibroot

    if syslibroot := _get_syslibroot_from_xcrun(sdk, sink=sink):
        return syslibroot

    return None


def _get_syslibroot_from_xcrun(
    sdk: str,
    *,
    sink: DiagnosticSink,
    timeout: float = 30.0,
) -> Path | None:
    """Acquire system library root from running external `xcrun` command (Xcode CLT)."""
    command = ("xcrun", "-sdk", sdk, "--show-sdk-path")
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

    syslibroot = Path(process.stdout.strip())
    if not syslibroot.exists(follow_symlinks=True):
        sink.warning(f"`xcrun` gave invalid path: {syslibroot}")
        return None

    return syslibroot


def _get_syslibroot_from_env() -> Path | None:
    """Acquire system library root from user-defined (overriden) environment variable."""
    sdkroot = environ.get("SDKROOT", default=None)
    if sdkroot is None:
        return None

    syslibroot = Path(sdkroot)
    if syslibroot.exists(follow_symlinks=True):
        return syslibroot

    return None
