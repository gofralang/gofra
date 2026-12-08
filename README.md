# Gofra [beta]

**A Stack-based compiled programming language.**

**The project is made not for competing with other languages, rather it is another incomplete language almost same like others.**

[![Compiler Testkit](https://github.com/gofralang/gofra/actions/workflows/testkit.yml/badge.svg)](https://github.com/gofralang/gofra/actions/workflows/testkit.yml)

---

#### [Documentation and information is available here](https://gofralang.github.io/docs)

---

## Overview

Gofra is a **concatenative** (stack-based) programming language that compiles to native code.
Programs are written using [Reverse Polish notation](https://en.wikipedia.org/wiki/Reverse_Polish_notation), where operations follow their operands (e.g `2 + 2` is `2 2 +`).

![Pong Example Screenshot](https://raw.githubusercontent.com/gofralang/docs/refs/heads/main/docs/pong_preview.png)

## Quick start

Here's a simple **"Hello, World!"** example:

```gofra
include "std"

func void main
    "Hello, World!" println
end
```

## Features

- _Native_ - Compiles to native machine code
- _C_-like - Close to C, but has a few more high-level abstraction (`for in`, `type generics`)
- _C FFI_ - Seamless integration with **C**-FFI libraries
- _Low-level_ - Write unsafe, low-level code with direct memory access
- _Type System_ - Validate types at compile time, has compile-time warnings (Generics supports, typechecker)
- _Library_ - By default has support for `math`, `random`, `network` and other libraries
- _First class functions_ - Has support, and lambda definitions (no closures/capturing yet)

## More complex examples

```gofra
#include "std"

// Print each array element
var xs = ["Hello", " ", "world!", "\n"]

func void main[]
    for x in xs do
        x ?> print
    end
end
```

## Showcase

- Pong Game ([`examples/pong_game`](./examples/pong_game))
- Simple HTTP server ([`examples/http_server`](./examples/http_server))

## Platform Support

| ARCH    | OS     | Support                    | Tested hardware                  |
| ------- | ------ | -------------------------- | -------------------------------- |
| Aarch64 | Darwin | :white_check_mark:*        | M1, MacOS Tahoe 26.1             |
| x86_64  | Darwin | :white_check_mark:         | M1, MacOS Tahoe 26.1 via Rosetta |
| WASM    | **-**  | :heavy_exclamation_mark:** | Node.js v22, Safari              |
| x86_64  | Linux  | :heavy_exclamation_mark:** |                                  |

| ARCH    | OS      | Support       | Tested hardware |
| ------- | ------- | ------------- | --------------- |
| Aarch64 | Windows | :x:           |
| Aarch64 | Linux   | :x:           |
| x86_64  | Windows | :bangbang:*** |

\* Main workflow of development, has _all_ features \
** Incomplete, has bugs and not all features \
*** Windows x86_64 is not implemented, but has general wrappers for system calls and possibly can be compiled with some headache

# Gofra benchmarks

Host: `arm64-apple-darwin` | gofra 0.1.2 (N/A)

| Case   | Opt | Compile  | Runtime  | C -O0   | vs C -O0     |
| ------ | --- | -------- | -------- | ------- | ------------ |
| arith  | O0  | 415.52ms | 116.67ms | 12.34ms | 9.45x slower |
| arith  | O1  | 328.15ms | 125.56ms | 13.34ms | 9.41x slower |
| sieve  | O0  | 538.56ms | 50.62ms  | 10.70ms | 4.73x slower |
| sieve  | O1  | 324.07ms | 53.97ms  | 11.04ms | 4.89x slower |
| matmul | O0  | 430.32ms | 25.48ms  | 6.76ms  | 3.77x slower |
| matmul | O1  | 328.33ms | 24.62ms  | 8.50ms  | 2.90x slower |

## Pre requirements

Before installing Gofra, ensure you have the following tools available system-wide:

- [Python >3.12.x](https://www.python.org)
- GNU/Mach-O Linker (ld) - For linking compiled objects
- Assembler (as) - Typically included with Clang LLVM compiler

## Installation

**For full installation steps, please visit [Installation](./installation.md) page.**

[Gofra](https://github.com/gofralang/gofra) is distributed as single Python-based toolchain. To install:

(Step 1): Install toolchain

```bash
pip install gofra
```

(Step 2): Verify Installation

```bash
gofra --help
```

## More information and next steps

Please refer to actual [documentation](https://gofralang.github.io/docs)!
