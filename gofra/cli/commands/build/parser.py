from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, assert_never, cast

from gofra.cli.commands.build.arguments import BuildArguments, BuildOutputFormat
from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.output import cli_fatal_abort
from libgofra.assembler import AssemblerConfig
from libgofra.config.model import CacheConfig, Config
from libgofra.config.profiles import (
    DEBUG_INFO_DISABLED,
    DEBUG_INFO_ENABLED,
    Profile,
)
from libgofra.config.resolve import resolve_config
from libgofra.features.flags import FeatureFlags
from libgofra.linker.config import LinkerConfig
from libgofra.linter.config import LintConfig
from libgofra.linter.diagnostics import LintLevel
from libgofra.linter.registry import get_default_registry
from libgofra.optimizer.config import OptLevel
from libgofra.preprocessor.include.distribution import (
    infer_distribution_library_paths,
)
from libgofra.targets import Target
from libgofra.targets.infer_host import infer_host_target
from libgofra.targets.target import resolve_target_triplet

if TYPE_CHECKING:
    from argparse import Namespace

    from libgofra.config.overrides import ConfigOverrides


OPTIMIZER_ARGUMENT_TO_FIELD: dict[str, str] = {
    "optimizer_do_dead_code_elimination": "do_dead_code_elimination",
    "optimizer_dead_code_elimination_max_iterations": "dead_code_elimination_max_iterations",
    "optimizer_do_function_inlining": "do_function_inlining",
    "optimizer_function_inlining_max_operators": "function_inlining_max_operators",
    "optimizer_function_inlining_max_iterations": "function_inlining_max_iterations",
}


def parse_cli_arguments(args: Namespace) -> BuildArguments:
    """Parse CLI arguments from argparse into custom DTO."""
    target = _process_target(args)
    source_filepath = _process_source_filepath(args)
    definitions = _process_definitions(args)
    include_paths = _process_include_paths(args)
    output_format = _process_output_format(args)
    output = _process_output_path(source_filepath, args, target, output_format)

    with cli_gofra_error_handler():
        features = _features_from_args(args)

    config = Config(
        target=target,
        assembler=_process_assembler_config(args),
        linker=_process_linker_config(args),
        cache=CacheConfig(build_cache_dir=Path(args.cache_dir)),
        features=features,
        linter=_process_lint_config(args),
    )
    config.build.entry_point = args.executable_entry_point
    if args.runtime_array_oob_checks is not None:
        config.runtime.oob_checks = bool(args.runtime_array_oob_checks)

    config = resolve_config(
        config,
        profile=_process_profile(args),
        level=_process_optimizer_level(args),
        overrides=(
            _optimizer_overrides(args),
            _codegen_overrides(args),
            _debug_info_overrides(debug_info=args.debug_info),
            _cfi_overrides(args),
        ),
    )
    # Aggressive DCE from the entry point only makes sense for executables.
    config.optimizer.dead_code_aggressive_from_entry_point = (
        output_format == BuildOutputFormat.EXECUTABLE
    )

    return BuildArguments(
        config=config,
        source_filepath=source_filepath,
        output_filepath=output,
        output_format=output_format,
        include_paths=include_paths,
        definitions=definitions,
        verbose=bool(args.verbose),
        show_commands=bool(args.show_commands),
        cli_debug_user_friendly_errors=bool(args.cli_debug_user_friendly_errors),
    )


def _process_profile(args: Namespace) -> Profile:
    if args.profile is None:
        return Profile.DEV
    return Profile(args.profile)


def _process_optimizer_level(args: Namespace) -> OptLevel | None:
    if args.optimizer_level is None:
        return None
    return OptLevel(args.optimizer_level)


def _optimizer_overrides(args: Namespace) -> ConfigOverrides:
    overrides = {
        field: getattr(args, argument)
        for argument, field in OPTIMIZER_ARGUMENT_TO_FIELD.items()
        if getattr(args, argument) is not None
    }
    if not overrides:
        return {}
    return {"optimizer": overrides}


def _codegen_overrides(args: Namespace) -> ConfigOverrides:
    overrides: dict[str, object] = {}
    if args.codegen_no_compiler_comments:
        overrides["no_compiler_comments"] = True
    if args.codegen_functions_alignment is not None:
        overrides["align_functions_bytes"] = args.codegen_functions_alignment
    if args.codegen_peephole_enabled is not None:
        overrides["peephole"] = {"enabled": args.codegen_peephole_enabled}
    if args.codegen_omit_unused_frame_pointers is not None:
        overrides["omit_unused_frame_pointers"] = (
            args.codegen_omit_unused_frame_pointers
        )
    if not overrides:
        return {}
    return {"codegen": overrides}


def _debug_info_overrides(*, debug_info: bool | None) -> ConfigOverrides:
    if debug_info is None:
        return {}
    return DEBUG_INFO_ENABLED if debug_info else DEBUG_INFO_DISABLED


def _cfi_overrides(args: Namespace) -> ConfigOverrides:
    if args.codegen_emit_cfi is None:
        return {}
    return {"codegen": {"emit_cfi": bool(args.codegen_emit_cfi)}}


def _process_linker_config(args: Namespace) -> LinkerConfig:
    linker_executable = _process_linker_executable(args)
    linker_libraries_search_paths = _process_linker_libraries_search_paths(args)

    return LinkerConfig(
        additional_flags=cast("list[str]", args.linker_additional_flags),
        libraries=cast("list[str]", args.linker_libraries),
        libraries_search_paths=linker_libraries_search_paths,
        driver=args.linker_driver,
        executable=linker_executable,
        resolve_libraries_with_pkgconfig=bool(
            args.linker_resolve_libraries_with_pkgconfig,
        ),
        entry_point=None,
    )


def _process_assembler_config(args: Namespace) -> AssemblerConfig:
    return AssemblerConfig(
        additional_flags=cast("list[str]", args.assembler_additional_flags),
        timeout=60.0,
        executable=None,
        driver=args.assembler_driver,
    )


def _process_linker_libraries_search_paths(args: Namespace) -> list[Path]:
    return [Path(f) for f in args.linker_libraries_search_paths]


def _features_from_args(args: Namespace) -> FeatureFlags:
    """Defaults, plus --feature, minus --no-feature. Raises FatalError on unknown names."""
    flags = FeatureFlags.from_names(args.features)
    if args.no_features:
        flags = flags.without_names(args.no_features)
    return flags


def _process_output_format(
    args: Namespace,
) -> BuildOutputFormat:
    """Validate and process output format as type safe value."""
    assert args.output_format in BuildOutputFormat, (
        f"{args.target} not in allowed formats"
    )

    return BuildOutputFormat(args.output_format)


def _process_linker_executable(args: Namespace) -> Path | None:
    executable = Path(args.linker_executable) if args.linker_executable else None
    if executable is not None and not executable.exists():
        return cli_fatal_abort("Specified linker executable does not exists!")
    return executable


def _process_target(args: Namespace) -> Target:
    """Process target arguments as only allowed triplets and auto inference if not specified."""
    if args.target:
        triplet = resolve_target_triplet(args.target)
        if triplet is None:
            return cli_fatal_abort(
                text=f"Unknown compilation target '{args.target}'",
            )
        args.target = triplet

        return Target.from_triplet(triplet)
    target = infer_host_target()
    if target is None:
        return cli_fatal_abort(
            text="Unable to infer compilation target due to no fallback for current operating system",
        )
    return target


def _process_lint_config(args: Namespace) -> LintConfig:
    """Process lint rule overrides requested by user via CLI."""
    known_rule_ids = {rule.id for rule in get_default_registry().all()}

    overrides: dict[str, LintLevel] = {}
    for rule_id in args.lint_allow:
        _validate_lint_rule(known_rule_ids, rule_id)
        overrides[rule_id] = LintLevel.ALLOW

    for rule_id in args.lint_warn:
        _validate_lint_rule(known_rule_ids, rule_id)
        overrides[rule_id] = LintLevel.WARN

    for rule_id in args.lint_deny:
        _validate_lint_rule(known_rule_ids, rule_id)
        # Deny wins over allow/warn when the same rule is requested both ways
        overrides[rule_id] = LintLevel.DENY

    return LintConfig(
        overrides=overrides,
        display_warnings=bool(args.display_lint_warnings),
    )


def _validate_lint_rule(known_rule_ids: set[str], rule_id: str) -> None:
    if rule_id in known_rule_ids:
        return None
    return cli_fatal_abort(
        text=(
            f"Unknown lint rule '{rule_id}'. "
            f"Available rules: {', '.join(sorted(known_rule_ids))}"
        ),
    )


def _process_definitions(args: Namespace) -> dict[str, str]:
    """Process CLI propagated definitions as raw macro source text that requires lexing / parsing."""
    user_definitions: dict[str, str] = {}

    raw_definitions = cast("list[str]", args.definitions)
    for cli_definition in raw_definitions:
        if "=" in cli_definition:
            name, value = cli_definition.split("=", maxsplit=1)
            user_definitions[name] = value

            continue
        user_definitions[cli_definition] = "1"

    return user_definitions


def _process_source_filepath(args: Namespace) -> Path:
    """Process input source files as paths and validate it."""
    path = Path(args.source_file)

    if not path.exists(follow_symlinks=True):
        return cli_fatal_abort(
            text="Input source file does not exists, aborting compilation as safe mechanism.",
        )

    return path


def _process_include_paths(args: Namespace) -> list[Path]:
    """Process user propagated include paths."""
    user_includes = [Path(include) for include in args.include]
    # Last one as we want additional include paths to override default distribution search
    include_paths = user_includes + infer_distribution_library_paths()

    if any(not p.exists(follow_symlinks=True) or not p.is_dir() for p in user_includes):
        return cli_fatal_abort(
            text="One of user include path is not exists or is not an directory, aborting compilation as safe mechanism.",
        )

    return include_paths


def _process_output_path(
    source_filepath: Path,
    args: Namespace,
    target: Target,
    output_format: BuildOutputFormat,
) -> Path:
    """Process output path with auto inference if not passed."""
    inferred_output_path = (
        Path(args.output)
        if args.output
        else _infer_output_filename(
            source_filepath,
            output_format=output_format,
            target=target,
        )
    )
    if inferred_output_path == source_filepath:
        return cli_fatal_abort(
            text="Inferred/specified output file path will rewrite existing input file, please specify another output path.",
        )
    return inferred_output_path


def _infer_output_filename(
    source_filepath: Path,
    output_format: BuildOutputFormat,
    target: Target,
) -> Path:
    """Try to infer filename for output from input source files."""
    suffix: str
    match output_format:
        case BuildOutputFormat.LIBRARY:
            is_dynamic = True
            suffix = [
                target.file_library_static_suffix,
                target.file_library_dynamic_suffix,
            ][is_dynamic]
        case BuildOutputFormat.OBJECT:
            suffix = target.file_object_suffix
        case BuildOutputFormat.ASSEMBLY:
            suffix = target.file_assembly_suffix
        case BuildOutputFormat.EXECUTABLE:
            suffix = target.file_executable_suffix
        case _:
            assert_never(output_format)

    if source_filepath.suffix == suffix:
        suffix = source_filepath.suffix + suffix
    return source_filepath.with_suffix(suffix)
