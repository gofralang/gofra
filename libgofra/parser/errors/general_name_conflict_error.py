from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type
from libgofra.types.composite.structure import StructureType
from libgofra.types.generics import GenericParametrizedType

type HOLDER_T = (
    StructureType
    | Function
    | Variable[Type]
    | Type
    | GenericParametrizedType
    | str
    | Module
)


def _describe(holder: HOLDER_T) -> str:
    match holder:
        case Function():
            return f"function '{holder.name}'"
        case Variable():
            return f"variable '{holder.name}'"
        case Module():
            return f"module '{holder.as_name}'"
        case str():
            return holder
        case _:
            return repr(holder)


def _location(holder: HOLDER_T) -> TokenLocation | None:
    if isinstance(holder, (Function, Variable)):
        return holder.defined_at
    return getattr(holder, "defined_at", None)


@dataclass(frozen=True, slots=True)
class GeneralNameHolderConflictError(DiagnosticSpec):
    code = "name-conflict"

    name_holder: HOLDER_T
    conflicting_holder: HOLDER_T

    def message(self) -> str:
        return (
            f"{_describe(self.conflicting_holder)} redefines "
            f"the name of {_describe(self.name_holder)}"
        )

    def labels(self) -> Sequence[Label]:
        labels: list[Label] = []
        at = _location(self.conflicting_holder)
        if at is not None:
            labels.append(Label(at, "name redefined here", primary=True))
        first = _location(self.name_holder)
        if first is not None:
            labels.append(Label(first, "first defined here"))
        return tuple(labels)

    def help(self) -> str | None:
        return "rename one of the definitions"
