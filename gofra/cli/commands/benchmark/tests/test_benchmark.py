import json
from argparse import ArgumentTypeError
from pathlib import Path

import pytest

from gofra.cli.commands.benchmark.command import _parse_opt_levels
from gofra.cli.commands.benchmark.measure import (
    aggregate_samples,
    parse_stage_timings,
)
from gofra.cli.commands.benchmark.report import (
    ReportMetadata,
    render_report,
)
from gofra.cli.commands.benchmark.suite import load_suite
from gofra.cli.commands.benchmark.types import (
    BenchmarkCase,
    CaseMeasurement,
    RuntimeMeasurement,
    TimingStats,
)
from libgofra.diagnostics import FatalError
from libgofra.optimizer.config import OptLevel


def _measurement(name: str, opt_level: OptLevel, median: float) -> CaseMeasurement:
    case = BenchmarkCase(name=name, category="test", source=Path("case.gof"))
    stats = TimingStats(
        repeats=3,
        minimum=median,
        median=median,
        mean=median,
        stdev=0.0,
    )
    return CaseMeasurement(
        case=case,
        opt_level=opt_level,
        runtime=RuntimeMeasurement(stats=stats, stdout="42\n"),
    )


def test_aggregate_samples() -> None:
    stats = aggregate_samples([0.1, 0.2, 0.3, 0.4])

    assert stats.repeats == 4
    assert stats.minimum == 0.1
    assert stats.median == pytest.approx(0.25)
    assert stats.mean == pytest.approx(0.25)
    assert stats.stdev == pytest.approx(0.1118, rel=1e-4)


def test_aggregate_samples_rejects_empty() -> None:
    with pytest.raises(FatalError) as exc_info:
        aggregate_samples([])
    assert exc_info.value.diagnostic.code == "benchmark-no-timing-samples"


def test_parse_stage_timings() -> None:
    output = (
        "\x1b[96m[INFO] Frontend (lexer + parser) took 0.05s\x1b[0m\n"
        "[INFO] Codegen took 0.12s\n"
        "[INFO] Compiled input file down to EXECUTABLE `main`!\n"
    )

    assert parse_stage_timings(output) == {
        "Frontend (lexer + parser)": 0.05,
        "Codegen": 0.12,
    }


def test_load_suite(tmp_path: Path) -> None:
    (tmp_path / "case.gof").write_text("func void main[] end\n")
    (tmp_path / "case.c").write_text("int main(void) { return 0; }\n")
    manifest = tmp_path / "suite.toml"
    manifest.write_text(
        """
schema = 1

[[case]]
name = "case"
category = "unit"
source = "case.gof"
reference = "case.c"
defines = { N = "10" }
quick_defines = { N = 2 }
repeats = 3
""",
    )

    cases = load_suite(manifest)

    assert len(cases) == 1
    case = cases[0]
    assert case.name == "case"
    assert case.category == "unit"
    assert case.source == (tmp_path / "case.gof").resolve()
    assert case.reference == (tmp_path / "case.c").resolve()
    assert case.defines == {"N": "10"}
    assert case.quick_defines == {"N": "2"}
    assert case.repeats == 3


def test_load_suite_rejects_missing_manifest(tmp_path: Path) -> None:
    with pytest.raises(FatalError) as exc_info:
        load_suite(tmp_path / "missing.toml")
    assert exc_info.value.diagnostic.code == "benchmark-suite-manifest-not-found"


def test_load_suite_rejects_empty_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / "suite.toml"
    manifest.write_text("schema = 1\n")

    with pytest.raises(FatalError) as exc_info:
        load_suite(manifest)
    assert exc_info.value.diagnostic.code == "benchmark-suite-has-no-cases"


def test_load_suite_rejects_missing_source(tmp_path: Path) -> None:
    manifest = tmp_path / "suite.toml"
    manifest.write_text(
        """
[[case]]
name = "broken"
source = "missing.gof"
""",
    )

    with pytest.raises(FatalError) as exc_info:
        load_suite(manifest)
    assert exc_info.value.diagnostic.code == "benchmark-case-references-missing-file"


def test_parse_opt_levels() -> None:
    assert _parse_opt_levels("none, general") == [OptLevel.NONE, OptLevel.GENERAL]


def test_parse_opt_levels_rejects_unknown() -> None:
    with pytest.raises(ArgumentTypeError):
        _parse_opt_levels("O2")


def test_render_json_report() -> None:
    rendered = render_report(
        [_measurement("case", OptLevel.NONE, median=1.0)],
        ReportMetadata(host="arm64-apple-darwin", reference_compiler="clang"),
        "json",
    )

    payload = json.loads(rendered)
    assert payload["host"] == "arm64-apple-darwin"
    assert payload["cases"][0]["opt_level"] == "none"
    assert payload["cases"][0]["runtime"]["median"] == 1.0
