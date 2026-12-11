from collections.abc import Generator, Iterable
from pathlib import Path

from libgofra.diagnostics import Diagnostics
from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest
from libgofra.features.flags import FeatureFlags
from libgofra.frontend.import_path_resolver import (
    try_resolve_and_find_real_include_path,
)
from libgofra.hir.module import Module
from libgofra.lexer import tokenize_from_raw
from libgofra.lexer.io import open_source_file_line_stream
from libgofra.lexer.tokens import Token, TokenLocation
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.imports import (
    DuplicateImport,
    DuplicateImportName,
    ImportNotFound,
)
from libgofra.parser.parser import parse_module_from_tokenizer
from libgofra.preprocessor import preprocess_file
from libgofra.preprocessor.macros import registry_from_raw_definitions
from libgofra.preprocessor.macros.registry import MacrosRegistry


def driver_run_frontend_stage(
    request: CompilationRequest,
    diag: DiagnosticConsumer,
) -> FrontendArtifact:
    with diag.timer("Frontend (lexer + parser)"):
        macros = registry_from_raw_definitions(
            location=request.definitions_location,
            definitions=request.definitions,
        ).inject_propagated_defaults(target=request.target)

        module, diagnostics = load_module_graph(
            request.source_filepath,
            request.include_paths,
            macros=macros,
            rt_array_oob_check=request.runtime_array_oob_checks,
            entry_point_name=request.executable_entry_point,
            features=request.features,
        )

    # Display collected modules
    paths = module.flatten_dependencies_paths(include_self=True)
    names = ", ".join(
        str(_display_relative(p, request.source_filepath.parent)) for p in paths
    )
    suffix = "" if len(paths) == 1 else "s"
    diag.info(f"Collected {len(paths)} module{suffix}: {names}")

    return FrontendArtifact(root=module, diagnostics=diagnostics)


def load_module_graph(  # noqa: PLR0913
    filepath: Path,
    include_paths: Iterable[Path],
    *,
    macros: MacrosRegistry,
    rt_array_oob_check: bool = False,
    entry_point_name: str = "main",
    source_lines: Iterable[str] | None = None,
    features: FeatureFlags,
) -> tuple[Module, Diagnostics]:
    """Compiles given filepath down to `IR` into `Module` (e.g translation unit).

    Requires compiling dependency modules (e.g returned_module.dependencies).

    :param source_lines: Content of the source file to compile. When not given,
        the file is read from the disk.
    """
    module = Module(path=filepath)

    def on_import_request(
        context: ParserContext,
        named_import_as_name: str,
        requested_import_path: Path,
        at: TokenLocation,
    ) -> None:
        import_path = try_resolve_and_find_real_include_path(
            requested_import_path,
            current_path=Path(),
            search_paths=include_paths,
        )
        if import_path is None:
            context.report(ImportNotFound(path=requested_import_path, at=at))
            return  # Skip this module as tolerant mode

        already_imported_paths = (m.path for m in module.dependencies.values())
        if import_path in already_imported_paths:
            context.report(DuplicateImport(path=import_path, at=at))
            return

        imported_module, diagnostics = load_module_graph(
            import_path,
            include_paths=include_paths,
            macros=macros.copy(),
            rt_array_oob_check=rt_array_oob_check,
            features=features,
            entry_point_name=entry_point_name,
        )
        context.diagnostics.extend(diagnostics)
        if named_import_as_name in module.dependencies:
            # TODO(@kirillzhosul): proper symbol error
            context.report(DuplicateImportName(name=named_import_as_name, at=at))
            return
        module.dependencies[named_import_as_name] = imported_module
        context.scope.declare_module(named_import_as_name, imported_module)

    module, diagnostics = parse_module_from_tokenizer(
        module,
        tokenizer=_get_tokenizer(
            filepath,
            include_paths,
            macros,
            source_lines=source_lines,
        ),
        rt_array_oob_check=rt_array_oob_check,
        features=features,
        entry_point_name=entry_point_name,
        on_import_request=on_import_request,
    )

    return module, diagnostics


def _get_tokenizer(
    filepath: Path,
    include_paths: Iterable[Path],
    macros: MacrosRegistry,
    *,
    source_lines: Iterable[str] | None = None,
) -> Generator[Token]:
    io = (
        open_source_file_line_stream(filepath) if source_lines is None else source_lines
    )
    lexer = tokenize_from_raw(filepath, lines=io)
    return preprocess_file(
        filepath,
        lexer,
        include_paths,
        macros,
    )


def _display_relative(path: Path | str, parent: Path) -> str:
    """Display path relative to cwd if possible, else absolute."""
    path = Path(path).resolve()

    try:
        return str(path.relative_to(parent))
    except ValueError:
        return str(path)
