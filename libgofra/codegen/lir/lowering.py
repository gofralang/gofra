from __future__ import annotations

from typing import TYPE_CHECKING, SupportsIndex, assert_never

from libgofra.codegen.backends.general import CODEGEN_GOFRA_CONTEXT_LABEL
from libgofra.codegen.cfg.lowering import lower_hir_function_to_cfg
from libgofra.codegen.cfg.terminator import CFGTerminator, CFGTerminatorKind
from libgofra.codegen.common.float_bits import float_to_bits
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.common.mangling import mangle_hir_symbol_name
from libgofra.codegen.registers import RegisterClass, VirtualRegister
from libgofra.diagnostics import InternalCompilerError
from libgofra.hir.operator import (
    FunctionCallOperand,
    Operator,
    OperatorType,
    TypecastMeta,
)
from libgofra.hir.variable import Variable, VariableStorageClass
from libgofra.types import CharType, F32Type, FunctionType, Type

from .builder import LIRBuilder
from .types import (
    LIRBlock,
    LIRFunction,
    PushStack,
    Ret,
    SourceLocation,
)

if TYPE_CHECKING:
    from libgofra.codegen.cfg.basic_block import CFGBasicBlock
    from libgofra.codegen.cfg.cfg import CFG
    from libgofra.codegen.cfg.hir_normalizer import CFGNormalizedOperator
    from libgofra.codegen.common.string_pool import StringPool
    from libgofra.codegen.config import CodegenConfig
    from libgofra.hir.function import Function
    from libgofra.hir.module import Module


def lower_hir_to_lir(
    function: Function,
    module: Module,
    string_pool: StringPool,
    config: CodegenConfig,
) -> LIRFunction:
    cfg = lower_hir_function_to_cfg(function, config)
    return lower_hir_cfg_to_lir(
        cfg,
        function=function,
        module=module,
        string_pool=string_pool,
    )


def lower_hir_cfg_to_lir(
    cfg: CFG[CFGNormalizedOperator],
    *,
    function: Function,
    module: Module,
    string_pool: StringPool,
) -> LIRFunction:
    lir_func = LIRFunction(
        name=function.name,
        is_naked=function.attrs.naked,
        is_public=function.is_public,
        return_type=function.return_type,
    )
    entry_depths = _compute_entry_stack_depths(
        cfg,
        function=function,
        module=module,
        string_pool=string_pool,
    )
    for block in cfg.blocks:
        lir_block = _lower_block(
            block,
            function=function,
            module=module,
            string_pool=string_pool,
            entry_depth=entry_depths.get(block.id, 0),
        )
        lir_func.blocks.append(lir_block)
    return lir_func


class _CountingStack(list[VirtualRegister]):
    """Stack used to infer a block's net stack effect without real values."""

    def __init__(
        self,
        filler: VirtualRegister,
        depth: int = 1024,
        seeded: int = 0,
    ) -> None:
        super().__init__([filler] * depth)
        list.extend(self, [filler] * seeded)
        self.pushes = seeded
        self.pops = 0

    def append(self, item: VirtualRegister) -> None:
        self.pushes += 1
        super().append(item)

    def pop(self, index: SupportsIndex = -1) -> VirtualRegister:
        self.pops += 1
        return super().pop(index)


def _block_stack_delta(
    block: CFGBasicBlock[CFGNormalizedOperator],
    *,
    function: Function,
    module: Module,
    string_pool: StringPool,
) -> int:
    builder = LIRBuilder()
    wildcards = (
        sum(1 for parameter in function.parameters if parameter.name == "_")
        if block.id == 0
        else 0
    )
    stack = _CountingStack(builder.vreg(), seeded=wildcards)
    for ins in block.instructions:
        if ins.terminator is not None:
            continue
        _lower_operator(
            builder,
            stack,
            ins.op,
            function=function,
            module=module,
            string_pool=string_pool,
        )

    delta = stack.pushes - stack.pops
    if block.terminator is not None:
        match block.terminator.kind:
            case CFGTerminatorKind.JZ | CFGTerminatorKind.JNZ:
                delta -= 1
            case CFGTerminatorKind.RET:
                if function.return_type.size_in_bytes:
                    delta -= 1
            case CFGTerminatorKind.JMP | CFGTerminatorKind.FLT:
                pass
            case _:
                assert_never(block.terminator.kind)
    return delta


def _compute_entry_stack_depths(
    cfg: CFG[CFGNormalizedOperator],
    *,
    function: Function,
    module: Module,
    string_pool: StringPool,
) -> dict[int, int]:
    """Infer the operand stack depth at every block entry.

    Values may cross basic block boundaries (e.g a partially evaluated
    expression around a conditional). They are carried on the machine stack:
    the predecessor spills them, the successor reloads them.
    """
    deltas = {
        block.id: _block_stack_delta(
            block,
            function=function,
            module=module,
            string_pool=string_pool,
        )
        for block in cfg.blocks
    }

    entry_depths: dict[int, int] = {cfg.entry: 0}
    worklist = [cfg.entry]
    while worklist:
        block_id = worklist.pop()
        exit_depth = entry_depths[block_id] + deltas[block_id]
        for successor in cfg.blocks[block_id].successors:
            known = entry_depths.get(successor)
            if known is None:
                entry_depths[successor] = exit_depth
                worklist.append(successor)
            elif known != exit_depth:
                msg = (
                    f"Inconsistent stack depth at block {successor} of "
                    f"{function.name}: {known} != {exit_depth}"
                )
                raise InternalCompilerError(msg)
    return entry_depths


def _lower_block(
    block: CFGBasicBlock[CFGNormalizedOperator],
    *,
    function: Function,
    module: Module,
    string_pool: StringPool,
    entry_depth: int = 0,
) -> LIRBlock:
    stack: list[VirtualRegister] = []
    builder = LIRBuilder()

    # Reload values carried over from predecessors (top of stack first).
    stack.extend(builder.vreg() for _ in range(entry_depth))
    for index in range(entry_depth - 1, -1, -1):
        builder.pop(stack[index])

    if block.id == 0:
        # Wildcard parameters produce no LOAD_PARAM_ARGUMENT, the parser emits
        # STACK_DROP for them instead. Their incoming values are handled by the
        # prologue, so mirror them as virtual placeholders to keep the lowering
        # stack bookkeeping balanced.
        stack.extend(
            builder.vreg()
            for parameter in function.parameters
            if parameter.name == "_"
        )

    lir_block = LIRBlock(id=block.id, is_reachable=block.is_reachable)

    for ins in block.instructions:
        lir_block.labels.extend(ins.labels)
        if ins.terminator is not None:
            builder.emit(SourceLocation(location=ins.op.location))
            continue
        _lower_operator(
            builder,
            stack,
            ins.op,
            function=function,
            module=module,
            string_pool=string_pool,
        )

    if block.terminator is not None:
        term_builder = LIRBuilder()
        _lower_terminator(
            term_builder,
            stack,
            block.terminator,
            function_name=function.name,
            return_type=function.return_type,
        )
        assert len(term_builder.instrs) == 1
        lir_block.terminator = term_builder.instrs[0]
        if block.successors:
            _spill_stack_into_successors(builder, stack)
        else:
            # Nothing consumes values below the return value.
            stack.clear()
    elif not block.successors:
        # Fallthrough out of function: implicit RET.
        if function.return_type and stack:
            retval = stack.pop()
            lir_block.terminator = Ret(val=retval)
        else:
            lir_block.terminator = Ret()
        stack.clear()
    else:
        _spill_stack_into_successors(builder, stack)

    assert len(stack) == 0
    lir_block.instructions = builder.take_instrs()
    lir_block.successors = list(block.successors)
    lir_block.predecessors = list(block.predecessors)

    return lir_block


def _spill_stack_into_successors(
    builder: LIRBuilder,
    stack: list[VirtualRegister],
) -> None:
    """Spill live operand stack values for successor blocks and clear the stack.

    Values are pushed bottom-to-top; successors reload them top-to-bottom,
    reconstructing the very same virtual stack.
    """
    for value in stack:
        builder.emit(PushStack(src=value))
    stack.clear()


def _lower_operator(  # noqa: PLR0913
    b: LIRBuilder,
    stack: list[VirtualRegister],
    op: Operator,
    *,
    function: Function,
    module: Module,
    string_pool: StringPool,
) -> None:
    b.emit(SourceLocation(location=op.location))
    match op.type:
        case OperatorType.PUSH_INTEGER:
            assert isinstance(op.operand, int)
            v = b.vreg()
            b.mov_imm(v, op.operand)
            stack.append(v)
        case OperatorType.PUSH_FLOAT:
            assert isinstance(op.operand, float)
            v = b.vreg(RegisterClass.FP)
            b.mov_imm(v, float_to_bits(op.operand))
            stack.append(v)
        case OperatorType.STACK_DROP:
            assert stack
            stack.pop()
        case OperatorType.STACK_COPY:
            assert stack
            stack.append(stack[-1])
        case OperatorType.STACK_SWAP:
            assert len(stack) >= 2
            stack[-1], stack[-2] = stack[-2], stack[-1]
        case (
            OperatorType.CONDITIONAL_ELSE
            | OperatorType.CONDITIONAL_DO
            | OperatorType.CONDITIONAL_FOR
            | OperatorType.CONDITIONAL_IF
            | OperatorType.CONDITIONAL_WHILE
            | OperatorType.CONDITIONAL_END
            | OperatorType.FUNCTION_RETURN
        ):
            # Handled by CFG terminator, skipped here
            return
        case OperatorType.FUNCTION_CALL_FROM_STACK_POINTER:
            assert isinstance(op.operand, FunctionType)
            call_like = op.operand

            # Stack top-to-bottom: ptr, argN-1, ..., arg0
            ptr = stack.pop()
            n = len(call_like.parameters)
            args = [stack.pop() for _ in range(n)][::-1]
            retval = b.vreg() if call_like.return_type.size_in_bytes else None
            b.call_indirect(
                ptr,
                args=args,
                dst=retval,
                param_types=tuple(call_like.parameter_types),
                return_type=call_like.return_type,
            )
            if retval is not None:
                stack.append(retval)

        case OperatorType.PUSH_FUNCTION_POINTER:
            assert isinstance(op.operand, FunctionCallOperand)
            callee = module.resolve_function_dependency(
                op.operand.module,
                op.operand.get_name(),
            )
            assert callee

            label = mangle_hir_symbol_name(callee)

            v = b.vreg()
            b.mov_label_addr(v, label)
            stack.append(v)

        case (
            OperatorType.COMPARE_EQUALS
            | OperatorType.COMPARE_NOT_EQUALS
            | OperatorType.COMPARE_LESS
            | OperatorType.COMPARE_GREATER
            | OperatorType.COMPARE_LESS_EQUALS
            | OperatorType.COMPARE_GREATER_EQUALS
        ):
            b_v = stack.pop()
            a_v = stack.pop()
            dst = b.vreg(RegisterClass.GP, bits=64)
            _emit_cmp(b, op.type, dst, a_v, b_v)
            stack.append(dst)

        case OperatorType.STATIC_TYPE_CAST:
            _lower_typecast(b, stack, op)
        case OperatorType.SYSCALL:
            assert isinstance(op.operand, int)
            argc = op.operand
            # Stack top-to-bottom in HIR: number, argN-1, ..., arg0
            number = stack.pop()
            args = [stack.pop() for _ in range(argc)][
                ::-1
            ]  # reverse -> arg0, arg1, ...
            retval = b.vreg()
            b.syscall(number=number, args=args, dst=retval, arg_count=argc)
            stack.append(retval)
        case OperatorType.MEMORY_VARIABLE_READ:
            assert isinstance(op.tc_meta, Type)
            type = op.tc_meta  # noqa: A001

            size = type.size_in_bytes

            addr = stack.pop()
            if type.is_fp:
                dst = b.vreg(RegisterClass.FP, bits=32 if size == 4 else 64)
            else:
                dst = b.vreg(RegisterClass.GP, bits=64)

            b.load(dst, addr, size=size)
            stack.append(dst)

        case OperatorType.MEMORY_VARIABLE_WRITE:
            assert op.tc_meta
            assert isinstance(op.tc_meta, Type)

            size = op.tc_meta.size_in_bytes
            val = stack.pop()
            addr = stack.pop()
            b.store(addr, val, size=size)
        case OperatorType.PUSH_VARIABLE_ADDRESS:
            assert isinstance(op.operand, Variable)

            _push_variable_address(
                b,
                stack,
                op.operand,
                function=function,
            )

        case OperatorType.PUSH_VARIABLE_VALUE:
            assert isinstance(op.operand, Variable)
            _push_variable_address(
                b,
                stack,
                op.operand,
                function=function,
            )
            addr = stack.pop()
            size = _type_size(op.tc_meta)
            tc = op.tc_meta
            if getattr(tc, "is_fp", False):
                dst = b.vreg(RegisterClass.FP, bits=32 if size == 4 else 64)
            else:
                dst = b.vreg(RegisterClass.GP, bits=64)
            b.load(dst, addr, size=size)
            stack.append(dst)

        case (
            OperatorType.ARITHMETIC_PLUS
            | OperatorType.ARITHMETIC_MINUS
            | OperatorType.ARITHMETIC_MULTIPLY
            | OperatorType.ARITHMETIC_DIVIDE
            | OperatorType.ARITHMETIC_MODULUS
        ):
            b_v = stack.pop()
            a_v = stack.pop()
            if a_v.cls == RegisterClass.FP:
                dst = b.vreg(RegisterClass.FP, bits=a_v.bits)
            else:
                dst = b.vreg(RegisterClass.GP, bits=64)
            _emit_arith(b, op.type, dst, a_v, b_v)
            stack.append(dst)

        case OperatorType.LOGICAL_NOT:
            a_v = stack.pop()
            dst = b.vreg()
            b.not_(dst, a_v)
            stack.append(dst)
        case OperatorType.PUSH_STRING:
            assert isinstance(op.operand, str)
            string_raw = str(op.token.text[1:-1])
            label = string_pool.add(string_raw)
            v = b.vreg()
            b.mov_label_addr(v, label)
            stack.append(v)
        case (
            OperatorType.BITWISE_AND
            | OperatorType.BITWISE_OR
            | OperatorType.BITWISE_XOR
            | OperatorType.SHIFT_LEFT
            | OperatorType.SHIFT_RIGHT
            | OperatorType.LOGICAL_AND
            | OperatorType.LOGICAL_OR
        ):
            b_v = stack.pop()
            a_v = stack.pop()
            dst = b.vreg()
            _emit_binop(b, op.type, dst, a_v, b_v)
            stack.append(dst)
        case OperatorType.COMPILE_TIME_ERROR:
            # Handled in typechecker / parser
            msg = "Unfolded compile time error"
            raise InternalCompilerError(msg)
        case OperatorType.DEBUGGER_BREAKPOINT:
            b.breakpoint(imm=0xDEAD)
        case OperatorType.INLINE_RAW_ASM:
            assert isinstance(op.operand, str)
            for line in op.operand.splitlines():
                b.raw_asm(line)

        case OperatorType.STRUCT_FIELD_OFFSET:
            assert isinstance(op.operand, tuple)
            struct, field = op.operand
            field_offset = struct.get_field_offset(field)
            if field_offset:
                addr = stack.pop()
                off_v = b.vreg()
                b.mov_imm(off_v, field_offset)
                res = b.vreg()
                b.add(res, addr, off_v)
                stack.append(res)
        case OperatorType.LOAD_PARAM_ARGUMENT:
            assert isinstance(op.operand, Variable)
            # The function prologue already stored the parameter into its local
            # variable slot, so there is nothing left to load here.
            return
        case OperatorType.FUNCTION_CALL:
            _lower_call_operator(b, module, op, stack)
        case _:
            assert_never(op.type)


def _emit_arith(
    b: LIRBuilder,
    t: OperatorType,
    dst: VirtualRegister,
    a: VirtualRegister,
    c: VirtualRegister,
) -> None:
    mapping = {
        OperatorType.ARITHMETIC_PLUS: b.add,
        OperatorType.ARITHMETIC_MINUS: b.sub,
        OperatorType.ARITHMETIC_MULTIPLY: b.mul,
        OperatorType.ARITHMETIC_DIVIDE: b.div,
        OperatorType.ARITHMETIC_MODULUS: b.mod,
    }
    mapping[t](dst, a, c)


def _emit_binop(
    b: LIRBuilder,
    t: OperatorType,
    dst: VirtualRegister,
    a: VirtualRegister,
    c: VirtualRegister,
) -> None:
    mapping = {
        OperatorType.BITWISE_AND: b.and_,
        OperatorType.BITWISE_OR: b.or_,
        OperatorType.BITWISE_XOR: b.xor,
        OperatorType.SHIFT_LEFT: b.shl,
        OperatorType.SHIFT_RIGHT: b.shr,
        OperatorType.LOGICAL_AND: b.and_,
        OperatorType.LOGICAL_OR: b.or_,
    }
    mapping[t](dst, a, c)


def _type_size(tc_meta: object) -> int:
    if tc_meta is None:
        return 8
    size = getattr(tc_meta, "size_in_bytes", 8)
    return size if size > 0 else 8


def _push_variable_address(
    b: LIRBuilder,
    stack: list[VirtualRegister],
    variable: Variable[Type],
    *,
    function: Function,
) -> None:
    if variable.is_function_scope:
        if variable.storage_class != VariableStorageClass.STACK:
            raise NotImplementedError(...)
        offsets = build_local_variables_frame_offsets(function.variables)
        offset = offsets.offsets[variable.name]
        v = b.vreg()
        b.mov_frame_addr(v, offset)
        stack.append(v)
        return
    label = mangle_hir_symbol_name(variable)
    v = b.vreg()
    b.mov_label_addr(v, label)
    stack.append(v)


def _emit_cmp(
    b: LIRBuilder,
    t: OperatorType,
    dst: VirtualRegister,
    a: VirtualRegister,
    c: VirtualRegister,
) -> None:
    mapping = {
        OperatorType.COMPARE_EQUALS: b.cmp_eq,
        OperatorType.COMPARE_NOT_EQUALS: b.cmp_ne,
        OperatorType.COMPARE_LESS: b.cmp_lt,
        OperatorType.COMPARE_GREATER: b.cmp_gt,
        OperatorType.COMPARE_LESS_EQUALS: b.cmp_le,
        OperatorType.COMPARE_GREATER_EQUALS: b.cmp_ge,
    }
    mapping[t](dst, a, c)


def _lower_call_operator(
    b: LIRBuilder,
    module: Module,
    op: Operator,
    stack: list[VirtualRegister],
) -> None:
    assert isinstance(op.operand, FunctionCallOperand)
    f = module.resolve_function_dependency(
        op.operand.module,
        op.operand.get_name(),
    )
    assert f is not None, f"Cannot find function {op.operand.get_name()}"

    n = len(f.parameter_types)
    args = [stack.pop() for _ in range(n)][::-1]
    if f.return_type.size_in_bytes:
        cls = RegisterClass.FP if f.return_type.is_fp else RegisterClass.GP
        bits = 32 if f.return_type.size_in_bytes <= 4 else 64
        retval = b.vreg(cls, bits=bits)
    else:
        retval = None

    callee_name = mangle_hir_symbol_name(f)
    b.call(
        callee_name,
        args=args,
        dst=retval,
        param_types=tuple(f.parameter_types),
        return_type=f.return_type,
    )
    if retval is not None:
        stack.append(retval)


def _lower_typecast(b: LIRBuilder, stack: list[VirtualRegister], op: Operator) -> None:
    meta = op.tc_meta
    assert isinstance(meta, TypecastMeta)
    if meta.kind == TypecastMeta.Kind.REINTERPRET:
        return
    val = stack.pop()
    match meta.kind:
        case TypecastMeta.Kind.INT_TO_FLOAT:
            if isinstance(meta.b, F32Type):
                dst = b.vreg(RegisterClass.FP, bits=32)
                b.cast_int_to_f32(dst, val)
            else:
                dst = b.vreg(RegisterClass.FP, bits=64)
                b.cast_int_to_f64(dst, val)
        case TypecastMeta.Kind.FLOAT_TO_INT:
            dst = b.vreg(RegisterClass.GP, bits=64)
            if isinstance(meta.a, F32Type):
                b.cast_f32_to_int(dst, val)
            else:
                b.cast_f64_to_int(dst, val)
        case TypecastMeta.Kind.F32_TO_F64:
            dst = b.vreg(RegisterClass.FP, bits=64)
            b.cast_f32_to_f64(dst, val)
        case TypecastMeta.Kind.F64_TO_F32:
            dst = b.vreg(RegisterClass.FP, bits=32)
            b.cast_f64_to_f32(dst, val)
        case TypecastMeta.Kind.EXTEND:
            dst = b.vreg(RegisterClass.GP, bits=64)
            size = meta.a.size_in_bytes
            signed = not isinstance(meta.a, CharType)
            b.cast_extend(dst, val, size=size, signed=signed)
        case TypecastMeta.Kind.TRUNCATE:
            dst = b.vreg(RegisterClass.GP, bits=64)
            size = meta.b.size_in_bytes
            signed = not isinstance(meta.b, CharType)
            b.cast_truncate(dst, val, size=size, signed=signed)
        case TypecastMeta.Kind.NORMALIZE_BOOL:
            dst = b.vreg()
            b.cast_normalize_bool(dst, val)
        case _:
            assert_never(meta.kind)
    stack.append(dst)


def _lower_terminator(
    b: LIRBuilder,
    stack: list[VirtualRegister],
    term: CFGTerminator,
    *,
    function_name: str,
    return_type: Type,
) -> None:
    def _label_for_target(target: int) -> str:
        return CODEGEN_GOFRA_CONTEXT_LABEL % (function_name, target)

    match term.kind:
        case CFGTerminatorKind.FLT:
            b.nop()
        case CFGTerminatorKind.RET:
            if return_type.size_in_bytes:
                assert stack, "typechecker failure before codegen"
                retval = stack.pop()
                b.ret(retval=retval)
                return
            b.ret(retval=None)
        case CFGTerminatorKind.JMP:
            assert term.target is not None
            label = _label_for_target(term.target)
            b.jmp(label)
        case CFGTerminatorKind.JZ | CFGTerminatorKind.JNZ:
            assert term.target is not None
            cond = stack.pop()
            label = _label_for_target(term.target)
            if term.kind == CFGTerminatorKind.JZ:
                b.jz(cond, label)
            else:
                b.jnz(cond, label)
        case _:
            assert_never(term.kind)
