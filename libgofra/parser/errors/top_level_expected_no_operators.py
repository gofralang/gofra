from libgofra.exceptions import GofraError
from libgofra.hir.operator import Operator


class TopLevelExpectedNoOperatorsError(GofraError):
    def __init__(self, operator: Operator) -> None:
        self.operator = operator
        self.location = self.operator.location

    def __repr__(self) -> str:
        return f"""Expected no operators at top-level

Operators cannot appear at top-level, they must appear inside local scopes (e.g functions)
First operator at top level was found here: {self.location}

{self.generic_error_name}"""
