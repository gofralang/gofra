from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

from gofra.cli.output import cli_fatal_abort
from libgofra.diagnostics.fatal import FatalError
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.hir.function import Function
from libgofra.hir.operator import FunctionCallOperand, Operator, OperatorType
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import TokenLocation
from libgofra.preprocessor.macros.registry import registry_from_raw_definitions

from ._optimization_pipeline import cli_process_optimization_pipeline

if TYPE_CHECKING:
    from gofra.cli.commands.build.arguments import BuildArguments
    from libgofra.hir.module import Module

FULL_DEPENDENCY_GRAPH_HIR = True
DISPLAY_FUNCTION_BODY = True


def cli_perform_hir_goal(args: BuildArguments) -> NoReturn:
    """Perform HIR display only goal that emits HIR operators into stdout."""
    assert args.hir, "Cannot perform HIR goal with no HIR flag set!"

    if args.output_file_is_specified:
        return cli_fatal_abort(
            text="Output file has no effect for HIR only goal, please pipe output via posix pipe (`>`) into desired file!",
        )

    macros_registry = registry_from_raw_definitions(
        location=TokenLocation.cli(),
        definitions=args.definitions,
    ).inject_propagated_defaults(target=args.target)

    module, diagnostics = load_module_graph(
        args.source_filepath,
        args.include_paths,
        macros=macros_registry,
        config=args.to_config(),
    )
    if diagnostics.has_errors:
        raise FatalError(diagnostics.errors[0])

    cli_process_optimization_pipeline(module, args)
    if FULL_DEPENDENCY_GRAPH_HIR:
        for dep in module.visit_dependencies(include_self=True, _flatten=True):
            _emit_hir_into_stdout(dep)
    else:
        _emit_hir_into_stdout(module)
    return sys.exit(0)


def display_relative(path: Path | str) -> str:
    """Display path relative to cwd if possible, else absolute."""
    path = Path(path).resolve()
    cwd = Path.cwd()

    try:
        return str(path.relative_to(cwd))
    except ValueError:
        return str(path)


def _emit_hir_into_stdout(module: Module) -> None:
    """Display IR via stdout."""
    print("HIR module:", display_relative(module.path))
    print(
        "Flat dependency graph:",
        ", ".join(
            str(display_relative(p))
            for p in module.flatten_dependencies_paths(include_self=False)
        )
        if module.dependencies
        else "none",
    )
    if not DISPLAY_FUNCTION_BODY:
        return
    for function in module.functions.values():
        _emit_ir_function_signature(function)
        context_block_shift = 0
        for operator in function.operators:
            if operator.type in (
                OperatorType.CONDITIONAL_DO,
                OperatorType.CONDITIONAL_END,
            ):
                context_block_shift -= 1
            _emit_ir_operator(
                operator,
                context_block_shift=context_block_shift,
                owner=function,
            )
            if operator.type in (
                OperatorType.CONDITIONAL_DO,
                OperatorType.CONDITIONAL_IF,
                OperatorType.CONDITIONAL_WHILE,
                OperatorType.CONDITIONAL_FOR,
            ):
                context_block_shift += 1
            if operator.type == OperatorType.CONDITIONAL_ELSE:
                context_block_shift += 1


def _emit_ir_operator(
    operator: Operator,
    context_block_shift: int,
    owner: Function,
) -> None:
    shift = " " * (context_block_shift + 3)
    match operator.type:
        case OperatorType.PUSH_INTEGER:
            return print(f"{shift}PUSH {operator.operand}")
        case (
            OperatorType.CONDITIONAL_WHILE
            | OperatorType.CONDITIONAL_IF
            | OperatorType.CONDITIONAL_FOR
        ):
            return print(f"{shift}{operator.type.name}" + "{")
        case OperatorType.CONDITIONAL_ELSE:
            return print(f"{shift}" + "}" + f"{operator.type.name}" + "{")
        case OperatorType.CONDITIONAL_DO:
            return print(f"{shift}" + "}" + f"{operator.type.name}" + "{")
        case OperatorType.CONDITIONAL_END:
            return print(f"{shift}" + "}")
        case OperatorType.FUNCTION_CALL:
            if isinstance(operator.operand, FunctionCallOperand):
                mod = operator.operand.module or ""
                func = operator.operand.get_name()
                return print(f"{shift}{mod}.{func}()")
            return print(f"{shift}{operator.operand}()")
        case OperatorType.PUSH_VARIABLE_VALUE | OperatorType.PUSH_VARIABLE_ADDRESS:
            assert isinstance(operator.operand, Variable)
            return print(f"{shift}{operator.type.name}<{operator.operand.name}>")

        case OperatorType.PUSH_FUNCTION_POINTER:
            if isinstance(operator.operand, FunctionCallOperand):
                mod = operator.operand.module or ""
                func = operator.operand.get_name()
                print(f"{shift}&proc-of {mod}.{func}()", end="")
                if isinstance(operator.operand.func, Function):
                    ptr_of = operator.operand.func
                    if ptr_of.outer_function == owner:
                        print(" [own_enclosure]", end="")
                return print()
            return print(f"{shift}&proc-of {operator.operand}()")
        case _:
            if operator.operand:
                return print(f"{shift}{operator.type.name}<{operator.operand}>")
            return print(f"{shift}{operator.type.name}")


def _emit_ir_function_signature(function: Function) -> None:
    if function.attrs.external:
        print(f"[External func '{function.name}'", end=" ")
        print(f"({function.parameters} -> {function.return_type})")
        return
    print(f"[Func '{function.name}", end="")
    print(f"({', '.join(map(str, function.parameters))}", end="")
    print(f") -> {function.return_type}'", end=" ")
    print(f"(public={function.is_public})]", end=" ")
    print(f"({len(function.variables)} locals)", end=" ")
    if function.attrs.leaf:
        print("[A.L]", end="")
    if function.outer_function:
        print("[A.OF]", end="")
    print("", function.defined_at)
