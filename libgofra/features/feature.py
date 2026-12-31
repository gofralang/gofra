from __future__ import annotations

from enum import Enum, StrEnum


class Stage(StrEnum):
    EXPERIMENTAL = "experimental"  # may change or disappear
    STABILIZING = "stabilizing"  # works, will become part of the language
    DEPRECATED = "deprecated"  # will be removed # noqa: vulture


class Feature(Enum):
    MODULES = ("modules", Stage.STABILIZING, "`import` statement", False)
    SLICES = ("slices", Stage.EXPERIMENTAL, "`[]T` slice syntax", False)
    BEST_FITTING_NUMBER_INFERENCE = (
        "best-fitting-number-inference",
        Stage.EXPERIMENTAL,
        "infer literal 100 as I8 instead of I64",
        False,
    )
    STRING_INTERPOLATION = (
        "string-interpolation",
        Stage.EXPERIMENTAL,
        '`"text {var}"` interpolation placeholders in string literals',
        False,
    )
    STRUCT_METHODS = (
        "struct-methods",
        Stage.EXPERIMENTAL,
        "allow to define and call structure methods",
        False,
    )

    def __init__(
        self,
        cli_name: str,
        stage: Stage,
        description: str,
        default: bool,  # noqa: FBT001
    ) -> None:
        self.cli_name = cli_name
        self.stage = stage
        self.description = description
        self.default = default

    @classmethod
    def from_name(cls, name: str) -> Feature | None:
        """Find a feature by CLI name (`best-fitting-...` or `best_fitting_...`)."""
        normalized = name.strip().replace("_", "-").lower()
        return next((f for f in cls if f.cli_name == normalized), None)


def default_features() -> frozenset[Feature]:
    return frozenset(f for f in Feature if f.default)
