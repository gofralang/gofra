from dataclasses import dataclass, field


@dataclass
class AssemblerConfig:
    additional_flags: list[str] = field(default_factory=list)
    debug_symbols: bool = False
