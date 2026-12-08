"""Loading of benchmark suites from TOML manifests."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from libgofra.exceptions import GofraError

from .types import BenchmarkCase

if TYPE_CHECKING:
    from collections.abc import Mapping


class BenchmarkSuiteError(GofraError):
    """Raised when a benchmark suite manifest is invalid or missing."""

    def __init__(self, text: str) -> None:
        self.text = text
        super().__init__(text)

    def __repr__(self) -> str:
        return self.text


def builtin_suite_path() -> Path:
    """Path to the suite shipped together with the compiler package."""
    return Path() / "benchmarks" / "suite.toml"


def load_suite(path: Path) -> list[BenchmarkCase]:
    """Parse a suite manifest into a list of benchmark cases."""
    if not path.exists():
        msg = f"Benchmark suite manifest does not exist: {path}"
        raise BenchmarkSuiteError(msg)
    if not path.is_file():
        msg = f"Benchmark suite manifest is not a file: {path}"
        raise BenchmarkSuiteError(msg)

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        msg = f"Unable to parse suite manifest '{path}': {e}"
        raise BenchmarkSuiteError(msg) from e

    raw_cases = data.get("case")
    if not isinstance(raw_cases, list) or not raw_cases:
        msg = f"Benchmark suite '{path}' has no [[case]] entries"
        raise BenchmarkSuiteError(msg)

    root = path.parent
    return [_parse_case(root, index, raw) for index, raw in enumerate(raw_cases)]


def _parse_case(root: Path, index: int, raw: object) -> BenchmarkCase:
    where = f"case #{index}"
    if not isinstance(raw, dict):
        msg = f"Benchmark {where} must be a table"
        raise BenchmarkSuiteError(msg)

    name = _require_str(raw, "name", where)
    category = raw.get("category", "default")
    if not isinstance(category, str):
        msg = f"Benchmark {where} field 'category' must be a string"
        raise BenchmarkSuiteError(msg)

    source = _resolve_existing(root, _require_str(raw, "source", where), where)

    reference_raw = raw.get("reference")
    reference = None
    if reference_raw is not None:
        if not isinstance(reference_raw, str):
            msg = f"Benchmark {where} field 'reference' must be a string"
            raise BenchmarkSuiteError(msg)
        reference = _resolve_existing(root, reference_raw, where)

    repeats_raw = raw.get("repeats")
    repeats = None
    if repeats_raw is not None:
        if not isinstance(repeats_raw, int) or isinstance(repeats_raw, bool):
            msg = f"Benchmark {where} field 'repeats' must be an integer"
            raise BenchmarkSuiteError(msg)
        repeats = repeats_raw

    return BenchmarkCase(
        name=name,
        category=category,
        source=source,
        reference=reference,
        defines=_parse_defines(raw.get("defines"), where),
        quick_defines=_parse_defines(raw.get("quick_defines"), where),
        repeats=repeats,
    )


def _require_str(raw: Mapping[str, object], key: str, where: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value:
        msg = f"Benchmark {where} field '{key}' must be a non-empty string"
        raise BenchmarkSuiteError(msg)
    return value


def _resolve_existing(root: Path, relative: str, where: str) -> Path:
    path = (root / relative).resolve()
    if not path.exists():
        msg = f"Benchmark {where} references non-existent file: {path}"
        raise BenchmarkSuiteError(msg)
    return path


def _parse_defines(raw: object, where: str) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        msg = f"Benchmark {where} field 'defines' must be a table"
        raise BenchmarkSuiteError(msg)

    defines: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not isinstance(value, str | int):
            msg = f"Benchmark {where} define '{key}' must be a string or integer value"
            raise BenchmarkSuiteError(msg)
        defines[key] = str(value)
    return defines
