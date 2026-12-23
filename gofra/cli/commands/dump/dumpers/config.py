from __future__ import annotations

import sys
from typing import TYPE_CHECKING, NoReturn

from libgofra.config.model import config_to_json_preview

if TYPE_CHECKING:
    from gofra.cli.commands.build.arguments import BuildArguments


def cli_dump_config(args: BuildArguments) -> NoReturn:
    """Dump the resolved compiler configuration as JSON."""
    print(config_to_json_preview(args.config))
    return sys.exit(0)
