from libgofra.targets import Target


def construct_propagated_toolchain_definitions(
    *,
    target: Target,
) -> dict[str, str]:

    is_posix = target.operating_system in (
        "Darwin",
        "Linux",
    )
    definitions = {
        f"ARCH_{target.architecture.upper()}": "1",
        "IS_POSIX": "1" if is_posix else "0",
        f"OS_{target.operating_system.upper()}": "1",
        f"IS_{target.endianness.upper()}_ENDIAN": "1",
    }

    if target.operating_system == "None" and target.architecture == "WASM32":
        definitions["__WASM"] = "1"

    return definitions
