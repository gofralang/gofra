from libgofra.codegen.backends.aarch64.writer import (
    AARCH64BufferedWriterImplementation,
    AsmComment,
    AsmInstruction,
    AsmLine,
)


def peephole_isa_optimizer_pass(writer: AARCH64BufferedWriterImplementation) -> None:
    optimized: list[AsmLine] = []

    idx = 0
    while idx < len(writer.buffer):
        optimized_item, skip = _try_optimize_at(writer.buffer, idx)

        if optimized_item:
            optimized.append(optimized_item)
        idx += skip

    writer.buffer = optimized


def _try_optimize_at(buffer: list[AsmLine], idx: int) -> tuple[AsmLine | None, int]:
    if idx + 1 >= len(buffer):
        return buffer[idx], 1

    item1 = buffer[idx]
    item2 = buffer[idx + 1]

    if (
        isinstance(item1, AsmInstruction)
        and isinstance(item2, AsmInstruction)
        and item1.opcode == "str"
        and item2.opcode == "ldr"
        and "X" in item1.operands
        and "X" in item2.operands
    ):
        reg1 = item1.operands.split()[1][:-1]
        reg2 = item2.operands.split()[1][:-1]

        dest1 = " ".join(item1.operands.split()[2:])
        dest2 = " ".join(item2.operands.split()[2:])

        if dest1 == "[SP, -16]!" or dest2 != "[SP], #16":
            return buffer[idx], 1
        if reg1 == reg2:
            return AsmComment(
                text="optimized by peephole [pattern: redundant push-pop stack]",
            ), 2

    return buffer[idx], 1
