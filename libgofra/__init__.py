"""Gofra programming language.

Provides toolchain compiler (with lexer, parser, codegen and all required).

Does not include end-user API/CLI (look for `gofra` package)
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("gofra")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

try:
    from ._build_info import __branch__, __build_date__, __commit__
except ImportError:
    __commit__ = "N/A"
    __build_date__ = "N/A"
    __branch__ = "N/A"
