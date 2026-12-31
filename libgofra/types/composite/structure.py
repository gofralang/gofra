from collections.abc import Mapping, MutableMapping, Sequence
from copy import copy
from typing import TYPE_CHECKING

from libgofra.types._base import CompositeType, NamedType, Type
from libgofra.types.reordering import reorder_type_fields

if TYPE_CHECKING:
    from libgofra.types import FunctionType


class StructureType(CompositeType, NamedType):
    """Type that holds fields with their types as structure (product type)."""

    _natural_fields: Mapping[str, Type]
    _natural_order: Sequence[str]

    _field_offsets: MutableMapping[str, int]
    _field_order: Sequence[str]

    _is_packed: bool
    _is_reordering_allowed: bool

    _was_reordered: bool

    _methods: "MutableMapping[str, FunctionType]"

    def __init__(  # noqa: PLR0913
        self,
        name: str,
        fields: Mapping[str, Type],
        order: Sequence[str],
        methods: "MutableMapping[str, FunctionType]",
        *,
        is_packed: bool,
        reorder: bool = False,
    ) -> None:
        self.name = name

        self._natural_fields = fields
        self._natural_order = order

        self._field_offsets = {}
        self._field_order = self._natural_order

        self._methods = copy(methods)
        self._was_reordered = False

        self._is_packed = is_packed
        self._is_reordering_allowed = reorder

        self._rebuild()

    def has_method(self, name: str) -> bool:
        return name in self._methods

    def get_method(self, name: str) -> "FunctionType | None":
        return self._methods.get(name)

    def add_method(self, name: str, signature: "FunctionType") -> None:
        assert name not in self._methods
        self._methods[name] = signature

    def __repr__(self) -> str:
        status = "packed" if self.is_packed else "aligned"
        if self._was_reordered:
            status += ", reordered"
        return f"struct {self.name} ({status})"

    def _rebuild(self) -> None:
        assert not set(self.natural_fields.keys()).difference(set(self.natural_order))
        self._field_offsets = {}

        if self._is_reordering_allowed:
            (self._field_order, self._was_reordered) = reorder_type_fields(
                order=self.natural_order,
                fields=self.natural_fields,
            )

        if self.is_packed:
            return self._rebuild_packed()
        return self._rebuild_unpacked()

    def _rebuild_unpacked(self) -> None:
        assert not self.is_packed

        offset = 0
        alignment = 1
        for field in self.order:
            field_type = self.get_field_type(field)
            field_alignment = field_type.alignment
            alignment = max(alignment, field_alignment)

            if offset % field_alignment != 0:
                padding = field_alignment - (offset % field_alignment)
                offset += padding

            self._field_offsets[field] = offset
            offset += field_type.size_in_bytes

        if offset % alignment != 0:
            # Ending padding
            padding = alignment - (offset % alignment)
            offset += padding

        self.alignment = alignment
        self.size_in_bytes = offset

    def _rebuild_packed(self) -> None:
        assert self.is_packed

        offset = 0
        for field in self.order:
            assert self.has_field(field)
            self._field_offsets[field] = offset

            field_size = self.get_field_type(field).size_in_bytes
            offset += field_size

        self.alignment = 1
        self.size_in_bytes = offset

    def get_field_offset(self, field_name: str) -> int:
        """Get byte offset for given field (to access this field). Applies alignment if unpacked."""
        assert self.has_field(field_name)
        return self._field_offsets[field_name]

    def get_field_type(self, field_name: str) -> Type:
        """Get underlying type of field by name."""
        assert field_name in self._natural_fields
        return self._natural_fields[field_name]

    def backpatch(
        self,
        fields: Mapping[str, Type],
        order: Sequence[str],
        methods: "MutableMapping[str, FunctionType] | None" = None,
        *,
        has_forward_reference: bool = False,
    ) -> None:
        """Backpatch structure with new fields.

        Required when building an structure as *reference* (e.g non-immediate structure parsing)
        """
        self._natural_fields = fields
        self._natural_order = order
        self._field_order = self._natural_order
        self._methods = self._methods if methods is None else copy(methods)
        self._rebuild()
        if has_forward_reference:
            # TODO: proper backpatch for forward ref.
            self._rebuild()

    def has_field(self, field_name: str) -> bool:
        """Is structure has this field in natural fields?."""
        return field_name in self._natural_fields

    @property
    def natural_fields(self) -> Mapping[str, Type]:
        """Mapping from field name to its corresponding type as specified within structure content.

        Does not apply any alignment, order as-is.
        """
        return self._natural_fields

    @property
    def natural_order(self) -> Sequence[str]:
        """Order of fields in structure as specified within structure content."""
        return self._natural_order

    @property
    def is_packed(self) -> bool:
        """Is structure applies reordering/alignment."""
        return self._is_packed

    @property
    def order(self) -> Sequence[str]:
        """Final layout order of memory for that structure fields."""
        return self._field_order

    @property
    def is_reordering_allowed(self) -> bool:
        return self._is_reordering_allowed

    @property
    def was_reordered(self) -> bool:
        """Is reordering was applied for that structure and fields differs from natural order."""
        return self._was_reordered
