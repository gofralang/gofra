from collections.abc import Generator, Iterable
from pathlib import Path

from gofra.cli.output import cli_message
from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest
from libgofra.exceptions import GofraError
from libgofra.frontend.import_path_resolver import (
    try_resolve_and_find_real_include_path,
)
from libgofra.hir.module import Module
from libgofra.lexer import tokenize_from_raw
from libgofra.lexer.io import open_source_file_line_stream
from libgofra.lexer.tokens import Token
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

        module, _ = load_module_graph(
            request.source_filepath,
            request.include_paths,
            macros=macros,
            rt_array_oob_check=request.runtime_array_oob_checks,
            entry_point_name=request.executable_entry_point,
            tolerant_mode=False,
        )

    # Display collected modules
    paths = module.flatten_dependencies_paths(include_self=True)
    names = ", ".join(str(p.relative_to(request.source_filepath.parent)) for p in paths)
    suffix = "" if len(paths) == 1 else "s"
    diag.info(f"Collected {len(paths)} module{suffix}: {names}")

    return FrontendArtifact(root=module)


def load_module_graph(  # noqa: PLR0913
    filepath: Path,
    include_paths: Iterable[Path],
    *,
    tolerant_mode: bool,
    macros: MacrosRegistry,
    rt_array_oob_check: bool = False,
    entry_point_name: str = "main",
    source_lines: Iterable[str] | None = None,
) -> tuple[Module, list[GofraError]]:
    """Compiles given filepath down to `IR` into `Module` (e.g translation unit).

    Requires compiling dependency modules (e.g returned_module.dependencies).

    :param source_lines: Content of the source file to compile. When not given,
        the file is read from the disk.
    """
    module = Module(path=filepath)

    def on_import_request(
        named_import_as_name: str,
        requested_import_path: Path,
    ) -> None:
        import_path = try_resolve_and_find_real_include_path(
            requested_import_path,
            current_path=Path(),
            search_paths=include_paths,
        )
        if import_path is None:
            msg = f"Cannot find import path for module '{requested_import_path}' at ..."
            raise ValueError(msg)

        already_imported_paths = (m.path for m in module.dependencies.values())
        if import_path in already_imported_paths:
            cli_message(
                "WARNING",
                "Tried to import already imported module -> rejecting",
            )
            return

        # TODO(@kirillzhosul): Respect tolerant mode on import request
        imported_module, _ = load_module_graph(
            import_path,
            tolerant_mode=False,
            include_paths=include_paths,
            macros=macros.copy(),
            rt_array_oob_check=rt_array_oob_check,
            entry_point_name=entry_point_name,
        )
        assert named_import_as_name not in module.dependencies
        module.dependencies[named_import_as_name] = imported_module

    module, errors = parse_module_from_tokenizer(
        module,
        tokenizer=_get_tokenizer(
            filepath,
            include_paths,
            macros,
            source_lines=source_lines,
        ),
        rt_array_oob_check=rt_array_oob_check,
        entry_point_name=entry_point_name,
        on_import_request=on_import_request,
    )
    if not tolerant_mode and errors:
        raise errors[0]

    return module, errors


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
