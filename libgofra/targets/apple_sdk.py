"""Resolution of Apple SDK versions (macOS deployment target, SDK version).

Used by both codegen (to emit `.build_version` into Mach-O objects) and
linker (to pass `-platform_version` to `ld`).
"""

