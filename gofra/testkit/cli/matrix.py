from gofra.cli.output import AnsiColor
from gofra.testkit.test import Test, TestStatus

COLORS: dict[TestStatus, str] = {
    TestStatus.SUCCESS: AnsiColor.GREEN,
    TestStatus.TOOLCHAIN_ERROR: AnsiColor.RED,
    TestStatus.EXPECTED_TOOLCHAIN_ERROR: AnsiColor.RED,
    TestStatus.EXECUTION_STATUS_ERROR: AnsiColor.RED,
    TestStatus.EXECUTION_TIMEOUT_ERROR: AnsiColor.RED,
    TestStatus.IO_MISMATCH_ERROR: AnsiColor.RED,
    TestStatus.SKIPPED: AnsiColor.RESET,
}

ICONS: dict[TestStatus, str] = {
    TestStatus.SUCCESS: "+",
    TestStatus.IO_MISMATCH_ERROR: "?",
    TestStatus.TOOLCHAIN_ERROR: "-",
    TestStatus.EXPECTED_TOOLCHAIN_ERROR: "-",
    TestStatus.EXECUTION_TIMEOUT_ERROR: "@",
    TestStatus.EXECUTION_STATUS_ERROR: "@",
    TestStatus.SKIPPED: ".",
}


def display_test_matrix(matrix: list[Test]) -> None:
    for test in matrix:
        color = COLORS[test.status]
        icon = ICONS[test.status]
        print(f"{color}{icon}", test.path)
