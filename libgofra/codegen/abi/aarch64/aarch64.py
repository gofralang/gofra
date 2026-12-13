from libgofra.codegen.abi.abi import ABI
from libgofra.codegen.backends.aarch64.registers import AArch64Register


class AARCH64ABI(ABI[AArch64Register]):
    """General ABI specification for AARCH64."""
