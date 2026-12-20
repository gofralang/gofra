from dataclasses import dataclass
from typing import IO, Literal, Protocol

from libgofra.codegen.config import CodegenConfig
from libgofra.codegen.sections._factory import SectionType, get_os_assembler_section
from libgofra.targets.target import Target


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


type SYM_SECT_DIRECTIVES = Literal[
    "zero",
    "byte",
    "short",
    "quad",
    "word",
    "half",
    "ascii",
    "asciz",
    "long",
    "space",
    "fill",
]
type DIRECTIVES = (
    SYM_SECT_DIRECTIVES
    | Literal[
        "p2align",
        "align",
        "balign",
        "globl",
        "file",
        "loc",
        "cfi_startproc",
        "cfi_endproc",
        "cfi_def_cfa_offset",
        "cfi_def_cfa",
        "cfi_offset",
        "set",
        "cfi_def_cfa_register",
        "subsections_via_symbols",
        "build_version",
    ]
)


class WriterProtocol(Protocol):
    config: CodegenConfig

    def section(self, section: SectionType) -> None: ...
    def comment(self, line: str) -> None: ...
    def comment_eol(self, line: str) -> None: ...
    def label(self, label: str) -> None: ...

    def directive(
        self,
        directive: DIRECTIVES,
        *args: str | int,
    ) -> None: ...

    def instruction(self, opcode: str, operands: str) -> None: ...
    def raw_instruction(self, text: str) -> None: ...

    def sym_sect_directive(
        self,
        directive: SYM_SECT_DIRECTIVES,
        *args: str | int,
        comment: str | None = None,
    ) -> None: ...

    def dwarf_loc_directive(self, n: int, line: int, col: int) -> None:
        return self.directive("loc", " ".join(map(str, [n, line, col])))


class AARCH64BufferedWriterImplementation(WriterProtocol):
    buffer: list[AsmLine]
    config: CodegenConfig

    target: Target

    def __init__(
        self,
        fd: IO[str],
        config: CodegenConfig,
        target: Target,
    ) -> None:
        self.fd = fd
        self.target = target
        self.buffer = []
        self.config = config

    def section(self, section: SectionType) -> None:
        self.buffer.append(AsmSection(section=section))

    def comment(self, line: str) -> None:
        if self.config.no_compiler_comments:
            return
        assert isinstance(self.buffer[-1], (AsmDirective, AsmInstruction)), self.buffer[
            -1
        ]
        assert self.buffer[-1].comment is None
        self.buffer[-1].comment = line

    def comment_eol(self, line: str) -> None:
        if self.config.no_compiler_comments:
            return
        self.buffer.append(AsmComment(text=line))

    def label(self, label: str) -> None:
        """Emit label to code."""
        self.buffer.append(AsmLabel(name=label))

    def directive(
        self,
        directive: DIRECTIVES,
        *args: str | int,
        comment: str | None = None,
    ) -> None:
        self.buffer.append(AsmDirective(name=directive, args=args, comment=comment))

    def instruction(self, opcode: str, operands: str) -> None:
        self.buffer.append(AsmInstruction(opcode=opcode, operands=operands))

    def raw_instruction(self, text: str) -> None:
        self.buffer.append(AsmRawInstruction(text=text))

    def sym_sect_directive(
        self,
        directive: SYM_SECT_DIRECTIVES,
        *args: str | int,
        comment: str | None = None,
    ) -> None:
        self.directive(directive, *args, comment=comment)

    def full_buffer_flush(self) -> None:
        for cis_line in self.buffer:
            match cis_line:
                case AsmDirective():
                    text = " ".join(
                        [f".{cis_line.name}", ",".join(map(str, cis_line.args))],
                    )
                    self.fd.write(f"\t{text}")
                    if cis_line.comment:
                        self.fd.write(f" ; {cis_line.comment}")
                case AsmComment():
                    self.fd.write(f"\t// {cis_line.text}")
                case AsmLabel():
                    self.fd.write(f"{cis_line.name}:")
                case AsmInstruction():
                    self.fd.write(f"\t{cis_line.opcode} {cis_line.operands}")
                    if cis_line.comment:
                        self.fd.write(f" ; {cis_line.comment}")
                case AsmSection():
                    text = f".section {get_os_assembler_section(cis_line.section, self.target)}"
                    self.fd.write(f"\t{text}")
                case AsmRawInstruction():
                    self.fd.write(f"\t{cis_line.text}")

            self.fd.write("\n")
