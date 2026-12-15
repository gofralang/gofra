import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

from libgofra.assembler import AssemblerConfig
from libgofra.codegen.config import CodegenConfig
from libgofra.features.flags import FeatureFlags
from libgofra.linker.config import LinkerConfig
from libgofra.linter.config import LintConfig
from libgofra.optimizer.config import OptimizerConfig
from libgofra.targets import Target


@dataclass
class BuildConfig:
    entry_point: str = "main"


@dataclass
class RuntimeConfig:
    oob_checks: bool = False


@dataclass
class CacheConfig:
    build_cache_dir: Path = field(default_factory=lambda: Path.cwd() / ".build")
    delete_build_cache: bool = False


@dataclass(frozen=False, slots=False)
class Config:
    target: Target

    assembler: AssemblerConfig = field(default_factory=AssemblerConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    linker: LinkerConfig = field(default_factory=LinkerConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)
    build: BuildConfig = field(default_factory=BuildConfig)
    codegen: CodegenConfig = field(default_factory=CodegenConfig)
    features: FeatureFlags = field(default_factory=FeatureFlags)
    linter: LintConfig = field(default_factory=LintConfig)
    optimizer: OptimizerConfig = field(default_factory=OptimizerConfig)


def config_to_json_preview(config: Config) -> str:  # noqa: vulture
    def _json_default(value: object) -> object:
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, Enum):
            return value.value
        if isinstance(value, Target):
            return value.triplet
        if hasattr(value, "__dict__"):
            return asdict(value)  # pyright: ignore[reportArgumentType]
        return str(value)

    return json.dumps(
        asdict(config),
        indent=2,
        default=_json_default,
    )
