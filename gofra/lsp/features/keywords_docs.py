"""Human readable descriptions of the language keywords (shown by hover and completion)."""

from __future__ import annotations

from typing import Final

KEYWORD_DOCS: Final[dict[str, str]] = {
    "func": (
        "Defines a function.\n\n"
        "```gofra\nfunc int add[int a, int b]\n    a b + return\nend\n```"
    ),
    "pub": "Makes a function visible to other modules (public visibility).",
    "inline": "Function body is expanded at the call site instead of being called.",
    "extern": "Declares a function implemented elsewhere (e.g. C FFI). Has no body.",
    "no_return": "Marks a function that never returns (e.g. `exit`).",
    "naked": "Function without prologue/epilogue; body must be only `inline_raw_asm`.",
    "call": "Calls a function (or a function-typed variable): `1 2 call add`.",
    "return": "Returns from the current function. Return value is taken from the stack.",
    "var": "Declares a variable: `var x int = 0;`.",
    "const": "Declares a constant. Requires an initializer.",
    "struct": "Defines a structure. Attributes: `packed`, `reorder`.",
    "union": "Defines a union (all members share the same memory).",
    "enum": "Defines an enum backed by `i64`. Access variants as `Enum.VARIANT`.",
    "type": "Declares a type alias (may be generic): `type CStr *char[]`.",
    "if": "Executes the block if the top of the stack is `true`. Supports `else`.",
    "while": "`while <condition> do ... end` loop.",
    "for": "`for i in 0..n do ... end` or `for x in array do ... end` loop.",
    "sizeof": "Pushes the size in bytes of a type or variable.",
    "align_of": "Pushes the alignment in bytes of a type.",
    "offset_of": "Pushes the byte offset of a structure field: `offset_of Foo field`.",
    "typecast": "Reinterprets/converts the top of the stack to a type: `typecast int`.",
    "pointer_of_proc": "Pushes a pointer to a function.",
    "lambda": "Defines an anonymous function inside a function body (no captures).",
    "inline_raw_asm": "Emits a raw assembly string into the output.",
    "compile_error": "Raises a compile error with a message if this code is reachable.",
    "copy": "Duplicates the top stack value.",
    "drop": "Removes the top stack value.",
    "swap": "Swaps the two top stack values.",
    "true": "Boolean `true`.",
    "false": "Boolean `false`.",
    "breakpoint": "Emits a debugger breakpoint instruction.",
}
