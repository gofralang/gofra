from collections.abc import Generator
from typing import TYPE_CHECKING

from libgofra.diagnostics import FatalError
from libgofra.linker.errors.no_linker_driver import NoLinkerDriver
from libgofra.targets import Target

from .drivers import (
    AppleLinkerDriver,
    GNULinkerDriver,
    LinkerDriver,
    MsvcLinkerDriver,
)

if TYPE_CHECKING:
    from libgofra.config.model import Config

# List of known drivers (registry)
_drivers: list[LinkerDriver] = [
    AppleLinkerDriver(),
    GNULinkerDriver(),
    MsvcLinkerDriver(),
]


def find_driver_from_config(config: "Config") -> LinkerDriver:
    """Find linker driver that is supposed to be used from configuration."""
    if config.linker.driver == "auto":
        driver = _try_find_target_linker_driver(config.target, config)
    else:
        driver = _find_driver_by_name(config.assembler.driver)

    if not driver:
        raise FatalError(
            NoLinkerDriver(
                config.target,
                supported_drivers=get_supported_drivers(config.target),
            ),
        )

    return driver


def _find_driver_by_name(name: str) -> LinkerDriver | None:
    for driver in _drivers:
        if driver.name == name:
            return driver

    return None


def _try_find_target_linker_driver(
    target: Target,
    config: "Config",
) -> LinkerDriver | None:
    """Get supported linker (driver) for that target.

    Returns None if no suitable linker either installed or supports that target
    """
    for driver in get_supported_drivers(target):
        if not driver.is_installed(config):
            continue
        return driver
    return None


def get_supported_drivers(target: Target) -> Generator[LinkerDriver]:
    for driver in _drivers:
        if not driver.is_supported(target):
            continue
        yield driver
