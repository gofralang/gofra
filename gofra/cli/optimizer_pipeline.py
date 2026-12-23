from gofra.cli.commands.build.arguments import BuildArguments
from gofra.cli.output import cli_message
from libgofra.hir.module import Module
from libgofra.optimizer.pipeline import create_optimizer_pipeline


def cli_process_optimization_pipeline(
    module: Module,
    args: BuildArguments,
) -> None:
    """Apply optimization pipeline for program according to CLI arguments."""
    pipeline = create_optimizer_pipeline(args.config.optimizer)
    for optimizer_pass, optimizer_pass_name in pipeline:
        cli_message(
            level="INFO",
            text=f"Applying optimizer '{optimizer_pass_name}' pass",
            verbose=args.verbose,
        )
        optimizer_pass(module)
