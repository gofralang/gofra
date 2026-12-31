from libgofra.types import Type
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.pointer import PointerMemoryLocation, PointerType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.integers import I64Type


class SliceType(StructureType):
    """Type that holds array as an view (slice) of ArrayType."""

    element_type: Type

    def __init__(
        self,
        element_type: Type,
        *,
        memory_location: PointerMemoryLocation | None = None,
    ) -> None:
        self.element_type = element_type

        fields = {
            "data": PointerType(
                ArrayType(element_type=element_type, elements_count=0),
                memory_location=memory_location,
            ),
            "len": I64Type(),
        }

        super().__init__(
            name="Slice",
            fields=fields,
            methods={},
            order=list(fields.keys()),
            is_packed=False,
            reorder=False,
        )

    def __repr__(self) -> str:
        return f"[]{self.element_type}"
