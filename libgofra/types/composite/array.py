from libgofra.types._base import CompositeType, PrimitiveType, Type


class ArrayType(CompositeType):
    """Contiguous blob of memory that contains specified type in each section of size of that element."""

    _element_type: Type
    _elements_count: int

    size_in_bytes: int

    def __init__(self, element_type: Type, elements_count: int) -> None:
        assert elements_count >= 0
        self._element_type = element_type
        self._elements_count = elements_count

        self.size_in_bytes = self.element_type.size_in_bytes * self.elements_count
        self.alignment = self.element_type.alignment

    @property
    def elements_count(self) -> int:
        return self._elements_count

    @property
    def element_type(self) -> Type:
        return self._element_type

    def flatten(self) -> "ArrayType":
        """Transform multidimensional array into flat 1D array (flat memory structure)."""
        count = self.elements_count
        inner = self.element_type

        while isinstance(inner, ArrayType):
            count *= inner.elements_count
            inner = inner.element_type

        return ArrayType(
            element_type=inner,
            elements_count=count,
        )

    def __repr__(self) -> str:
        # - Examples:
        # > i8[3], (*i8)[3]
        if isinstance(self.element_type, PrimitiveType):
            return f"{self.element_type}[{self.elements_count}]"
        return f"({self.element_type})[{self.elements_count}]"
