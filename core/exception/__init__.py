from typing import Any, Self

from . import block


class BaseExceptionForFC(Exception):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        self.pos_start = pos_start
        self.pos_end = pos_end
        self.message = message

    def as_string(self: Self) -> Any:
        name = self.__class__.__name__.replace("ForFC", "")
        head = "\033[91mTrackingException/s (the most recent call raised)\n"

        if self.pos_start is None or self.pos_end is None or self.pos_end.code is None:
            return f"{head}\033[35m{name}\033[0m: \033[93m{self.message}\033[0m"

        lines = self.pos_end.code.split("\n")
        if not 0 < self.pos_end.line <= len(lines):
            return f"{head}\033[35m{name}\033[0m: \033[93m{self.message}\033[0m"

        current_line = lines[self.pos_end.line - 1]
        prefix_width = block.text_block_width(current_line[: self.pos_start.column])
        error_width = block.text_block_width(
            current_line[self.pos_start.column : self.pos_end.column]
        )
        error_msg = (
            f"{head}"
            f"  File '\x1b[4m\033[96m{self.pos_end.quote_file}\x1b[0m\033[91m', "
            f"line {self.pos_end.line}, in "
            f"'\033[96m{self.pos_end.quote_module}\033[91m'\n"
            f"  \t{current_line}\n"
            f"  \t{' ' * prefix_width}{'^' * error_width}\n"
            f"\033[35m{name}\033[0m: \033[93m{self.message}\033[0m"
        )
        return error_msg


class SyntaxErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class RegistrationErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class ValueErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class TypeErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class NameErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class OverflowErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class ProgramInternalBugErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class FileNotFoundErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)


class RuntimeErrorForFC(BaseExceptionForFC):
    def __init__(self: Self, pos_start: Any, pos_end: Any, message: str) -> None:
        super().__init__(pos_start, pos_end, message)
