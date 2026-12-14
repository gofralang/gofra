import os
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from subprocess import run

from .output_format import AppleLinkerOutputFormat

# By default system library root is located here (`xcrun -sdk macosx --show-sdk-path`)
SYSLIBROOT_DEFAULT_PATH = Path("/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk")
SYSLIBROOT_XCRUN_GET_COMMAND = ("/usr/bin/xcrun", "-sdk", "macosx", "--show-sdk-path")


@lru_cache(maxsize=1)
def get_syslibroot_path() -> Path:
    """Get `syslibroot` path flag for linker. Do not call `xcrun` multiple times."""
    if sdkroot := os.environ.get("SDKROOT"):
        return Path(sdkroot)

    if SYSLIBROOT_DEFAULT_PATH.exists():
        return SYSLIBROOT_DEFAULT_PATH

    # TODO(@kirillzhosul): Add logging about performing `SYSLIBROOT_XCRUN_GET_COMMAND`

    process = run(SYSLIBROOT_XCRUN_GET_COMMAND, check=False)
    process.check_returncode()

    return Path(process.stdout.decode().strip())


def syslibroot_is_required(
    libraries: Iterable[str],
    output_format: AppleLinkerOutputFormat,
) -> bool:
    """Syslibroot is not required for non executables and not linking with system."""
    _ = output_format
    return "System" in libraries
