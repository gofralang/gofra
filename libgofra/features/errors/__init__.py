"""Errors and diagnostics for feature system."""

from .feature_not_enabled import FeatureNotEnabledError
from .unknown_feature import UnknownFeatureError

__all__ = ["FeatureNotEnabledError", "UnknownFeatureError"]
