"""End-to-end tests for composite by-value passing (internal and extern functions).

Aggregates larger than 16 bytes travel to function calls as invisible references
(pointers), matching the AArch64/C ABI boundary; other targets get a clean error.
These tests drive the real CLI as a subprocess so compiler crashes stay inspectable.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

BIG_STRUCT_SOURCE = """\
struct Big
    a int
    b int
    c int
end

var g_big Big = Big { a = 1, b = 2, c = 3 }

func int mutate_and_read[Big v]
    &v.a 999 !<
    v.a v.b + v.c + return
end

func int main[]
    var r int;
    &r g_big call mutate_and_read !<
    r 1004 != if 1 return end
    g_big.a 1 != if 2 return end
    g_big.b 2 != if 3 return end
    g_big.c 3 != if 4 return end

    var loc Big = Big { a = 10, b = 20, c = 30 };
    &r loc call mutate_and_read !<
    r 1049 != if 5 return end
    loc.a 10 != if 6 return end

    0 return
end
"""

STORE_AGGREGATE_SOURCE = """\
struct Big
    a int
    b int
    c int
end

var g_big Big = Big { a = 1, b = 2, c = 3 }

func void main[]
    var dst Big;
    &dst g_big !<
end
"""

SMALL_COMPOSITE_SOURCE = """\
struct Vec12
    x f32
    y f32
    z f32
end

var g_vec Vec12 = Vec12 { x = 1.0, y = 2.0, z = 3.0 }

func int consume[Vec12 v]
    v.x typecast int return
end

func int main[]
    var r int;
    &r g_vec call consume !<
    r return
end
"""


def _gofra() -> str:
    executable = shutil.which("gofra")
    if executable is None:
        pytest.skip("gofra executable is not available on PATH")
    return executable


def _compile(
    source: str,
    tmp_path: Path,
    *,
    extra_args: tuple[str, ...] = (),
    emit_assembly: bool = True,
) -> subprocess.CompletedProcess[str]:
    source_path = tmp_path / "main.gof"
    source_path.write_text(source, encoding="utf-8")
    output_path = tmp_path / ("out.s" if emit_assembly else "artifact")
    return subprocess.run(
        [
            _gofra(),
            "build",
            str(source_path),
            *extra_args,
            "-o",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        timeout=240,
        check=False,
    )


def test_large_struct_compiles_without_any_flags(tmp_path: Path) -> None:
    result = _compile(BIG_STRUCT_SOURCE, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


def test_store_of_aggregate_rejected(tmp_path: Path) -> None:
    result = _compile(STORE_AGGREGATE_SOURCE, tmp_path)
    assert result.returncode != 0
    assert "aggregate-value-not-storable" in result.stdout + result.stderr


def test_arch_gate_rejects_non_aarch64_targets(tmp_path: Path) -> None:
    result = _compile(
        BIG_STRUCT_SOURCE,
        tmp_path,
        extra_args=("--target", "amd64-apple-darwin"),
    )
    assert result.returncode != 0
    assert "composite-by-value-requires-aarch64" in result.stdout + result.stderr


def test_small_composite_still_rejected(tmp_path: Path) -> None:
    # Composites of 9..16 bytes (e.g. Vector3-like) need register-splitting
    # marshalling which the AAPCS invisible-reference convention must not fake
    result = _compile(SMALL_COMPOSITE_SOURCE, tmp_path)
    assert result.returncode != 0
    assert "expression-result-exceeds-stack-cell" in result.stdout + result.stderr


def test_end_to_end_by_value_passing_preserves_caller_data(tmp_path: Path) -> None:
    result = _compile(BIG_STRUCT_SOURCE, tmp_path, emit_assembly=False)
    assert result.returncode == 0, result.stdout + result.stderr

    artifact = tmp_path / "artifact"
    run = subprocess.run(
        [str(artifact)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    # Exit codes map to the individual checks inside the program source
    assert run.returncode == 0, (
        "by-value passing broke caller data or callee semantics "
        f"(exit {run.returncode})"
    )
