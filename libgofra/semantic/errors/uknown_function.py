from libgofra.exceptions import GofraError
from libgofra.lexer.tokens import TokenLocation


class UnknownFunctionError(GofraError):
    def __init__(
        self,
        *args: object,
        at: TokenLocation,
        name: str,
    ) -> None:
        super().__init__(*args)
        self.at = at
        self.name = name

    def __repr__(self) -> str:
        return f"""Unknown function name '{self.name}' at {self.at}!

[{self.generic_error_name}]"""
