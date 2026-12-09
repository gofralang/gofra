import sys
from collections.abc import Generator
from contextlib import contextmanager
from subprocess import CalledProcessError
from typing import NoReturn

from gofra.cli.diagnostics.renderer import render_diagnostic_to_cli
from gofra.cli.output import cli_fatal_abort, cli_message
from libgofra.diagnostics import FatalError


@contextmanager
def cli_gofra_error_handler(
    *,
    debug_user_friendly_errors: bool = True,
) -> Generator[None, None, NoReturn]:
    """Wrap function to properly emit Gofra internal errors."""
    try:
        yield
    except FatalError as fatal:
        if not debug_user_friendly_errors:
            raise  # re-throw exception due to unfriendly flag set for debugging
        render_diagnostic_to_cli(fatal.diagnostic)
        return cli_fatal_abort("aborting due to 1 error")
    except CalledProcessError as pe:
        command = " ".join(pe.cmd)  # pyright: ignore[reportAny]
        cli_message(
            "ERROR",
            f"""Command process with cmd: {command} failed with exit code {pe.returncode}""",
        )
        # Propagate exit code from called process
        return sys.exit(pe.returncode)
    except KeyboardInterrupt:
        if debug_user_friendly_errors:
            print()
            cli_message("INFO", "Interrupted by user (Ctrl+C)!")
            return sys.exit(0)
        raise  # re-throw exception due to unfriendly flag set for debugging

    # This is unreachable but error wrapper must fail
    cli_fatal_abort("Bug in a CLI: error handler must has no-return")
