import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from subprocess import PIPE, CalledProcessError, TimeoutExpired

from gofra.cli.diagnostics.renderer import render_diagnostic_to_cli
from gofra.cli.driver_diag import CliDiagnosticSink
from gofra.cli.is_segmentation_fault import is_segmentation_fault
from gofra.cli.output import cli_message
from gofra.execution import execute_native_binary_executable
from gofra.testkit.errors import (
    TestkitExpectedExitCodeMustBeIntError,
)
from libgofra.assembler import assemble_object_files
from libgofra.codegen.generator import codegen_generate_code
from libgofra.config.model import CacheConfig, Config
from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.driver.incremental import get_module_hash
from libgofra.driver.permissions import apply_file_executable_permissions
from libgofra.features.flags import FeatureFlags
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.frontend.runtime_entry import inject_runtime_entry
from libgofra.hir.module import Module
from libgofra.lexer.tokens import TokenType
from libgofra.linker.config import LinkerConfig
from libgofra.linker.linker import link_object_files
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.linter.registry import get_default_registry
from libgofra.linter.runner import LintRunner
from libgofra.optimizer.config import (
    OptLevel,
    build_default_optimizer_config_from_level,
)
from libgofra.optimizer.pipeline import create_optimizer_pipeline
from libgofra.preprocessor.macros.registry import MacrosRegistry
from libgofra.resolve import resolve_module_operators
from libgofra.semantic.semantic import perform_semantic_validation
from libgofra.targets import Target
from libgofra.typecheck.typechecker import validate_type_safety

from .cli.arguments import CLIArguments
from .test import GofraTestkitIOMismatchError, Test, TestStatus


@dataclass(frozen=True, slots=True)
class InternalTestkitError(DiagnosticSpec):
    code = "testkit-internal-error"

    reason: str

    def message(self) -> str:
        return f"internal error when evaluating test case: {self.reason}"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("this is an internal testkit failure, not a test failure",)

    def help(self) -> str | None:
        return "please report this as a bug in the testkit"


def toolchain_assemble_executable(
    path: Path,
    module: Module,
    cache_directory: Path,
    config: Config,
) -> Path:
    artifact_path = cache_directory / f"{path.with_suffix('').name}"
    object_files: list[Path] = []

    for current in module.visit_dependencies(include_self=True):
        if current is module:
            assembly_file = artifact_path.with_suffix(".s")
            object_file = artifact_path.with_suffix(".o")
        else:
            # Keep dependency artifacts unique per test case: testkit runs
            # cases in parallel and they share the cache directory.
            module_artifact = cache_directory / (
                f"{artifact_path.name}${get_module_hash(current)}"
            )
            assembly_file = module_artifact.with_suffix(".s")
            object_file = module_artifact.with_suffix(".o")

        diagnostics = codegen_generate_code(
            assembly_file,
            current,
            target=config.target,
            config=config.codegen,
        )  # TODO(@kirillzhosul): no warnings
        if diagnostics.has_errors:
            raise FatalError(diagnostics.errors[0])
        for d in diagnostics:
            render_diagnostic_to_cli(d)

        assemble_object_files(
            file_pairs=[(assembly_file, object_file)],
            config=config,
        )
        object_files.append(object_file)

    # TODO(@kirillzhosul): calls internally to xcrun for each, and no logging conf
    link_object_files(
        objects=object_files,
        output=artifact_path,
        output_format=LinkerOutputFormat.EXECUTABLE,
        config=config,
        sink=CliDiagnosticSink(verbose=False, show_commands=False),
    )
    return artifact_path


def _scan_test_feature_names(path: Path) -> list[str]:
    """Collect feature names from `#define TESTKIT_FEATURES <names...>` directives.

    Test files opt into experimental features per-case (same spirit as the
    `TESTKIT_EXPECTED_*` macros). The source is pre-scanned textually because
    the feature flags must be known before parsing starts (the parser itself
    gates feature-gated syntax), which rules out reading them from the macros
    registry populated during preprocessing.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    names: list[str] = []
    for line in text.splitlines():
        match = re.match(r"\s*#define\s+TESTKIT_FEATURES\s+(.+?)\s*$", line)
        if match:
            names.extend(match.group(1).split())
    return names


def evaluate_test_case(
    path: Path,
    args: CLIArguments,
    build_target: Target,
    cache_directory: Path,
    immutable_macros: MacrosRegistry,
) -> Test:
    macros = immutable_macros.copy()

    config = Config(
        target=build_target,
        linker=LinkerConfig(
            libraries_search_paths=[],
            libraries=[],
            additional_flags=[],
        ),
        features=FeatureFlags.from_names(_scan_test_feature_names(path)),
        cache=CacheConfig(build_cache_dir=cache_directory),
    )
    try:
        module, diagnostics = load_module_graph(
            path,
            include_paths=args.include_paths,
            macros=macros,
            config=config,
        )
        if diagnostics.has_errors:
            raise FatalError(diagnostics.errors[0])  # noqa: TRY301

        inject_runtime_entry(
            module,
            args.include_paths,
            macros=macros,
            config=config,
            diagnostics=diagnostics,
        )
        if diagnostics.has_errors:
            raise FatalError(diagnostics.errors[0])  # noqa: TRY301

        modules = list(module.visit_dependencies(include_self=True))
        for current in modules:
            resolve_diagnostics = resolve_module_operators(current, config)
            if resolve_diagnostics.has_errors:
                raise FatalError(resolve_diagnostics.errors[0])  # noqa: TRY301

            diagnostics = perform_semantic_validation(
                current,
                is_executable=current is module,
                entry_point_name="main",
            )
            if diagnostics.has_errors:
                raise FatalError(diagnostics.errors[0])  # noqa: TRY301
            for d in diagnostics:
                render_diagnostic_to_cli(d)

            # TODO(@kirillzhosul): proper on lint warning
            validate_type_safety(
                current,
                on_lint_warning=None,
            )

        runner = LintRunner(
            registry=get_default_registry(),
            config=config.linter,
        )

        for d in runner.check(module):
            print(d)
        opt_level = (
            OptLevel.ALL if args.aggressive_optimizations else OptLevel.NONE
        )
        pipeline = create_optimizer_pipeline(
            config=build_default_optimizer_config_from_level(level=opt_level),
        )
        for current in modules:
            for optimizer_pass, _ in pipeline:
                optimizer_pass(current)

        artifact_path = toolchain_assemble_executable(
            path,
            module,
            cache_directory,
            config,
        )
    except FatalError as e:
        expected_compile_error = _extract_expected_compile_error(macros)
        if expected_compile_error:
            if expected_compile_error in repr(e.diagnostic):
                # Got expected error
                return Test(
                    target=build_target,
                    status=TestStatus.SUCCESS,
                    path=path,
                    error=e,
                    expected_error=expected_compile_error,
                )
            # Expected one error but got another
            return Test(
                target=build_target,
                status=TestStatus.TOOLCHAIN_ERROR,
                path=path,
                error=e,
                expected_error=expected_compile_error,
            )
        # Error while not expected
        return Test(
            target=build_target,
            status=TestStatus.TOOLCHAIN_ERROR,
            path=path,
            error=e,
        )
    except Exception as e:  # noqa: BLE001
        return Test(
            target=build_target,
            status=TestStatus.TOOLCHAIN_ERROR,
            path=path,
            error=FatalError(InternalTestkitError(reason=str(e))),
        )

    if args.build_only_no_execute:
        return Test(
            target=build_target,
            status=TestStatus.SUCCESS,
            path=path,
            artifact_path=artifact_path,
        )

    expected_compile_error = _extract_expected_compile_error(macros)
    if expected_compile_error:
        # No error while expected
        return Test(
            target=build_target,
            status=TestStatus.EXPECTED_TOOLCHAIN_ERROR,
            path=path,
            expected_error=expected_compile_error,
        )

    expected_exit_code_macro = macros.get("TESTKIT_EXPECTED_EXIT_CODE")
    expected_exit_code = (
        0 if not expected_exit_code_macro else expected_exit_code_macro.tokens[0].value
    )

    if isinstance(expected_exit_code, int) and is_segmentation_fault(
        expected_exit_code,
    ):
        cli_message(
            "WARNING",
            f"Expected exit code is equals to SIGSEGV signal ({expected_exit_code}) this may cause invalid error messages when testing",
        )

    if expected_exit_code_macro is not None and not isinstance(expected_exit_code, int):
        raise FatalError(
            TestkitExpectedExitCodeMustBeIntError(
                at=expected_exit_code_macro.tokens[0].location,
                token=expected_exit_code_macro.tokens[0],
            ),
        )

    assert isinstance(expected_exit_code, int), "Expected exit code must be an integer"

    expected_stdout_macro = macros.get("TESTKIT_EXPECTED_STDOUT")
    expected_stdout = ""

    if expected_stdout_macro:
        assert len(expected_stdout_macro.tokens) == 1
        expected_stdout = expected_stdout_macro.tokens[0].value
        assert isinstance(expected_stdout, str)

    expected_args_macro = macros.get("TESTKIT_EXPECTED_ARGS")
    expected_args: list[str] = []
    if expected_args_macro:
        assert len(expected_args_macro.tokens) == 1
        expected_args_value = expected_args_macro.tokens[0].value
        assert isinstance(expected_args_value, str)
        expected_args = expected_args_value.split()

    apply_file_executable_permissions(filepath=artifact_path)

    try:
        native_process = execute_native_binary_executable(
            artifact_path,
            args=expected_args,
            timeout=15,
            stdout=PIPE,
            stderr=PIPE,
            stdin=PIPE,
        )
        exit_code = native_process.returncode

        actual_stdout = native_process.stdout.decode()
        if expected_stdout != actual_stdout:
            return Test(
                target=build_target,
                status=TestStatus.IO_MISMATCH_ERROR,
                path=path,
                error=FatalError(
                    GofraTestkitIOMismatchError(
                        actual_stdout=actual_stdout,
                        expected_stdout=expected_stdout,
                    ),
                ),
            )
    except TimeoutExpired as e:
        return Test(
            target=build_target,
            status=TestStatus.EXECUTION_TIMEOUT_ERROR,
            path=path,
            artifact_path=artifact_path,
            error=e,
        )
    except KeyboardInterrupt:
        cli_message("WARNING", "Testkit execution was interrupted by user!")
        sys.exit(0)

    if exit_code != expected_exit_code:
        return Test(
            target=build_target,
            status=TestStatus.EXECUTION_STATUS_ERROR,
            expected_exit_code=expected_exit_code,
            path=path,
            artifact_path=artifact_path,
            error=CalledProcessError(returncode=exit_code, cmd=artifact_path),
        )

    return Test(
        target=build_target,
        status=TestStatus.SUCCESS,
        path=path,
        artifact_path=artifact_path,
        expected_exit_code=expected_exit_code,
    )


def _extract_expected_compile_error(macros: MacrosRegistry) -> str | None:
    if "TESTKIT_EXPECT_COMPILE_ERROR" in macros:
        _value_token = macros["TESTKIT_EXPECT_COMPILE_ERROR"]

        assert _value_token.tokens
        assert _value_token.tokens[0].type == TokenType.STRING
        expected_compile_error = _value_token.tokens[0].value
        assert isinstance(expected_compile_error, str)
        assert expected_compile_error
        return expected_compile_error
    return None
