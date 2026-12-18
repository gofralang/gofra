from dataclasses import dataclass, field


@dataclass
class CodegenConfig:
    """Configuration for codegen.

    Low-level configuration specifies how to generate code by codegen
    (Do not mismatch with something like general parameters, they are forced by compiler)
    """

    # Disables emitting of any comments from compiler
    no_compiler_comments: bool = field(default=False)

    # Enables emitting CFI (Call Frame Information)
    # Suitable for x86, ARM architectures
    # allows unwinding, additional debug information
    dwarf_emit_cfi: bool = field(default=False)

    # Emit DWARF location directives and DIEs (debug information)
    dwarf_emit_locations: bool = field(default=False)
    dwarf_emit_dies: bool = field(default=False)

    # Align functions with that amount bytes
    # <= 1 means no alignment
    # None: use target default
    align_functions_bytes: int | None = field(default=None)

    # If module specifies an entry point ref
    # define system one with this name
    system_entry_point_name: str = field(default="_start")

    # If specified, and function does not require proper frame (e.g is leaf) - omit setup
    # False means even if frame pointer is unused - do setup
    omit_unused_frame_pointers: bool = field(default=False)

    # Perform WIP ISA optimizer on machine code
    # currently only works on AARCH64
    peephole_isa_optimizer: bool = field(default=False)

    # If true, by default will write to .tmp file
    # and swap after codegen has been finished
    temporary_file_swap: bool = field(default=True)

    # If true, will perform CFG validation
    # useless for optimizations / but ensures that each CFG blocks are valid ones
    cfg_validate_errors: bool = field(default=True)

    # If true, marks unreachable blocks as unreachable,
    # therefore, skipping emitting them
    cfg_reachability_analysis: bool = field(default=False)

    # Use new LIR layer if possible
    use_lir: bool = field(default=True)
