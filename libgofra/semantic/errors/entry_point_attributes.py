from libgofra.exceptions import GofraError


class EntryPointFunctionAttributesError(GofraError):
    def __init__(self, *args: object, entry_point_name: str) -> None:
        super().__init__(*args)
        self.entry_point_name = entry_point_name

    def __repr__(self) -> str:
        return f"""Entry point function '{self.entry_point_name}' violates attributes signature!

Entry point function cannot be external or inlined!
"""
