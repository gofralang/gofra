from libgofra.codegen.cfg.builder import build_cfg
from libgofra.codegen.cfg.cfg import CFG
from libgofra.codegen.cfg.hir_normalizer import (
    CFGNormalizedOperator,
    normalize_hir_operators,
)
from libgofra.codegen.cfg.reachability import mark_reachable_blocks
from libgofra.codegen.cfg.validate import report_cfg_validation_issues
from libgofra.codegen.config import CodegenConfig
from libgofra.diagnostics import Diagnostics, FatalError
from libgofra.hir.function import Function


def lower_hir_function_to_cfg(
    function: Function,
    config: CodegenConfig,
) -> CFG[CFGNormalizedOperator]:
    normalized = normalize_hir_operators(list(function.operators), function.name)

    cfg = build_cfg(normalized)

    if config.cfg_reachability_analysis:
        mark_reachable_blocks(cfg)

    if config.cfg_validate_errors:
        errors = Diagnostics()
        report_cfg_validation_issues(errors, cfg, function_name=function.name)
        if errors.has_errors:
            raise FatalError(errors.errors[0])
    return cfg
