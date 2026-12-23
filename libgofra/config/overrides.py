"""Partial nested overrides applied on top of configuration dataclasses."""

import dataclasses
from collections.abc import Mapping

type ConfigOverrides = Mapping[str, object]


def apply_overrides(config: object, overrides: ConfigOverrides) -> None:
    """Apply nested overrides onto given configuration dataclass tree.

    Keys must match field names of the configuration dataclasses, nested
    mappings are applied recursively. Only explicitly provided values are
    touched, so a layer never resets fields it does not mention.
    """
    for name, value in overrides.items():
        if not hasattr(config, name):
            msg = f"{type(config).__name__} has no configuration field '{name}'"
            raise AttributeError(msg)

        current = getattr(config, name)
        if dataclasses.is_dataclass(current) and isinstance(value, Mapping):
            apply_overrides(current, value)
            continue
        setattr(config, name, value)
