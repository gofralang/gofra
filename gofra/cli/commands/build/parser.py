from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Literal, assert_never, cast

from gofra.cli.commands.build.arguments import BuildArguments, BuildOutputFormat
from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.output import cli_fatal_abort
from libgofra.assembler import AssemblerConfig
from libgofra.codegen.config import CodegenConfig
from libgofra.features.flags import FeatureFlags
from libgofra.linker.profile import LinkerProfile
from libgofra.linter.config import LintConfig
from libgofra.linter.diagnostics import LintLevel
from libgofra.linter.registry import get_default_registry
from libgofra.optimizer.config import (
    OptimizerConfig,
    build_default_optimizer_config_from_level,
    merge_into_optimizer_config,
)
from libgofra.preprocessor.include.distribution import (
    infer_distribution_library_paths,
)
from libgofra.targets import Target
from libgofra.targets.infer_host import infer_host_target
from libgofra.targets.target import resolve_target_triplet

if TYPE_CHECKING:
    from argparse import Namespace


def parse_cli_arguments(args: Namespace) -> BuildArguments:
    """Parse CLI arguments from argparse into custom DTO."""
    _validate_mutually_exclusive_goals(args)
    target = _process_target(args)
    source_filepath = _process_source_filepath(args)
    definitions = _process_definitions(args)
    include_paths = _process_include_paths(args)
    output = _process_output_path(source_filepath, args, target)
    linker_profile = _process_linker_profile(args)
    linker_libraries_search_paths = _process_linker_libraries_search_paths(args)
    linker_executable = _process_linker_executable(args)
    linker_backend = _process_linker_backend(args)
    output_format = _process_output_format(args)

    optimizer = _process_optimizer_config(args, output_format)
    codegen_config = _process_codegen_config(args, optimizer)
    lint_config = _process_lint_config(args)

    assembler = _process_assembler_config(args)
    with cli_gofra_error_handler():
        # TODO(@kirillzhosul): remove from there an handler
        features = _features_from_args(args)

    return BuildArguments(
        # Goals.
        hir=bool(args.hir),
        preprocess_only=bool(args.preprocess_only),
        # Rest of these are mostly goal-specific
        delete_build_cache=bool(args.delete_cache),
        debug_symbols=bool(args.debug_symbols),
        verbose=bool(args.verbose),
        show_commands=bool(args.show_commands),
        source_filepath=source_filepath,
        output_filepath=output,
        output_file_is_specified=bool(args.output),
        output_format=output_format,
        build_cache_dir=Path(args.cache_dir),
        target=target,
        definitions=definitions,
        include_paths=include_paths,
        features=features,
        linker_profile=linker_profile,
        optimizer=optimizer,
        linker_executable=linker_executable,
        linker_libraries=cast("list[str]", args.linker_libraries),
        linker_backend=linker_backend,
        linker_additional_flags=cast("list[str]", args.linker_additional_flags),
        linker_libraries_search_paths=linker_libraries_search_paths,
        linker_resolve_libraries_with_pkgconfig=bool(
            args.linker_resolve_libraries_with_pkgconfig,
        ),
        cli_debug_user_friendly_errors=bool(args.cli_debug_user_friendly_errors),
        lint_config=lint_config,
        codegen_config=codegen_config,
        runtime_array_oob_checks=bool(args.runtime_array_oob_checks),
        call_graph_only=bool(args.call_graph_only),
        executable_entry_point=args.executable_entry_point,
        assembler=assembler,
    )


def _process_assembler_config(args: Namespace) -> AssemblerConfig:
    return AssemblerConfig(
        debug_symbols=bool(args.debug_symbols),
        additional_flags=cast("list[str]", args.assembler_additional_flags),
        timeout=60.0,
        executable=None,
        driver=args.assembler_driver,
    )


def _process_linker_profile(args: Namespace) -> LinkerProfile:
    """Process linker profile into suitable enum."""
    return (
        LinkerProfile.DEBUG
        if args.linker_profile == "debug"
        else LinkerProfile.PRODUCTION
    )


def _process_linker_libraries_search_paths(args: Namespace) -> list[Path]:
    return [Path(f) for f in args.linker_libraries_search_paths]


def _process_linker_backend(
    args: Namespace,
) -> Literal["gnu-ld", "apple-ld"] | None:
    """Validate and process linker backend as type safe value."""
    assert args.linker_backend in ("gnu-ld", "apple-ld", None)
    args.linker_backend = args.linker_backend

    return args.linker_backend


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


def _validate_mutually_exclusive_goals(args: Namespace) -> None:
    """Validate that goal flags is not present as mutually exclusive."""
    if sum([args.preprocess_only, args.hir]) in (0, 1):
        return None

    return cli_fatal_abort("Goal flags is mutually exclusive!")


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

    for rule_id in args.lint_deny:
        _validate_lint_rule(known_rule_ids, rule_id)
        # Deny wins over allow when the same rule is requested both ways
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


def _process_optimizer_config(
    args: Namespace,
    output_format: BuildOutputFormat,
) -> OptimizerConfig:
    """Process whole configuration of optimizer from CLI into config."""
    config = build_default_optimizer_config_from_level(level=args.optimizer_level)
    config = merge_into_optimizer_config(config, args, prefix="optimizer")
    config.dead_code_aggressive_from_entry_point = (
        output_format == BuildOutputFormat.EXECUTABLE
    )
    return config


def _process_codegen_config(
    args: Namespace,
    optimizer: OptimizerConfig,
) -> CodegenConfig:
    debug_symbols = bool(args.debug_symbols)
    codegen_emit_dwarf_cfi = (
        debug_symbols
        if args.codegen_emit_dwarf_cfi is None
        else bool(args.codegen_emit_dwarf_cfi)
    )

    return CodegenConfig(
        no_compiler_comments=bool(args.codegen_no_compiler_comments),
        dwarf_emit_cfi=codegen_emit_dwarf_cfi,
        dwarf_emit_dies=debug_symbols,
        dwarf_emit_locations=debug_symbols,
        align_functions_bytes=args.codegen_functions_alignment,
        omit_unused_frame_pointers=optimizer.codegen_omit_unused_frame_pointer,
        peephole_isa_optimizer=optimizer.codegen_peephole_isa_optimizer,
    )


def _process_output_path(
    source_filepath: Path,
    args: Namespace,
    target: Target,
) -> Path:
    """Process output path with auto inference if not passed."""
    inferred_output_path = (
        Path(args.output)
        if args.output
        else _infer_output_filename(
            source_filepath,
            output_format=args.output_format,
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
