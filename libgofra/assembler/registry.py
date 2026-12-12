from collections.abc import Generator
from typing import TYPE_CHECKING

from libgofra.assembler.errors import NoAssemblerDriver
from libgofra.diagnostics import FatalError
from libgofra.targets import Target

from .drivers import (
    AssemblerDriver,
    ClangAssemblerDriver,
    LLVMMcAssemblerDriver,
    WabtAssemblerDriver,
)

if TYPE_CHECKING:
    from libgofra.config.model import Config

# List of known drivers (registry)
_drivers: list[AssemblerDriver] = [
    LLVMMcAssemblerDriver(),
    ClangAssemblerDriver(),
    WabtAssemblerDriver(),
]


def find_driver_from_config(config: "Config") -> AssemblerDriver:
    """Find driver that is supposed to be used from configuration."""
    if config.assembler.driver == "auto":
        driver = _try_find_target_assembler_driver(config.target, config)
    else:
        driver = _find_driver_by_name(config.assembler.driver)

    if not driver:
        raise FatalError(
            NoAssemblerDriver(
                config.target,
                supported_drivers=get_supported_drivers(config.target),
            ),
        )

    return driver


def _find_driver_by_name(name: str) -> AssemblerDriver | None:
    for driver in _drivers:
        if driver.name == name:
            return driver

    return None


def _try_find_target_assembler_driver(
    target: Target,
    config: "Config",
) -> AssemblerDriver | None:
    """Get supported assembler (driver) for that target.

    Returns None if no suitable assembler either installed or supports that target
    """
    for driver in get_supported_drivers(target):
        if not driver.is_installed(config):
            continue
        return driver
    return None


def get_supported_drivers(target: Target) -> Generator[AssemblerDriver]:
    for driver in _drivers:
        if not driver.is_supported(target):
            continue
        yield driver
