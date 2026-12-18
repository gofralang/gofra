from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from enum import Enum, auto


class RegisterClass(Enum):
    GP = auto()
    FP = auto()
    SP = auto()
    ZERO = auto()


@dataclass(frozen=True, slots=True)
class Register(ABC):
    cls: RegisterClass
    index: int
    bits: int

    def view(self, bits: int) -> "Register":
        return replace(self, bits=bits)

    @abstractmethod
    def __str__(self) -> str:
        raise NotImplementedError


class VirtualRegister(Register):
    def __str__(self) -> str:
        return f"VReg[{self.index}]"
