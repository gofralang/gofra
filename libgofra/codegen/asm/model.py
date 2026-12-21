"""Target-independent model of textual assembly lines."""

from dataclasses import dataclass

from libgofra.codegen.sections import SectionType


@dataclass(frozen=False, slots=True)
class AsmInstruction:
    opcode: str
    operands: str
    comment: str | None = None


@dataclass(frozen=False, slots=True)
class AsmRawInstruction:
    text: str


@dataclass(frozen=False, slots=True)
class AsmLabel:
    name: str


@dataclass(frozen=False, slots=True)
class AsmComment:
    text: str


@dataclass(frozen=False, slots=True)
class AsmDirective:
    name: str
    args: tuple[str | int, ...] = ()
    comment: str | None = None


@dataclass(frozen=False, slots=True)
class AsmSection:
    section: SectionType


type AsmLine = (
    AsmInstruction
    | AsmLabel
    | AsmComment
    | AsmDirective
    | AsmSection
    | AsmRawInstruction
)
