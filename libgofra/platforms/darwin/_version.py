import re
from typing import NamedTuple


class Version(NamedTuple):
    major: int
    minor: int

    @classmethod
    def parse(cls, s: str) -> "Version | None":
        m = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?$", s.strip())
        if not m:
            return None
        return cls(int(m.group(1)), int(m.group(2) or 0))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}"
