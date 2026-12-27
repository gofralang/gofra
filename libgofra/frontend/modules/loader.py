from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from libgofra.config.model import Config
from libgofra.diagnostics import (
    Diagnostic,
    Diagnostics,
    FatalError,
    Severity,
)
from libgofra.frontend.import_path_resolver import (
    try_resolve_and_find_real_include_path,
)
from libgofra.frontend.modules.request import ImportRequest
from libgofra.hir.module import Module
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.imports import (
    DuplicateImportName,
    ImportNotFound,
)
from libgofra.parser.parser import parse_module_from_tokenizer
from libgofra.preprocessor.macros.registry import MacrosRegistry
from libgofra.preprocessor.pipeline import tokenize_and_preprocess


@dataclass(frozen=True, slots=True)
class LoadEnv:
    """Build-wide settings shared by every module of the graph."""

    include_paths: Sequence[Path]
    macros: MacrosRegistry
    config: Config


def load_module_graph(
    filepath: Path,
    include_paths: Iterable[Path],
    *,
    macros: MacrosRegistry,
    config: Config,
    source_lines: Iterable[str] | None = None,
) -> tuple[Module, Diagnostics]:
    """Compile given filepath (and its dependencies) into `Module`.

    :param source_lines: Content of the source file. Read from disk when not given.
    """
    env = LoadEnv(tuple(include_paths), macros, config)
    return _load(env, filepath, source_lines=source_lines)


def _load(
    env: LoadEnv,
    filepath: Path,
    *,
    source_lines: Iterable[str] | None = None,
) -> tuple[Module, Diagnostics]:
    root = Module(path=filepath)

    def on_import_request(context: ParserContext, req: ImportRequest) -> None:
        imported = _import_module(env, context, req)
        if imported is None:
            return

        name = req.alias or req.path.name
        if req.is_named:
            raise FatalError(
                Diagnostic(
                    "named-imports",
                    Severity.FATAL,
                    "named imports is not available yet",
                ),
            )

        if name in root.dependencies:
            context.report(DuplicateImportName(name=name, at=req.at))
            return
        root.dependencies[name] = imported
        context.scope.declare_module(name, imported)

    tokenizer, included_paths = tokenize_and_preprocess(
        filepath,
        env.include_paths,
        env.macros,
        source_lines=source_lines,
    )
    module, diagnostics = parse_module_from_tokenizer(
        root,
        tokenizer=tokenizer,
        config=env.config,
        on_import_request=on_import_request,
    )

    # The preprocessor tracks transitive `#include` paths in a live list that
    # is fully populated after the parser consumes the whole token stream;
    # the first element of the list is the module's own path
    module.included_paths = included_paths[1:]
    return module, diagnostics


def _import_module(
    env: LoadEnv,
    context: ParserContext,
    req: ImportRequest,
) -> Module | None:
    path = try_resolve_and_find_real_include_path(
        req.path,
        current_path=Path(),
        search_paths=env.include_paths,
    )
    if path is None:
        context.report(ImportNotFound(path=req.path, at=req.at))
        return None  # tolerant mode

    imported, diagnostics = _load(
        LoadEnv(env.include_paths, env.macros.copy(), env.config),
        path,
    )
    context.diagnostics.extend(diagnostics)
    return imported
