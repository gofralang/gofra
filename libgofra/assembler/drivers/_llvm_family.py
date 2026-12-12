from libgofra.targets import Target


def to_llvm_family_target_triple(target: Target) -> str | None:
    """Transform Gofra target into target flag suitable for LLVM family (e.g clang)."""
    # TODO(@kirillzhosul): we use MacOS triple
    match target.triplet:
        case "arm64-apple-darwin":
            return "arm64-apple-macos"
        case "amd64-apple-darwin":
            return "x86_64-apple-macos"
        case "amd64-unknown-linux":
            return "x86_64-unknown-linux-gnu"
        case "amd64-unknown-windows":
            return "x86_64-pc-windows-msvc"
        case _:
            return None
