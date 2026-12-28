from argparse import SUPPRESS, ArgumentParser

from gofra.cli.commands import clean, lsp, run, targets, version
from gofra.cli.commands.benchmark import command as benchmark
from gofra.cli.commands.build import command as build
from gofra.cli.commands.devel import command as devel
from gofra.cli.commands.dump import dump
from gofra.cli.commands.fmt import command as fmt

COMMAND_GROUPS = {
    "Develop": ("build", "run"),
    "Tools": ("fmt", "targets", "clean", "lsp", "version"),
    "Internal": ("benchmark", "devel", "dump"),
}


class RootArgumentParser(ArgumentParser):
    def format_help(self) -> str:  # noqa: vulture
        subparsers = next(a for a in self._actions if a.dest == "command")
        helps = {a.dest: a.help for a in subparsers._choices_actions}  # noqa: SLF001  # pyright: ignore[reportAttributeAccessIssue]
        width = max(map(len, helps), default=0)

        lines = [self.description, "", f"Usage: {self.usage}"]
        for title, names in COMMAND_GROUPS.items():
            lines += ["", f"{title}:"]
            lines += [
                f"  {name:<{width}}  {helps[name]}"
                for name in names
                if name in helps and helps[name] != SUPPRESS
            ]

        lines += ["", "Options:", "  -h, --help  Show this help message"]
        lines += ["", f"Run '{self.prog} <COMMAND> --help' for command details."]
        return "\n".join(lines) + "\n"


def build_root_cli_parser(prog: str) -> ArgumentParser:
    """Get argument parser instance to parse incoming arguments."""
    core_parser = RootArgumentParser(
        usage=f"{prog} <COMMAND> [OPTIONS]",
        description="Compiler and tools for the Gofra programming language",
        epilog=None,
        parents=[],
        add_help=True,
        allow_abbrev=False,
        exit_on_error=True,
        prog=prog,
    )

    subparsers = core_parser.add_subparsers(
        dest="command",
        prog=prog,
        title="Commands",
        description="Available commands",
        help="Command to execute",
        required=True,
        parser_class=ArgumentParser,
    )

    version.build_parser(subparsers)
    dump.build_parser(subparsers)

    targets.build_parser(subparsers)

    run.build_parser(subparsers)
    build.build_parser(subparsers)

    benchmark.build_parser(subparsers)

    clean.build_parser(subparsers)
    lsp.build_parser(subparsers)
    fmt.build_parser(subparsers)

    devel.build_parser(subparsers)

    return core_parser
