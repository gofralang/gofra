"""Buffered assembly writer shared by native codegen backends."""

from __future__ import annotations

from typing import IO, TYPE_CHECKING, Protocol

from libgofra.codegen.asm.model import (
    AsmComment,
    AsmDirective,
    AsmInstruction,
    AsmLabel,
    AsmLine,
    AsmRawInstruction,
    AsmSection,
)
from libgofra.codegen.sections import SectionType, get_os_assembler_section

if TYPE_CHECKING:
    from libgofra.codegen.config import CodegenConfig
    from libgofra.targets.target import Target


class AssemblyWriter(Protocol):
    """Minimal interface for emitting textual assembly."""

    config: CodegenConfig

    def section(self, section: SectionType) -> None: ...
    def comment(self, line: str) -> None: ...
    def comment_eol(self, line: str) -> None: ...
    def label(self, label: str) -> None: ...

    def directive(
        self,
        directive: str,
        *args: str | int,
        comment: str | None = None,
    ) -> None: ...

    def instruction(self, opcode: str, operands: str) -> None: ...
    def raw_instruction(self, text: str) -> None: ...


class BufferedAssemblyWriter(AssemblyWriter):
    """Collect assembly lines and render them for the target assembler."""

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
        if not self.buffer:
            self.buffer.append(AsmComment(text=line))
            return
        last = self.buffer[-1]
        if isinstance(last, (AsmDirective, AsmInstruction)) and last.comment is None:
            last.comment = line
            return
        self.buffer.append(AsmComment(text=line))

    def comment_eol(self, line: str) -> None:
        if self.config.no_compiler_comments:
            return
        self.buffer.append(AsmComment(text=line))

    def label(self, label: str) -> None:
        """Emit label to code."""
        self.buffer.append(AsmLabel(name=label))

    def directive(
        self,
        directive: str,
        *args: str | int,
        comment: str | None = None,
    ) -> None:
        self.buffer.append(AsmDirective(name=directive, args=args, comment=comment))

    def instruction(self, opcode: str, operands: str) -> None:
        self.buffer.append(AsmInstruction(opcode=opcode, operands=operands))

    def raw_instruction(self, text: str) -> None:
        self.buffer.append(AsmRawInstruction(text=text))

    def flush(self) -> None:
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
