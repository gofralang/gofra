from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, FatalError

from .errors import FeatureNotEnabledError, UnknownFeatureError
from .feature import Feature, default_features

if TYPE_CHECKING:
    from collections.abc import Iterable

    from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class FeatureFlags:
    """Immutable set of enabled features. Carry it in the request/context, never read globally."""

    enabled: frozenset[Feature] = field(default_factory=default_features)

    def __contains__(self, feature: Feature) -> bool:
        return feature in self.enabled

    def with_enabled(self, *features: Feature) -> FeatureFlags:
        return FeatureFlags(self.enabled | frozenset(features))

    def with_disabled(self, *features: Feature) -> FeatureFlags:
        return FeatureFlags(self.enabled - frozenset(features))

    @classmethod
    def from_names(cls, names: Iterable[str]) -> FeatureFlags:
        """Defaults plus the named features. Raises `FatalError` on unknown names."""
        return cls().with_enabled(
            *(f for _, f in cls._names_to_features(names) if f is not None),
        )

    def without_names(self, names: Iterable[str]) -> FeatureFlags:
        """Defaults minus the named features. Raises `FatalError` on unknown names."""
        return self.with_disabled(
            *(f for _, f in self._names_to_features(names) if f is not None),
        )

    @classmethod
    def _names_to_features(
        cls,
        names: Iterable[str],
    ) -> list[tuple[str, Feature | None]]:
        names = list(names)
        found = [(n, Feature.from_name(n)) for n in names]
        unknown = [n for n, f in found if f is None]
        if unknown:
            raise FatalError(UnknownFeatureError(unknown))
        return found

    def check_is_enabled(
        self,
        feature: Feature,
        at: TokenLocation,
    ) -> DiagnosticSpec | None:
        """Check if given feature is enabled, otherwise raise fatal error requiring enabling it."""
        if feature in self:
            return None
        return FeatureNotEnabledError(feature=feature, at=at)
