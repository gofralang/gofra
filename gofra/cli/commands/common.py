from argparse import SUPPRESS, Action, ArgumentParser, Namespace
from collections.abc import Sequence
from typing import Any

from gofra.cli.commands.build.groups import (
    add_additional_group,
    add_cache_group,
    add_codegen_group,
    add_debug_group,
    add_features_group,
    add_linker_group,
    add_lint_group,
    add_logging_group,
    add_optimizer_group,
    add_output_group,
    add_preprocessor_group,
    add_profile_group,
    add_target_group,
    add_toolchain_debug_group,
)


class _HelpAllAction(Action):
    def __init__(
        self,
        option_strings: Sequence[str],
        dest: str,
        hidden: list[tuple[Action, str]],
        **kwargs: Any,  # noqa: ANN401
    ) -> None:
        super().__init__(option_strings, dest, nargs=0, default=SUPPRESS, **kwargs)
        self.hidden = hidden

    def __call__(
        self,
        parser: ArgumentParser,
        namespace: Namespace,  # noqa: ARG002
        values: str | Sequence[Any] | None,  # noqa: ARG002
        option_string: str | None = None,
    ) -> None:
        _ = option_string
        for action, text in self.hidden:
            action.help = text
        parser.print_help()
        parser.exit()


ADVANCED_OPTIONS = frozenset(
    {
        "-vv",
        "--no-lint",
        "--no-feature",
        "--entry-point",
        "--cache-dir",
        "--delete-cache",
        "--linker-arg",
        "--linker-flavor",
        "--linker",
        "--no-pkg-config",
        "-fdce",
        "-fno-dce",
        "--dce-max-iterations",
        "-finline-functions",
        "-fno-inline-functions",
        "--inline-functions-max-operators",
        "--inline-functions-max-iterations",
        "-fpeephole-isa-optimizer",
        "-fno-peephole-isa-optimizer",
        "-fomit-frame-pointer",
        "-fno-omit-frame-pointer",
        "--no-cfi",
        "--always-cfi",
        "--no-compiler-comments",
        "--no-align-functions",
        "--align-functions",
        "--assembler",
        "--assembler-driver",
        "--rt-bounds-checks",
        "-g0",
        "--no-debug-symbols",
    },
)


def add_common_compiler_groups(
    parser: ArgumentParser,
    *,
    add_emit_argument: bool,
) -> None:
    add_target_group(parser)
    add_output_group(parser, add_emit_argument=add_emit_argument)
    add_logging_group(parser)
    add_lint_group(parser)

    add_features_group(parser)

    add_debug_group(parser)
    add_preprocessor_group(parser)
    add_cache_group(parser)
    add_linker_group(parser)
    add_profile_group(parser)
    add_optimizer_group(parser)
    add_toolchain_debug_group(parser)
    add_codegen_group(parser)
    add_additional_group(parser)

    hidden = []
    for action in parser._actions:  # noqa: SLF001
        if ADVANCED_OPTIONS.intersection(action.option_strings):
            hidden.append((action, action.help))
            action.help = SUPPRESS

    parser.add_argument(
        "--help-all",
        action=_HelpAllAction,
        hidden=hidden,
        help="Show all options, including advanced",
    )
