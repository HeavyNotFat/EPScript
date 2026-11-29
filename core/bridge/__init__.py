import decimal
import importlib.util
import os
import re
from typing import Any, Self

from .. import exception, interpreter

ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")


class PythonFunction(interpreter.BaseFunction):
    __slots__ = ("function", "value")

    def __init__(self: Self, name: Any, function: Any) -> None:
        super().__init__(name)
        self.function = function
        self.value = f"<Python Function {self.name}>"

    def execute(self: Self, args: Any, parent_symbol: Any) -> Any:
        try:
            value = self.function(*[to_python(item) for item in args])
        except Exception as error:
            raise exception.RuntimeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"Python function '{self.name}' raised {type(error).__name__}: {error}",
            )
        return to_epscript(value)

    def copy(self: Self) -> Any:
        copy = PythonFunction(self.name, self.function)
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def __repr__(self: Self) -> str:
        return self.value


class PythonObject(interpreter.BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self, value: Any) -> None:
        super().__init__(self)
        self.value = value
        self.start_pos = self.end_pos = None

    def is_true(self: Self) -> bool:
        return True

    def get_attribute(self: Self, name: Any) -> Any:
        value = getattr(self.value, name)
        if callable(value):
            return PythonFunction(f"{type(self.value).__name__}.{name}", value)
        return to_epscript(value)

    def call_attribute(
        self: Self, name: Any, args: Any, start_pos: Any, end_pos: Any
    ) -> Any:
        try:
            attribute = self.get_attribute(name)
        except AttributeError:
            raise exception.NameErrorForFC(
                start_pos, end_pos, f"'{name}' is not defined on {self!r}"
            )

        if not isinstance(attribute, PythonFunction):
            raise exception.TypeErrorForFC(
                start_pos, end_pos, f"'{name}' on {self!r} is not callable"
            )

        attribute.set_pos(start_pos, end_pos)
        return attribute.execute(args, None)

    def __repr__(self: Self) -> str:
        return f"<Python {type(self.value).__name__}>"


def to_python(value: Any) -> Any:
    if isinstance(value, PythonObject):
        return value.value
    if isinstance(value, PythonFunction):
        return value.function
    if isinstance(value, interpreter.Integer):
        number = decimal.Decimal(value.value)
        if number == number.to_integral_value():
            return int(number)
        return float(number)
    if isinstance(value, interpreter.Float):
        return float(value.value)
    if isinstance(value, interpreter.String):
        return value.value
    if isinstance(value, interpreter.Boolean):
        return {"1": True, "0": False}.get(value.value)
    if isinstance(value, interpreter.Array):
        return [to_python(item) for item in value.value]
    if isinstance(value, interpreter.BaseNullCallBackButValue):
        if value.copy_value is None:
            return None
        return to_python(value.copy_value)
    return value


def to_epscript(value: Any) -> Any:
    if isinstance(value, interpreter.BaseDataStructure):
        return value
    if value is None:
        return interpreter.Boolean(None)

    if isinstance(value, bool):
        return interpreter.Boolean(value)
    if isinstance(value, int):
        return interpreter.Integer(value)
    if isinstance(value, float):
        return interpreter.Float(value, len(str(value)))
    if isinstance(value, decimal.Decimal):
        return interpreter.Integer(value)
    if isinstance(value, str):
        return interpreter.String(value)
    if isinstance(value, (list, tuple)):
        return interpreter.Array([to_epscript(item) for item in value])
    if callable(value):
        return PythonFunction(getattr(value, "__qualname__", repr(value)), value)
    return PythonObject(value)


class Script:
    __slots__ = ("symbol",)

    def __init__(self: Self, symbol: Any) -> None:
        self.symbol = symbol

    def get(self: Self, name: Any) -> Any:
        value = self.symbol.symbol_table.get(name)
        if value is None:
            raise NameError(f"'{name}' is not defined")
        return to_python(value)

    def call(self: Self, name: Any, *args: Any) -> Any:
        function = self.symbol.symbol_table.get(name)
        if not isinstance(function, interpreter.Function):
            raise TypeError(f"'{name}' is not a function")

        try:
            outcome = function.execute(
                [to_epscript(item) for item in args], interpreter.SymbolTable_
            )
        except exception.BaseExceptionForFC as error:
            raise RuntimeError(ANSI_PATTERN.sub("", error.as_string()))
        return to_python(outcome)


def load(path: Any, support_chinese: Any = None, politeness_enabled: Any = None) -> Any:
    path = os.path.abspath(path)
    if support_chinese is None:
        support_chinese = path.lower().endswith(".epsc")
    with open(path, "r", encoding="utf-8") as handle:
        source = handle.read()

    symbol = interpreter.SymbolTable(interpreter.SymbolTable_, is_module=True)
    outcome = interpreter.run(
        source,
        support_chinese,
        path,
        "<module>",
        symbol,
        politeness_enabled=politeness_enabled,
    )
    if isinstance(outcome, exception.BaseExceptionForFC):
        raise RuntimeError(ANSI_PATTERN.sub("", outcome.as_string()))
    return Script(symbol)


def load_library(path: Any, parent_symbol: Any) -> Any:
    name = os.path.splitext(os.path.basename(path))[0]
    module = _load_module(path, name)
    symbol = interpreter.SymbolTable(parent_symbol)

    exported = getattr(module, "__all__", None)
    if exported is None:
        exported = [item for item in vars(module) if not item.startswith("_")]
    for item in exported:
        if not hasattr(module, item):
            continue
        value = getattr(module, item)
        if callable(value):
            symbol.set(item, PythonFunction(f"{name}.{item}", value))
        else:
            symbol.set(item, to_epscript(value))
    return symbol


def _load_module(path: Any, name: Any) -> Any:

    spec = importlib.util.spec_from_file_location(f"eps_library_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
