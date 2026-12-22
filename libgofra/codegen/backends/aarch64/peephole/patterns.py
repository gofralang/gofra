"""AArch64 assembly peephole patterns.

Every pattern is a plain function `(buffer, index) -> PeepholeMatch | None`.
"""

from libgofra.codegen.asm.model import AsmInstruction, AsmLabel, AsmLine
from libgofra.codegen.asm.peephole import (
    PeepholeMatch,
    next_significant,
    previous_significant,
)


def _split_operands(text: str) -> list[str]:
    """Split instruction operands by top-level commas."""
    parts: list[str] = []
    current = ""
    depth = 0
    for char in text:
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1

        if char == "," and depth == 0:
            parts.append(current.strip())
            current = ""
            continue
        current += char

    if current.strip():
        parts.append(current.strip())
    return parts


def _normalized(text: str) -> str:
    return text.replace(" ", "").replace("#", "")


def _is_zero(text: str) -> bool:
    return _normalized(text) in ("0", "0x0")


def _instruction(line: AsmLine, *opcodes: str) -> AsmInstruction | None:
    if not isinstance(line, AsmInstruction):
        return None
    if opcodes and line.opcode not in opcodes:
        return None
    return line


def match_mov_self(buffer: list[AsmLine], index: int) -> PeepholeMatch | None:
    line = _instruction(buffer[index], "mov", "fmov")
    if line is None:
        return None
    operands = _split_operands(line.operands)
    if len(operands) != 2 or operands[0] != operands[1]:
        return None
    return PeepholeMatch()


def match_add_sub_zero(buffer: list[AsmLine], index: int) -> PeepholeMatch | None:
    line = _instruction(buffer[index], "add", "sub")
    if line is None:
        return None
    operands = _split_operands(line.operands)
    if len(operands) != 3 or not _is_zero(operands[2]):
        return None
    if operands[0] == operands[1]:
        return PeepholeMatch()
    replacement = AsmInstruction(
        opcode="mov",
        operands=f"{operands[0]}, {operands[1]}",
        comment=line.comment,
    )
    return PeepholeMatch(replacement=(replacement,))


def match_branch_to_next_label(
    buffer: list[AsmLine],
    index: int,
) -> PeepholeMatch | None:
    line = _instruction(buffer[index], "b")
    if line is None:
        return None
    target = line.operands.strip()
    if not target or " " in target:
        return None

    next_index = next_significant(buffer, index)
    if next_index is None:
        return None
    next_line = buffer[next_index]
    if not isinstance(next_line, AsmLabel) or next_line.name != target:
        return None
    return PeepholeMatch()


def match_unreachable_after_terminator(
    buffer: list[AsmLine],
    index: int,
) -> PeepholeMatch | None:
    if _instruction(buffer[index]) is None:
        return None

    previous_index = previous_significant(buffer, index)
    if previous_index is None:
        return None
    previous = _instruction(buffer[previous_index], "b", "br", "ret")
    if previous is None:
        return None
    return PeepholeMatch()


def match_redundant_push_pop(
    buffer: list[AsmLine],
    index: int,
) -> PeepholeMatch | None:
    push = _instruction(buffer[index], "str")
    if push is None:
        return None
    push_operands = _split_operands(push.operands)
    if len(push_operands) != 2 or _normalized(push_operands[1]) != "[SP,-16]!":
        return None

    pop_index = next_significant(buffer, index)
    if pop_index is None:
        return None
    pop = _instruction(buffer[pop_index], "ldr")
    if pop is None:
        return None
    pop_operands = _split_operands(pop.operands)
    if len(pop_operands) < 2 or _normalized(",".join(pop_operands[1:])) != "[SP],16":
        return None
    if push_operands[0] != pop_operands[0]:
        return None

    # Keep transparent lines (comments, .loc) between the removed pair.
    return PeepholeMatch(
        replacement=tuple(buffer[index + 1 : pop_index]),
        consumed=pop_index - index + 1,
    )
