import sys
from collections.abc import Generator
from contextlib import contextmanager
from subprocess import CalledProcessError

from gofra.cli.diagnostics.renderer import render_diagnostic_to_cli
from gofra.cli.output import cli_fatal_abort, cli_message
from libgofra.diagnostics import FatalError


@contextmanager
def cli_gofra_error_handler() -> Generator[None, None, None]:
    """Wrap function to properly emit Gofra internal errors."""
    try:
        yield
    except FatalError as fatal:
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
        cli_message("INFO", "Interrupted by user (Ctrl+C)!")
        return sys.exit(0)
