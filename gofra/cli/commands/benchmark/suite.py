"""Loading of benchmark suites from TOML manifests."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label

from .types import BenchmarkCase

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteManifestNotFoundError(DiagnosticSpec):
    code = "benchmark-suite-manifest-not-found"

    path: str

    def message(self) -> str:
        return f"benchmark suite manifest does not exist: {self.path}"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("the suite manifest must point to an existing TOML file",)

    def help(self) -> str | None:
        return "check the suite path, or create the manifest"


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteManifestIsNotFileError(DiagnosticSpec):
    code = "benchmark-suite-manifest-is-not-file"

    path: str

    def message(self) -> str:
        return f"benchmark suite manifest is not a file: {self.path}"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("the suite path must point to a regular file, not a directory",)

    def help(self) -> str | None:
        return "pass a path to a TOML file"


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteManifestParseError(DiagnosticSpec):
    code = "benchmark-suite-manifest-parse"

    path: str
    reason: str

    def message(self) -> str:
        return f"unable to parse suite manifest '{self.path}'"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"parser error: {self.reason}",)

    def help(self) -> str | None:
        return "fix the TOML syntax in the manifest"


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteHasNoCasesError(DiagnosticSpec):
    code = "benchmark-suite-has-no-cases"

    path: str

    def message(self) -> str:
        return f"benchmark suite '{self.path}' has no [[case]] entries"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("a suite manifest must declare at least one [[case]] entry",)

    def help(self) -> str | None:
        return "add at least one [[case]] entry to the manifest"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseIsNotTableError(DiagnosticSpec):
    code = "benchmark-case-is-not-table"

    where: str

    def message(self) -> str:
        return f"benchmark {self.where} must be a table"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("each [[case]] entry must be a TOML table",)

    def help(self) -> str | None:
        return "define the case as a TOML table"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseFieldIsNotStringError(DiagnosticSpec):
    code = "benchmark-case-field-is-not-string"

    where: str
    field: str

    def message(self) -> str:
        return f"benchmark {self.where} field '{self.field}' must be a string"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"field '{self.field}' has an unexpected type",)

    def help(self) -> str | None:
        return "use a string value for this field"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseFieldIsNotNonEmptyStringError(DiagnosticSpec):
    code = "benchmark-case-field-is-not-non-empty-string"

    where: str
    field: str

    def message(self) -> str:
        return f"benchmark {self.where} field '{self.field}' must be a non-empty string"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"field '{self.field}' is missing or empty",)

    def help(self) -> str | None:
        return "provide a non-empty string value for this field"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseFieldIsNotIntegerError(DiagnosticSpec):
    code = "benchmark-case-field-is-not-integer"

    where: str
    field: str

    def message(self) -> str:
        return f"benchmark {self.where} field '{self.field}' must be an integer"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"field '{self.field}' has an unexpected type",)

    def help(self) -> str | None:
        return "use an integer value for this field"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseReferencesMissingFileError(DiagnosticSpec):
    code = "benchmark-case-references-missing-file"

    where: str
    path: str

    def message(self) -> str:
        return f"benchmark {self.where} references a non-existent file: {self.path}"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("referenced source/reference files must exist on disk",)

    def help(self) -> str | None:
        return "fix the path, or add the missing file"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseDefinesIsNotTableError(DiagnosticSpec):
    code = "benchmark-case-defines-is-not-table"

    where: str

    def message(self) -> str:
        return f"benchmark {self.where} field 'defines' must be a table"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("'defines' (and 'quick_defines') must be TOML tables",)

    def help(self) -> str | None:
        return "define the field as a TOML table"


@dataclass(frozen=True, slots=True)
class BenchmarkCaseDefineHasInvalidValueError(DiagnosticSpec):
    code = "benchmark-case-define-has-invalid-value"

    where: str
    key: str

    def message(self) -> str:
        return (
            f"benchmark {self.where} define '{self.key}' must be "
            f"a string or integer value"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"define '{self.key}' has an unexpected value type",)

    def help(self) -> str | None:
        return "use a string or integer value for the define"


def builtin_suite_path() -> Path:
    """Path to the suite shipped together with the compiler package."""
    return Path() / "benchmarks" / "suite.toml"


def load_suite(path: Path) -> list[BenchmarkCase]:
    """Parse a suite manifest into a list of benchmark cases."""
    if not path.exists():
        raise FatalError(
            BenchmarkSuiteManifestNotFoundError(path=str(path)),
        )
    if not path.is_file():
        raise FatalError(
            BenchmarkSuiteManifestIsNotFileError(path=str(path)),
        )

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise FatalError(
            BenchmarkSuiteManifestParseError(path=str(path), reason=str(e)),
        ) from e

    raw_cases = data.get("case")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise FatalError(
            BenchmarkSuiteHasNoCasesError(path=str(path)),
        )

    root = path.parent
    return [_parse_case(root, index, raw) for index, raw in enumerate(raw_cases)]


def _parse_case(root: Path, index: int, raw: object) -> BenchmarkCase:
    where = f"case #{index}"
    if not isinstance(raw, dict):
        raise FatalError(
            BenchmarkCaseIsNotTableError(where=where),
        )

    name = _require_str(raw, "name", where)
    category = raw.get("category", "default")
    if not isinstance(category, str):
        raise FatalError(
            BenchmarkCaseFieldIsNotStringError(where=where, field="category"),
        )

    source = _resolve_existing(root, _require_str(raw, "source", where), where)

    reference_raw = raw.get("reference")
    reference = None
    if reference_raw is not None:
        if not isinstance(reference_raw, str):
            raise FatalError(
                BenchmarkCaseFieldIsNotStringError(where=where, field="reference"),
            )
        reference = _resolve_existing(root, reference_raw, where)

    repeats_raw = raw.get("repeats")
    repeats = None
    if repeats_raw is not None:
        if not isinstance(repeats_raw, int) or isinstance(repeats_raw, bool):
            raise FatalError(
                BenchmarkCaseFieldIsNotIntegerError(where=where, field="repeats"),
            )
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
        raise FatalError(
            BenchmarkCaseFieldIsNotNonEmptyStringError(where=where, field=key),
        )
    return value


def _resolve_existing(root: Path, relative: str, where: str) -> Path:
    path = (root / relative).resolve()
    if not path.exists():
        raise FatalError(
            BenchmarkCaseReferencesMissingFileError(where=where, path=str(path)),
        )
    return path


def _parse_defines(raw: object, where: str) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise FatalError(
            BenchmarkCaseDefinesIsNotTableError(where=where),
        )

    defines: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not isinstance(value, str | int):
            raise FatalError(
                BenchmarkCaseDefineHasInvalidValueError(where=where, key=str(key)),
            )
        defines[key] = str(value)
    return defines
