"""Resolve pass errors for language users."""

from .composite_by_value_requires_aarch64 import (
    CompositeByValueRequiresAArch64Error,
)
from .expression_result_exceeds_stack_cell import (
    ExpressionResultExceedsStackCellError,
)
from .field_access_on_non_aggregate import FieldAccessOnNonAggregateTypeError
from .index_out_of_bounds import IndexOutOfBoundError
from .index_with_zero_stride import IndexWithZeroStrideError
from .non_integer_index import NonIntegerIndexError
from .reference_to_constant_variable import ReferenceToConstantVariableError
from .type_is_not_indexable import NotIndexableError
from .unknown_field_accessor import UnknownFieldAccessorError

__all__ = (
    "CompositeByValueRequiresAArch64Error",
    "ExpressionResultExceedsStackCellError",
    "FieldAccessOnNonAggregateTypeError",
    "IndexOutOfBoundError",
    "IndexWithZeroStrideError",
    "NonIntegerIndexError",
    "NotIndexableError",
    "ReferenceToConstantVariableError",
    "UnknownFieldAccessorError",
)
