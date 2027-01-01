from collections.abc import Mapping, Sequence

from libgofra.diagnostics.fatal import InternalCompilerError
from libgofra.types import Type


def reorder_type_fields(
    order: Sequence[str],
    fields: Mapping[str, Type],
) -> tuple[Sequence[str], bool]:
    """Apply type fields reordering by their type alignment and size.

    :param order: Current order of fields
    :param fields: Types of fields

    :returns: Best ordering, was reorder or not
    """

    def order_aligned_key(field: str) -> tuple[int, int]:
        t = fields[field]
        return (t.alignment, t.size_in_bytes)

    if set(fields.keys()) != set(order):
        msg = f"Missing fields! Tried to reorder fields: {fields}, while order is: {order}, but they're different!"
        raise InternalCompilerError(msg)

    reordered = sorted(order, key=order_aligned_key, reverse=True)
    was_reordered = reordered != order
    return reordered, was_reordered
