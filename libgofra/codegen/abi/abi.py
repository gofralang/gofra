from collections.abc import Sequence
from typing import Protocol, cast

from libgofra.codegen.registers import Register, RegisterClass


class ABI[T](Protocol):
    # Register that holds number of system call
    # e.g exit (number is 4 for linux) and this register holds 4
    syscall_number_register: T

    # Same as `arguments_64bit_registers` but for system calls
    # As for System-V AMD64 ABI for example, system call arguments is a bit different
    syscall_arguments_registers: Sequence[T]

    # Return value specification
    # 32/64 bits: if value is less or equals to 32 bits, store that in less significant bytes register
    # primitive/composite: if an return value is structure and it fits in 8-16 bytes, fit bytes above 8 initial bytes into second register (e.g 8B + 8B or 4B + 8B)
    # Indirect pointer: if function returns an structure more than 16 bytes, caller must allocate space on stack and pass that to the called function
    retval_primitive_register: T
    retval_composite_register: T
    retval_indirect_pointer_register: T

    # Registers used to pass arguments
    # all values less than 8 bytes goes into register, if an structure is <16 bytes then it fits into next two available registers
    # if an structure is more than 16 bytes then callee allocates an space and pass an pointer where this structure is located
    arguments_64bit_registers: Sequence[T]

    # Registers used to pass floating point arguments (AAPCS64: D0..D7)
    fp_arguments_registers: Sequence[T]

    # Register used to return a single floating point value
    retval_fp_register: T

    @staticmethod
    def _phys(r: Register) -> tuple[RegisterClass, int]:
        return (r.cls, r.index)

    def is_register_clobbered_with_function_abi(self, r: T) -> bool:
        _clobbered_phys = [
            self._phys(cast("Register", r))
            for r in (
                *self.arguments_64bit_registers,
                *self.fp_arguments_registers,
                *self.syscall_arguments_registers,
                self.syscall_number_register,
                self.retval_indirect_pointer_register,
                self.retval_primitive_register,
                self.retval_primitive_register,
                self.retval_composite_register,
                self.retval_composite_register,
                self.retval_fp_register,
            )
        ]
        return self._phys(cast("Register", r)) in _clobbered_phys
