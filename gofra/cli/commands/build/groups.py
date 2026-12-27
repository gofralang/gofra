import argparse
from argparse import ArgumentParser

from libgofra.config.profiles import Profile
from libgofra.optimizer.config import OptLevel
from libgofra.targets.target import get_target_choices


def add_logging_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with debug options into given parser."""
    group = parser.add_argument_group("Logging")

    group.add_argument(
        "--verbose",
        "-v",
        required=False,
        action="store_true",
        help="If passed will enable INFO level logs from compiler.",
    )

    group.add_argument(
        "-vv",
        "-###",
        required=False,
        dest="show_commands",
        action="store_true",
        help="If passed will display commands that compiler performed if any.",
    )


def add_features_group(parser: argparse.ArgumentParser) -> None:
    group = parser.add_argument_group("Feature flags")
    group.add_argument(
        "--feature",
        "-F",
        action="append",
        default=[],
        metavar="NAME",
        dest="features",
        help="enable an experimental feature",
    )
    group.add_argument(
        "--no-feature",
        action="append",
        default=[],
        metavar="NAME",
        dest="no_features",
        help="disable a feature that is enabled by default (repeatable)",
    )


def add_lint_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with lint options into given parser."""
    group = parser.add_argument_group(title="Lint")

    group.add_argument(
        "--no-lint",
        "--no-lint-warnings",
        dest="display_lint_warnings",
        action="store_false",
        default=True,
        required=False,
        help="If passed, will hide linter warnings (e.g unused functions and etc)",
    )

    group.add_argument(
        "--allow",
        dest="lint_allow",
        action="append",
        default=[],
        required=False,
        metavar="<RULE>",
        help="Disable given lint rule by its id (may be passed multiple times)",
    )

    group.add_argument(
        "--warn",
        dest="lint_warn",
        action="append",
        default=[],
        required=False,
        metavar="<RULE>",
        help=(
            "Treat given lint rule as a warning (may be passed multiple times); "
            "enables rules that are disabled by default"
        ),
    )

    group.add_argument(
        "--deny",
        dest="lint_deny",
        action="append",
        default=[],
        required=False,
        metavar="<RULE>",
        help="Treat given lint rule as an error, aborting the compilation (may be passed multiple times)",
    )


def add_debug_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with debug options into given parser."""
    group = parser.add_argument_group("Debug")

    group.add_argument(
        "-g",
        "--debug-symbols",
        dest="debug_info",
        required=False,
        action="store_const",
        const=True,
        default=None,
        help="If passed will provide debug symbols into final target output (overrides profile).",
    )
    group.add_argument(
        "-g0",
        "--no-debug-symbols",
        dest="debug_info",
        required=False,
        action="store_const",
        const=False,
        help="If passed will disable debug information even if profile enables it.",
    )


def add_profile_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with build profile options."""
    group = parser.add_argument_group("Profile")

    group.add_argument(
        "--profile",
        choices=[profile.value for profile in Profile],
        metavar="NAME",
        default=None,
        help="Build profile: dev (default), debug, release",
    )
    group.add_argument(
        "--release",
        dest="profile",
        action="store_const",
        const=Profile.RELEASE.value,
        help="Shortcut for '--profile release'",
    )


def add_additional_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with extra options that does not hits any existent group into given parser."""
    group = parser.add_argument_group("Additional")
    group.add_argument(
        "--assembler",
        "-Af",
        required=False,
        help="Additional flags passed to assembler (`as`)",
        dest="assembler_additional_flags",
        action="append",
        default=[],
        metavar="ASM",
    )
    group.add_argument(
        "--assembler-driver",
        required=False,
        help="Assembler driver to use (default to 'auto')",
        dest="assembler_driver",
        choices=("auto", "wabt", "clang", "llvm-mc"),
        default="auto",
    )
    group.add_argument(
        "--rt-bounds-checks",
        "--oob-checks",
        action="store_const",
        const=True,
        default=None,
        dest="runtime_array_oob_checks",
        required=False,
        help="If passed, will enable injecting Out-Of-Bounds (OOB) checks into runtime when accessing arrays(!), WIP feature that must be treated as feature flag",
    )


def add_toolchain_debug_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with internal toolchain debug options into given parser."""
    parser.add_argument(
        "--debug-unwrap-errors",
        dest="cli_debug_user_friendly_errors",
        action="store_false",
        default=True,
        help=argparse.SUPPRESS,
    )


def add_codegen_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with internal toolchain debug options into given parser."""
    group = parser.add_argument_group("Codegen")

    cfi_group = group.add_mutually_exclusive_group()
    cfi_group.add_argument(
        "--no-cfi",
        action="store_false",
        dest="codegen_emit_cfi",
        help="Disable CFI generation (default: while debug symbols)",
    )
    cfi_group.add_argument(
        "--always-cfi",
        action="store_true",
        dest="codegen_emit_cfi",
        help="Always enable CFI generation (default: while debug symbols)",
    )
    cfi_group.set_defaults(codegen_emit_cfi=None)

    group.add_argument(
        "--no-compiler-comments",
        required=False,
        action="store_true",
        default=False,
        dest="codegen_no_compiler_comments",
        help="Prohibit compiler to left any comment inside assembly code (default: false)",
    )

    alignment_group = group.add_mutually_exclusive_group()
    alignment_group.add_argument(
        "--no-align-functions",
        required=False,
        action="store_const",
        const=0,
        dest="codegen_functions_alignment",
        help="Disable function alignment by codegen",
    )
    alignment_group.add_argument(
        "--align-functions",
        required=False,
        type=int,
        dest="codegen_functions_alignment",
        help="Specify alignment of functions in native assembly in bytes (defaults to target specific)",
    )
    alignment_group.set_defaults(codegen_functions_alignment=None)


def add_target_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with target options into given parser."""
    group = parser.add_argument_group("Target")
    group.add_argument(
        "--target",
        metavar="TRIPLE",
        help="Target triple (default: host), see `gofra targets`",
        choices=get_target_choices(),
    )


def add_output_group(parser: ArgumentParser, *, add_emit_argument: bool) -> None:
    """Construct and inject argument group with output options into given parser."""
    group = parser.add_argument_group("Output")
    group.add_argument(
        "--output",
        "-o",
        metavar="PATH",
        type=str,
        required=False,
        help="Output file path (default: infer from input file path)",
    )

    if add_emit_argument:
        group.add_argument(
            "--emit",
            type=str,
            required=False,
            metavar="KIND",
            dest="output_format",
            help="executable (default), object, library, assembly",
            default="executable",
            choices=["object", "executable", "library", "assembly"],
        )
    else:
        parser.set_defaults(output_format="executable")

    group.add_argument(
        "--entry-point",
        type=str,
        metavar="FUNC_NAME",
        required=False,
        dest="executable_entry_point",
        help="Entry point function (default: %(default)s)",
        default="main",
    )


def add_preprocessor_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with preprocessor options into given parser."""
    group = parser.add_argument_group(title="Preprocessor")
    group.add_argument(
        "-I",
        "--include",
        metavar="DIR",
        help="Add include directory",
        action="append",
        default=[],
    )
    group.add_argument(
        "-D",
        "--define",
        dest="definitions",
        action="append",
        default=[],
        metavar="NAME[=VALUE]",
        help="Define a macro (default value: 1)",
    )


def add_cache_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with cache options into given parser."""
    group = parser.add_argument_group(title="Cache")

    group.add_argument(
        "--cache-dir",
        default="./.build",
        metavar="DIR",
        help="Cache directory (default: %(default)s)",
    )


def add_linker_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with linker options into given parser."""
    group = parser.add_argument_group(title="Linker")

    group.add_argument(
        "--library",
        "-l",
        dest="linker_libraries",
        help="Link with a library",
        action="append",
        default=[],
        metavar="NAME",
    )

    group.add_argument(
        "-L",
        "--library-path",
        metavar="DIR",
        help="Add library search paths",
        dest="linker_libraries_search_paths",
        action="append",
        default=[],
    )

    group.add_argument(
        "--linker-arg",
        dest="linker_additional_flags",
        required=False,
        help="Pass argument to the linker",
        action="append",
        metavar="ARG",
        default=[],
    )

    group.add_argument(
        "--linker-flavor",
        type=str,
        required=False,
        default="auto",
        dest="linker_driver",
        help="Linker driver to use (e.g linker)",
        choices=["auto", "gnu-ld", "apple-ld"],
    )

    group.add_argument(
        "--linker",
        type=str,
        required=False,
        default=None,
        metavar="PATH",
        dest="linker_executable",
        help="Linker backend executable path to use",
    )
    group.add_argument(
        "--no-pkg-config",
        dest="linker_resolve_libraries_with_pkgconfig",
        default=True,
        action="store_false",
        help="Disable usage of `pkg-config` to resolve linker search paths if possible",
    )


def add_optimizer_group(parser: ArgumentParser) -> None:
    """Construct and inject argument group with optimizer options into given parser."""
    group = parser.add_argument_group(title="Optimizations")

    ###
    # Optimization level.
    ###
    group.add_argument(
        "-O",
        dest="optimizer_level",
        choices=[level.value for level in OptLevel],
        metavar="LEVEL",
        default=None,
        help="Optimization level: none, general, all (default: from profile). Overrides profile defaults.",
    )

    ###
    # DCE (dead-code-elimination).
    ###
    group_dce = group.add_mutually_exclusive_group(required=False)
    group_dce.add_argument(
        "-fdce",
        dest="optimizer_do_dead_code_elimination",
        action="store_const",
        const=True,
        help="[Enabled at -O general and above] Force enable DCE (dead-code-elimination) optimization. Removes unused functions (no calls to them inside final program), except explicit 'public' ones.",
    )
    group_dce.add_argument(
        "-fno-dce",
        action="store_const",
        const=False,
        dest="optimizer_do_dead_code_elimination",
        help="[Enabled at -O general and above] Force disable DCE (dead-code-elimination) optimization, see '-fdce' flag for more information.",
    )
    group_dce.add_argument(
        "--dce-max-iterations",
        metavar="<N>",
        type=int,
        dest="optimizer_dead_code_elimination_max_iterations",
        help="Max iterations limit for DCE optimization. Low limit may result into not all functions are being removed due to their reference to each in cascade.",
    )

    ###
    # Function inlining
    ###
    group_inline = group.add_mutually_exclusive_group()
    group_inline.add_argument(
        "-finline-functions",
        dest="optimizer_do_function_inlining",
        action="store_const",
        const=True,
        help="[Enabled at -O general and above] Force enable function inlining optimization. Marks small functions as 'inline' (size is controlled with '--inline-functions-threshold') to reduce function overhead.",
    )
    group_inline.add_argument(
        "-fno-inline-functions",
        action="store_const",
        const=False,
        dest="optimizer_do_function_inlining",
        help="[Enabled at -O general and above] Force disable function inlining optimization, see '-finline-functions' flag for more information.",
    )
    group_inline.add_argument(
        "--inline-functions-max-operators",
        metavar="<N>",
        type=int,
        dest="optimizer_function_inlining_max_operators",
        help="Max size of an function to be inlined with function inlining optimization in operators",
    )
    group_inline.add_argument(
        "--inline-functions-max-iterations",
        metavar="<N>",
        type=int,
        dest="optimizer_function_inlining_max_iterations",
        help="Max iterations for function inlining to search for new inlined function usage in other functions. Low limit will result into unknown function call at assembler stage. This may slightly increase final binary size",
    )

    group_peephole_isa = group.add_mutually_exclusive_group()
    group_peephole_isa.add_argument(
        "-fpeephole-isa-optimizer",
        dest="codegen_peephole_enabled",
        action="store_const",
        const=True,
        help="[Enabled at -O general and above] Apply codegen peephole ISA optimizer pass (optimize machine instruction with known patterns)",
    )
    group_peephole_isa.add_argument(
        "-fno-peephole-isa-optimizer",
        action="store_const",
        const=False,
        dest="codegen_peephole_enabled",
    )

    group_omit_frame_pointer = group.add_mutually_exclusive_group()
    group_omit_frame_pointer.add_argument(
        "-fomit-frame-pointer",
        dest="codegen_omit_unused_frame_pointers",
        action="store_const",
        const=True,
        help="[Enabled at -O general and above] If function does not requires local frame - omit it if possible.",
    )
    group_omit_frame_pointer.add_argument(
        "-fno-omit-frame-pointer",
        action="store_const",
        const=False,
        dest="codegen_omit_unused_frame_pointers",
        help="[Enabled at -O general and above] Force omit setup of local frame if function does not uses it.",
    )
