from __future__ import annotations

import decimal
import hashlib
import json
import os
import pathlib
import random
import traceback
from abc import abstractmethod
from collections import OrderedDict
from functools import lru_cache
from typing import Any, Self

from .. import cache, exception, libs, parser, token

POLITENESS_ENABLED = False


IMPORT_STACK = []


class ControlFlowSignal(Exception):
    pass


class ReturnSignal(ControlFlowSignal):
    def __init__(self: Self, value: Any) -> None:
        self.value = value


class BreakSignal(ControlFlowSignal):
    pass


class ContinueSignal(ControlFlowSignal):
    pass


PARSE_CACHE = OrderedDict()
PARSE_CACHE_LIMIT = 128
SOURCE_CACHE_LIMIT = 32
MAX_CACHED_SOURCE_CHARS = 262_144


MEMORY_TOP = 0
DEFAULT_DECIMAL_PRECISION = 28
_UNSET_FIELD = object()


def _parse_source_uncached(
    syntax: str, support_chinese: bool, quote_file: str, quote_module: str
) -> tuple[exception.BaseExceptionForFC | None, Any | None]:
    error, tokens = token.Lexer(
        syntax, support_chinese, quote_file, quote_module
    ).make_token()
    if error is not None:
        return error, None
    if len(tokens) == 1:
        return None, None
    parsed = parser.Parser(tokens).parse()
    return parsed.error, parsed.node


@lru_cache(maxsize=SOURCE_CACHE_LIMIT)
def _parse_source_cached(
    syntax: str, support_chinese: bool, quote_file: str, quote_module: str
) -> tuple[exception.BaseExceptionForFC | None, Any | None]:
    return _parse_source_uncached(syntax, support_chinese, quote_file, quote_module)


def _parse_source(
    syntax: str, support_chinese: bool, quote_file: str, quote_module: str
) -> tuple[exception.BaseExceptionForFC | None, Any | None]:
    if len(syntax) > MAX_CACHED_SOURCE_CHARS:
        return _parse_source_uncached(syntax, support_chinese, quote_file, quote_module)
    return _parse_source_cached(syntax, support_chinese, quote_file, quote_module)


def compile_file(path: Any, support_chinese: Any, module_name: Any) -> Any:
    stat = os.stat(path)
    key = (
        os.path.abspath(path),
        stat.st_mtime_ns,
        stat.st_size,
        support_chinese,
        module_name,
    )
    cached = PARSE_CACHE.get(key)
    if cached is not None:
        PARSE_CACHE.move_to_end(key)
        return key, cached

    with open(path, "r", encoding="utf-8") as handle:
        code = handle.read()

    cached = _parse_source(code, support_chinese, path, module_name)

    PARSE_CACHE[key] = cached
    PARSE_CACHE.move_to_end(key)
    while len(PARSE_CACHE) > PARSE_CACHE_LIMIT:
        PARSE_CACHE.popitem(last=False)
    return key, cached


class RuntimeResult:
    __slots__ = (
        "value",
        "error",
        "func_return_value",
        "loop_should_continue",
        "loop_should_break",
    )

    def __init__(self: Self) -> None:
        self.value = None
        self.error = None
        self.func_return_value = None
        self.loop_should_continue = False
        self.loop_should_break = False

    def reset(self: Self) -> None:
        self.value = None
        self.error = None
        self.func_return_value = None
        self.loop_should_continue = False
        self.loop_should_break = False

    def register(self: Self, res: Any) -> Any:
        self.error = res.error
        self.func_return_value = res.func_return_value
        self.loop_should_continue = res.loop_should_continue
        self.loop_should_break = res.loop_should_break
        return res.value

    def success(self: Self, value: Any) -> Self:
        self.reset()
        self.value = value
        return self

    def success_return(self: Self, value: Any) -> Self:
        self.reset()
        self.func_return_value = value
        return self

    def success_continue(self: Self) -> Self:
        self.reset()
        self.loop_should_continue = True
        return self

    def success_break(self: Self) -> Self:
        self.reset()
        self.loop_should_break = True
        return self

    def failure(self: Self, error: Any) -> Self:
        self.reset()
        self.error = error
        return self

    def should_return(self: Self) -> Any:
        return (
            self.error
            or self.func_return_value
            or self.loop_should_continue
            or self.loop_should_break
        )


class SymbolTable:
    __slots__ = ("symbol_table", "parent", "is_module", "import_cache")

    def __init__(self: Self, parent: Any = None, is_module: bool = False) -> None:
        self.symbol_table = {}
        self.parent = parent
        self.is_module = is_module
        self.import_cache: dict[tuple[str, Any], tuple[str, int, int, SymbolTable]] = {}

    def set(self: Self, name: Any, value: Any) -> None:
        self.symbol_table[name] = value

    def get(self: Self, name: Any) -> Any:
        table = self
        while table is not None:
            value = table.symbol_table.get(name)
            if value is not None:
                return value
            table = table.parent
        return None


def _plain_integer(value: str) -> int | None:
    if not value:
        return None
    digits = value[1:] if value[0] in "+-" else value
    if not digits or not digits.isascii() or not digits.isdigit():
        return None
    return int(value)


def _function_body_features(body_node: Any) -> tuple[bool, bool, bool]:
    start_pos = getattr(body_node, "pos_start", None)
    end_pos = getattr(body_node, "pos_end", None)
    if start_pos is None or end_pos is None:
        return True, True, True
    source = start_pos.code
    if (
        source is None
        or source != end_pos.code
        or start_pos.index < 0
        or end_pos.index < start_pos.index
        or end_pos.index > len(source)
    ):
        return True, True, True
    body = source[start_pos.index : end_pos.index]
    return "self" in body, "自身" in body, "super" in body or "父类" in body


def _function_frame_reusable(body_node: Any) -> bool:
    if type(body_node).__module__ != parser.nodes.__name__:
        return False

    unsafe_nodes = (
        parser.nodes.FunctionCallNode,
        parser.nodes.ImportNode,
        parser.nodes.AddressNode,
        parser.nodes.DerefNode,
        parser.nodes.PointerAssignNode,
    )
    stack = [body_node]
    visited = set()
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if isinstance(current, unsafe_nodes):
            return False
        if isinstance(current, (list, tuple)):
            stack.extend(reversed(current))
            continue
        if isinstance(current, dict):
            stack.extend(current.keys())
            stack.extend(current.values())
            continue
        if type(current).__module__ != parser.nodes.__name__:
            continue
        identity = id(current)
        if identity in visited:
            continue
        visited.add(identity)
        slots = type(current).__slots__
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name not in ("pos_start", "pos_end", "fold_cache", "state_cache_info"):
                stack.append(getattr(current, name, None))
    return True


def _assigned_instance_fields(methods: Any) -> list[str]:
    fields = []
    seen_fields = set()
    visited = set()
    stack = [method.body_node for method in methods]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if isinstance(current, (list, tuple)):
            stack.extend(reversed(current))
            continue
        if type(current).__module__ != parser.nodes.__name__:
            continue
        identity = id(current)
        if identity in visited:
            continue
        visited.add(identity)
        if isinstance(current, parser.nodes.AttributeAssignNode):
            owner = current.object_node
            if isinstance(
                owner, parser.nodes.VarAccessNode
            ) and owner.var_name_token.value in ("self", "自身"):
                name = current.attribute_name_token.value
                if name not in seen_fields:
                    seen_fields.add(name)
                    fields.append(name)
        slots = type(current).__slots__
        if isinstance(slots, str):
            slots = (slots,)
        for name in reversed(slots):
            if name not in ("pos_start", "pos_end", "fold_cache", "state_cache_info"):
                stack.append(getattr(current, name, None))
    return fields


def _unsupported_operator_message(
    operator: str, left_type: str, right_type: str
) -> str:
    return f"Unsupported operator '{operator}' for '{left_type}' and '{right_type}'"


class BaseDataStructure:
    __slots__ = ("child", "start_pos", "end_pos")

    def __init__(self: Self, child: Any) -> None:
        self.child = child
        self.start_pos = self.end_pos = None

    def add_to(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "+", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def sub_by(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "-", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def mul_by(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "*", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def div_by(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "/", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def pow_by(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "**", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def mod_by(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "%", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def eq_to(self: Self, other: Any) -> Any:
        return Boolean(self.child.value == other.value).set_pos(
            self.child.start_pos, other.end_pos
        ), None

    def ne_to(self: Self, other: Any) -> Any:
        return Boolean(self.child.value != other.value).set_pos(
            self.child.start_pos, other.end_pos
        ), None

    def gt_to(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    ">", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def lt_to(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "<", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def gte_to(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    ">=", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def lte_to(self: Self, other: Any) -> Any:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "<=", type(self.child).__name__, type(other).__name__
                ),
            )
        )

    def sub_block(
        self: Self, from_: Any, to: Any, step: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                self.child.start_pos,
                self.child.end_pos,
                f"Unsupported operator sub-block for '{type(self.child).__name__}'",
            )
        )

    @abstractmethod
    def is_true(self: Self) -> Any:
        return Boolean(None)

    def set_pos(self: Self, start_pos: Any = None, end_pos: Any = None) -> Self:
        self.start_pos = start_pos
        self.end_pos = end_pos

        return self


class BaseNullCallBackButValue(BaseDataStructure):
    __slots__ = ("value", "copy_value")

    def __init__(self: Self, copy_value: Any) -> None:
        super().__init__(self)
        self.value = None
        self.copy_value = copy_value

    def is_true(self: Self) -> bool:
        return False

    def __repr__(self: Self) -> str:
        return "null"


class BaseFunction(BaseDataStructure):
    __slots__ = ("name",)

    def __init__(self: Self, name: Any) -> None:
        super().__init__(self)
        self.name = name or "<anonymous>"

    @staticmethod
    def generate_new_context(parent_symbol: Any) -> Any:
        new_symbol = SymbolTable(parent_symbol)
        return new_symbol

    def check_args(self: Self, arg_names: Any, args: Any) -> None:
        if len(args) > len(arg_names):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"{len(args) - len(arg_names)} too many args passed into {self}",
            )

        if len(args) < len(arg_names):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"{len(arg_names) - len(args)} too few args passed into {self}",
            )

    @staticmethod
    def populate_args(arg_names: Any, args: Any, new_symbol: Any) -> None:
        for i in range(len(args)):
            arg_name = arg_names[i]
            arg_value = args[i]
            new_symbol.set(arg_name, arg_value)

    def check_and_populate_args(
        self: Self, arg_names: Any, args: Any, new_symbol: Any
    ) -> None:
        self.check_args(arg_names, args)
        self.populate_args(arg_names, args, new_symbol)

    def is_true(self: Self) -> bool:
        return True

    @abstractmethod
    def copy(self: Self) -> None:
        pass


class Function(BaseFunction):
    __slots__ = (
        "value",
        "show_value",
        "body_node",
        "arg_names",
        "support_chinese",
        "father_call",
        "closure",
        "politeness",
        "politeness_enabled",
        "memoize",
        "cache_signature",
        "body_features",
        "frame_reusable",
    )

    def __init__(
        self: Self,
        name: Any,
        body_node: Any,
        arg_names: Any,
        support_chinese: Any,
        father_call: Any,
        closure: Any = None,
        politeness: Any = 0,
        politeness_enabled: Any = False,
        memoize: Any = False,
        cache_signature: Any = None,
        body_features: tuple[bool, bool, bool] | None = None,
        frame_reusable: bool | None = None,
    ) -> None:
        super().__init__(name)
        self.value = f"<Function {self.name} @ self>"
        self.show_value = None
        self.body_node = body_node
        self.arg_names = arg_names
        self.support_chinese = support_chinese
        self.father_call = father_call
        self.closure = closure
        self.politeness = politeness
        self.politeness_enabled = politeness_enabled
        self.memoize = memoize
        self.cache_signature = cache_signature
        self.body_features = (
            _function_body_features(body_node)
            if body_features is None
            else body_features
        )
        self.frame_reusable = (
            _function_frame_reusable(body_node)
            if frame_reusable is None
            else frame_reusable
        )

    def execute(
        self: Self,
        args: Any,
        parent_symbol: Any,
        interpreter_context: Interpreter | None = None,
    ) -> Any:
        return self.execute_method(
            args, parent_symbol, None, interpreter_context=interpreter_context
        )

    def execute_method(
        self: Self,
        args: Any,
        parent_symbol: Any,
        instance: Any,
        owner_class: Any = None,
        discard_result: bool = False,
        interpreter_context: Interpreter | None = None,
    ) -> Any:
        memo_key = None
        if (
            self.memoize
            and self.cache_signature
            and cache.ENABLED
            and Interpreter.active_politeness >= 0
            and self.politeness >= 0
        ):
            encoded_args = [Interpreter.encode_cache_value(arg) for arg in args]
            if all(item is not None for item in encoded_args):
                memo_key = cache.function_key(self.cache_signature, encoded_args)
                cached = cache.get(memo_key)
                if cached is not None:
                    cached_value = Interpreter.decode_cache_value(cached)
                    if cached_value is not None:
                        return cached_value

        interpreter = (
            Interpreter() if interpreter_context is None else interpreter_context
        )
        previous_context = None
        if interpreter_context is not None:
            previous_context = (
                interpreter.owner_class,
                interpreter.politeness,
                interpreter.politeness_enabled,
            )
        interpreter.owner_class = owner_class
        interpreter.politeness_enabled = self.politeness_enabled

        if self.politeness_enabled:
            interpreter.politeness = (
                -1 if Interpreter.active_politeness < 0 else self.politeness
            )
        else:
            interpreter.politeness = 0

        frame = None
        pooled_frame = False
        result = None
        try:
            if self.frame_reusable:
                frame = interpreter.acquire_call_frame(
                    self.closure if self.closure is not None else parent_symbol
                )
                pooled_frame = True
            else:
                frame = self.generate_new_context(
                    self.closure if self.closure is not None else parent_symbol
                )

            self.check_and_populate_args(self.arg_names, args, frame)

            if instance is not None:
                uses_self, uses_chinese_self, uses_super = self.body_features
                if uses_self:
                    frame.set("self", instance)
                if uses_chinese_self:
                    frame.set("自身", instance)
                if uses_super:
                    proxy = SuperProxy(
                        instance,
                        owner_class.parent if owner_class is not None else None,
                    )
                    frame.set("super", proxy)
                    frame.set("父类", proxy)

            try:
                interpreter.visit(
                    self.body_node, frame, self.support_chinese, self.father_call
                )
            except ReturnSignal as signal:
                result = signal.value
        finally:
            try:
                if pooled_frame and frame is not None:
                    interpreter.release_call_frame(frame)
            finally:
                if previous_context is not None:
                    (
                        interpreter.owner_class,
                        interpreter.politeness,
                        interpreter.politeness_enabled,
                    ) = previous_context

        if memo_key is not None:
            cache_result = Boolean(None) if result is None else result
            encoded = Interpreter.encode_cache_value(cache_result)
            if encoded is not None:
                cache.put(memo_key, encoded)

        if result is None and discard_result:
            return None
        return Boolean(None) if result is None else result

    def copy(self: Self) -> Any:
        copy = Function(
            self.name,
            self.body_node,
            self.arg_names,
            self.support_chinese,
            self.father_call,
            self.closure,
            self.politeness,
            self.politeness_enabled,
            self.memoize,
            self.cache_signature,
            self.body_features,
            self.frame_reusable,
        )
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def __repr__(self: Self) -> str:
        return f"<Function {self.name} @ self>"


class Class(BaseDataStructure):
    __slots__ = (
        "name",
        "methods",
        "statics",
        "abstract_names",
        "parent",
        "value",
        "method_cache",
        "static_cache",
        "field_layout",
    )

    def __init__(
        self: Self,
        name: Any,
        methods: Any,
        parent: Any = None,
        statics: Any = None,
        abstract_names: Any = None,
    ) -> None:
        super().__init__(self)
        self.name = name
        self.methods = methods
        self.statics = statics or {}
        self.abstract_names = abstract_names or set()
        self.parent = parent
        self.field_layout = dict(parent.field_layout) if parent is not None else {}
        for field_name in _assigned_instance_fields(self.methods.values()):
            if field_name not in self.field_layout:
                self.field_layout[field_name] = len(self.field_layout)
        self.value = f"<Class {self.name}>"
        self.start_pos = self.end_pos = None

        self.method_cache = {}
        self.static_cache = {}

    def find_method(self: Self, name: Any) -> Any:
        cached = self.method_cache.get(name)
        if cached is not None:
            return cached

        group = self
        while group is not None:
            if name in group.methods:
                cached = (group, group.methods[name])
                self.method_cache[name] = cached
                return cached
            group = group.parent

        cached = (None, None)
        self.method_cache[name] = cached
        return cached

    def find_static(self: Self, name: Any) -> Any:
        cached = self.static_cache.get(name)
        if cached is not None:
            return cached

        group = self
        while group is not None:
            if name in group.statics:
                cached = (group, group.statics[name])
                self.static_cache[name] = cached
                return cached
            group = group.parent

        cached = (None, None)
        self.static_cache[name] = cached
        return cached

    def missing_abstracts(self: Self) -> Any:
        names = set()
        group = self
        while group is not None:
            names |= group.abstract_names
            group = group.parent

        missing = []
        for name in sorted(names):
            owner, function = self.find_method(name)
            if function is None:
                owner, function = self.find_static(name)
            if (
                function is not None
                and owner is not None
                and name in owner.abstract_names
            ):
                missing.append(name)
        return missing

    def execute(
        self: Self,
        args: Any,
        parent_symbol: Any,
        interpreter_context: Interpreter | None = None,
    ) -> Any:
        missing = self.missing_abstracts()
        if missing:
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"'{self.name}' is abstract, '{missing[0]}' has no implementation",
            )

        instance = ClassInstance(self)
        instance.set_pos(self.start_pos, self.end_pos)

        owner_group, initializer = self.find_method("init")
        if initializer is None:
            owner_group, initializer = self.find_method("初始化")

        if initializer is None:
            if args:
                raise exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    f"Class '{self.name}' takes no args, but {len(args)} were passed",
                )
            return instance

        initializer.execute_method(
            args,
            parent_symbol,
            instance,
            owner_group,
            discard_result=True,
            interpreter_context=interpreter_context,
        )
        return instance

    def is_true(self: Self) -> bool:
        return True

    def copy(self: Self) -> Self:

        return self

    def __repr__(self: Self) -> str:
        return f"<Class {self.name}>"


class SuperProxy(BaseDataStructure):
    __slots__ = ("instance", "group", "value")

    def __init__(self: Self, instance: Any, group: Any) -> None:
        super().__init__(self)
        self.instance = instance
        self.group = group
        self.value = f"<super of {instance.group.name}>"
        self.start_pos = self.end_pos = None

    def is_true(self: Self) -> bool:
        return True

    def copy(self: Self) -> Any:
        return SuperProxy(self.instance, self.group)

    def __repr__(self: Self) -> str:
        return f"<super of {self.instance.group.name}>"


class ClassInstance(BaseDataStructure):
    __slots__ = ("group", "field_values", "_fields", "_fields_materialized", "value")

    def __init__(self: Self, group: Class) -> None:
        super().__init__(self)
        self.group = group
        self.field_values = [_UNSET_FIELD] * len(group.field_layout)
        self._fields = None
        self._fields_materialized = False
        self.value = f"<{group.name} instance>"
        self.start_pos = self.end_pos = None

    @property
    def fields(self: Self) -> dict[str, Any]:
        if self._fields is None:
            self._fields = {}
        if not self._fields_materialized:
            for name, index in self.group.field_layout.items():
                value = self.field_values[index]
                if value is not _UNSET_FIELD and name not in self._fields:
                    self._fields[name] = value
            self.field_values = []
            self._fields_materialized = True
        return self._fields

    @fields.setter
    def fields(self: Self, values: dict[str, Any]) -> None:
        self._fields = values
        self.field_values = []
        self._fields_materialized = True

    def get_field(self: Self, name: str) -> Any:
        if self._fields is not None:
            value = self._fields.get(name, _UNSET_FIELD)
            if value is not _UNSET_FIELD or self._fields_materialized:
                return value
        index = self.group.field_layout.get(name)
        if index is not None:
            return self.field_values[index]
        return _UNSET_FIELD

    def set_field(self: Self, name: str, value: Any) -> None:
        if self._fields_materialized:
            self._fields[name] = value
            return
        index = self.group.field_layout.get(name)
        if index is not None:
            self.field_values[index] = value
            return
        if self._fields is None:
            self._fields = {}
        self._fields[name] = value

    def execute(self: Self, args: Any, parent_symbol: Any) -> None:
        raise exception.TypeErrorForFC(
            self.start_pos,
            self.end_pos,
            f"'{self.group.name}' instance is not callable",
        )

    def eq_to(self: Self, other: Any) -> Any:

        return Boolean(self is other).set_pos(self.start_pos, self.end_pos), None

    def ne_to(self: Self, other: Any) -> Any:
        return Boolean(self is not other).set_pos(self.start_pos, self.end_pos), None

    def is_true(self: Self) -> bool:
        return True

    def copy(self: Self) -> Any:
        fields = self.fields
        copy = ClassInstance(self.group)
        copy.fields = fields
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def __repr__(self: Self) -> str:
        return f"<{self.group.name} instance>"


def stringify(value: Any, parent_symbol: Any) -> Any:

    if isinstance(value, Superposition):
        value = value.collapse()

    if isinstance(value, ClassInstance):
        owner, method = value.group.find_method("toString")
        if method is None:
            owner, method = value.group.find_method("转文本")
        if method is not None:
            return str(method.execute_method([], parent_symbol, value, owner))
    return str(value)


class BuiltinFunction(BaseFunction):
    __slots__ = ("value",)

    def __init__(self: Self, name: Any) -> None:
        super().__init__(name)
        self.value = f"<Built-in Function {self.name} @ self>"

    def execute(self: Self, args: Any, parent_symbol: Any) -> Any:
        symbol = self.generate_new_context(parent_symbol)

        method_name = f"execute_{self.name}"
        method = getattr(self, method_name, self.no_visit_method)

        self.check_and_populate_args(method.arg_names, args, symbol)
        return method(symbol)

    def no_visit_method(self: Self, symbol: Any) -> None:
        raise Exception(f"No execute_{self.name} method defined")

    def execute_output(self: Self, symbol: Any) -> Any:
        content = symbol.get("content")
        if isinstance(content, BaseNullCallBackButValue):
            return BaseNullCallBackButValue(Boolean(None))

        print(stringify(content, symbol))
        return BaseNullCallBackButValue(Boolean(None))

    execute_output.arg_names = ["content"]

    def execute_output_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_output(symbol)

    execute_output_cnkeyword.arg_names = ["content"]

    def execute_readline(self: Self, symbol: Any) -> Any:
        return String(input(symbol.get("content")))

    execute_readline.arg_names = ["content"]

    def execute_readline_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_readline(symbol)

    execute_readline_cnkeyword.arg_names = ["content"]

    def execute_run(self: Self, symbol: Any) -> Any:
        filename = symbol.get("filename")
        if not isinstance(filename, String):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                (
                    f"The argument 'filename' must be 'String', "
                    f"not '{type(filename).__name__}'"
                ),
            )
        filename = filename.value
        if not os.path.exists(filename):
            raise exception.FileNotFoundErrorForFC(
                self.start_pos, self.end_pos, f"File {filename} does not exist"
            )
        with open(filename, "r", encoding="utf-8") as f:
            code = f.read()

        interpreted_ = run(
            code,
            pathlib.Path(filename).suffix.lower() == ".epsc",
            filename,
            self.start_pos.quote_module,
            symbol,
        )
        if isinstance(interpreted_, exception.BaseExceptionForFC):
            raise exception.RuntimeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"Failed to run script '{filename}'\n\n"
                f"\033[35mBecause\033[0m: \033[91m\n{interpreted_.as_string()}\033[0m",
            )
        return BaseNullCallBackButValue(None)

    execute_run.arg_names = ["filename"]

    def execute_run_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_run(symbol)

    execute_run_cnkeyword.arg_names = ["filename"]

    def execute_set_cache(self: Self, symbol: Any) -> Any:
        enabled = symbol.get("enabled")
        if not isinstance(enabled, Boolean) or enabled.value == "null":
            actual = (
                "null"
                if isinstance(enabled, Boolean) and enabled.value == "null"
                else type(enabled).__name__
            )
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                f"The argument 'enabled' must be 'Boolean', not '{actual}'",
            )
        enabled_value = enabled.value == "1"
        cache.set_enabled(enabled_value)
        return BaseNullCallBackButValue(Boolean(enabled_value))

    execute_set_cache.arg_names = ["enabled"]

    def execute_set_cache_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_set_cache(symbol)

    execute_set_cache_cnkeyword.arg_names = ["enabled"]

    def execute_set_cache_size(self: Self, symbol: Any) -> Any:
        size = symbol.get("size")
        if not isinstance(size, Integer):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                (f"The argument 'size' must be 'Integer', not '{type(size).__name__}'"),
            )
        try:
            size_value = int(size.value)
        except ValueError:
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos, "The argument 'size' must be an integer"
            )
        if size_value <= 0:
            raise exception.ValueErrorForFC(
                self.start_pos, self.end_pos, "Cache size must be greater than 0"
            )
        cache.set_max_size(size_value)
        return BaseNullCallBackButValue(Integer(size_value))

    execute_set_cache_size.arg_names = ["size"]

    def execute_set_cache_size_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_set_cache_size(symbol)

    execute_set_cache_size_cnkeyword.arg_names = ["size"]

    def execute_Integer(self: Self, symbol: Any) -> Any:
        try:
            return Integer(int(symbol.get("value").value))
        except (ValueError, TypeError):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                "The argument 'value' can not convert to 'Integer'",
            )

    execute_Integer.arg_names = ["value"]

    def execute_Integer_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_Integer(symbol)

    execute_Integer_cnkeyword.arg_names = ["value"]

    def execute_String(self: Self, symbol: Any) -> Any:
        return String(stringify(symbol.get("value"), symbol))

    execute_String.arg_names = ["value"]

    def execute_String_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_String(symbol)

    execute_String_cnkeyword.arg_names = ["value"]

    def execute_isinstance(self: Self, symbol: Any) -> Any:
        value = symbol.get("value")
        group = symbol.get("class")
        if not isinstance(group, Class):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                (f"The argument 'class' must be 'Class', not '{type(group).__name__}'"),
            )

        found = False
        if isinstance(value, ClassInstance):
            current = value.group
            while current is not None:
                if current is group:
                    found = True
                    break
                current = current.parent
        elif isinstance(value, Class):
            current = value.parent
            while current is not None:
                if current is group:
                    found = True
                    break
                current = current.parent
        return Boolean(found)

    execute_isinstance.arg_names = ["value", "class"]

    def execute_isinstance_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_isinstance(symbol)

    execute_isinstance_cnkeyword.arg_names = ["value", "class"]

    def execute_Float(self: Self, symbol: Any) -> Any:
        try:
            return Float(
                float(symbol.get("value").value), len(str(symbol.get("value").value))
            )
        except (ValueError, TypeError):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                "The argument 'value' can not convert to 'Float'",
            )

    execute_Float.arg_names = ["value"]

    def execute_Float_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_Float(symbol)

    execute_Float_cnkeyword.arg_names = ["value"]

    def execute_memory(self: Self, symbol: Any) -> Any:
        global MEMORY_TOP

        size = symbol.get("size")
        if not isinstance(size, Integer):
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                (f"The argument 'size' must be 'Integer', not '{type(size).__name__}'"),
            )

        try:
            count = int(size.value)
        except ValueError:
            raise exception.TypeErrorForFC(
                self.start_pos,
                self.end_pos,
                "The argument 'size' must be a whole number",
            )

        if count <= 0:
            raise exception.ValueErrorForFC(
                self.start_pos, self.end_pos, "Memory size must be greater than 0"
            )

        block = MemoryBlock([Boolean(None) for _ in range(count)], MEMORY_TOP)
        MEMORY_TOP += count
        return Pointer(MemoryLocation(block, 0))

    execute_memory.arg_names = ["size"]

    def execute_memory_cnkeyword(self: Self, symbol: Any) -> Any:
        return self.execute_memory(symbol)

    execute_memory_cnkeyword.arg_names = ["size"]

    def copy(self: Self) -> Any:
        copy = BuiltinFunction(self.name)
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def is_chinese(self: Self) -> Any:
        return "_cnkeyword" in self.name

    def __repr__(self: Self) -> str:
        return f"<Built-in function {self.name}>"


class Array(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self, element_nodes: list[BaseDataStructure]) -> None:
        super().__init__(self)
        self.value = element_nodes
        self.start_pos = self.end_pos = None

    def set_pos(
        self: Self,
        pos_start: token.Position | None = None,
        pos_end: token.Position | None = None,
    ) -> Self:
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def sub_block(
        self: Self, from_: Any, to: Any, step: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if not isinstance(from_, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (
                        f"The argument 'from_' must be 'Integer', "
                        f"not '{type(from_).__name__}'"
                    ),
                )
            )
        if to is not None and not isinstance(to, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (f"The argument 'to' must be 'Integer', not '{type(to).__name__}'"),
                )
            )
        if step is not None and not isinstance(step, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (
                        f"The argument 'step' must be 'Integer', "
                        f"not '{type(step).__name__}'"
                    ),
                )
            )
        if hasattr(from_, "value"):
            from_ = int(from_.value)
        if hasattr(to, "value"):
            to = int(to.value)
        if hasattr(step, "value"):
            step = int(step.value)
        if step is None:
            step = 1
        if step == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    self.start_pos, self.end_pos, "Slice step can not be 0"
                )
            )
        if to is None:
            if not -len(self.value) <= from_ < len(self.value):
                return None, RuntimeResult().failure(
                    exception.ValueErrorForFC(
                        self.start_pos,
                        self.end_pos,
                        (
                            f"Index {from_} is out of range for 'Array' "
                            f"of length {len(self.value)}"
                        ),
                    )
                )
            return self.value[from_], None
        return Array(self.value[from_:to:step]), None

    def add_to(self: Self, other: Any) -> Any:

        return Array(self.value + [other]), None

    def mul_by(self: Self, other: Any) -> Any:
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (
                        f"The argument 'other' must be 'Integer', "
                        f"not '{type(other).__name__}'"
                    ),
                )
            )
        return Array(self.value * int(other.value)), None

    def is_true(self: Self) -> Any:
        return len(self.value) > 0

    def append(self: Self, other: Any) -> Any:
        self.value.append(other)
        return BaseNullCallBackButValue(None)

    def 添加(self: Self, other: Any) -> Any:
        self.value.append(other)
        return BaseNullCallBackButValue(None)

    def __repr__(self: Self) -> str:
        return f"[{', '.join([str(element) for element in self.value])}]"


class Boolean(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self, value: bool | None) -> None:
        super().__init__(self)
        if value is True:
            self.value = "1"
        elif value is False:
            self.value = "0"
        elif value is None:
            self.value = "null"
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(
        self: Self,
        pos_start: token.Position | None = None,
        pos_end: token.Position | None = None,
    ) -> Self:
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def eq_to(self: Self, other: Any) -> Any:
        return Boolean(self.value == other.value).set_pos(
            self.start_pos, other.end_pos
        ), None

    def is_true(self: Self) -> bool:
        if self.value == "0":
            return False
        else:
            return True

    def __repr__(self: Self) -> str:
        if self.value == "1":
            return "true"
        elif self.value == "0":
            return "false"
        else:
            return "null"


class String(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self, value: str) -> None:
        super().__init__(self)
        self.value = value
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(
        self: Self,
        pos_start: token.Position | None = None,
        pos_end: token.Position | None = None,
    ) -> Self:
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def add_to(self: Self, other: Any) -> Any:
        if not isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "+", type(self).__name__, type(other).__name__
                    ),
                )
            )
        return String(self.value + other.value).set_pos(
            self.start_pos, other.end_pos
        ), None

    def mul_by(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            return String(self.value * int(other.value)).set_pos(
                self.start_pos, other.end_pos
            ), None
        return None, RuntimeResult().failure(
            exception.TypeErrorForFC(
                other.start_pos,
                other.end_pos,
                _unsupported_operator_message(
                    "*", type(self).__name__, type(other).__name__
                ),
            )
        )

    def sub_block(
        self: Self, from_: Any, to: Any, step: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if not isinstance(from_, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (
                        f"The argument 'from_' must be 'Integer', "
                        f"not '{type(from_).__name__}'"
                    ),
                )
            )
        if to is not None and not isinstance(to, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (f"The argument 'to' must be 'Integer', not '{type(to).__name__}'"),
                )
            )
        if step is not None and not isinstance(step, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    (
                        f"The argument 'step' must be 'Integer', "
                        f"not '{type(step).__name__}'"
                    ),
                )
            )
        if hasattr(from_, "value"):
            from_ = int(from_.value)
        if hasattr(to, "value"):
            to = int(to.value)
        if hasattr(step, "value"):
            step = int(step.value)
        if step is None:
            step = 1
        if step == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    self.start_pos, self.end_pos, "Slice step can not be 0"
                )
            )
        if to is None:
            if not -len(self.value) <= from_ < len(self.value):
                return None, RuntimeResult().failure(
                    exception.ValueErrorForFC(
                        self.start_pos,
                        self.end_pos,
                        (
                            f"Index {from_} is out of range for 'String' "
                            f"of length {len(self.value)}"
                        ),
                    )
                )
            return String(self.value[from_]), None
        return String(self.value[from_:to:step]), None

    def is_true(self: Self) -> Any:
        return self.value != ""

    def __repr__(self: Self) -> str:
        return f"{self.value}"


class Dict(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self) -> None:
        super().__init__(self)
        self.value = {}
        self.start_pos = self.end_pos = None

    def is_true(self: Self) -> Any:
        return len(self.value) > 0

    def sub_block(
        self: Self, from_: Any, to: Any, step: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if to is not None or step is not None:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos, self.end_pos, "Dictionary does not support slices"
                )
            )

        if not isinstance(from_, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    f"Dictionary key must be 'String', not '{type(from_).__name__}'",
                )
            )

        if from_.value not in self.value:
            return None, RuntimeResult().failure(
                exception.NameErrorForFC(
                    self.start_pos,
                    self.end_pos,
                    f"'{from_.value}' is not defined in dictionary",
                )
            )

        return self.value[from_.value], None

    def _compare(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if not isinstance(other, Dict) or len(self.value) != len(other.value):
            return Boolean(False), None

        for key, value in self.value.items():
            if key not in other.value:
                return Boolean(False), None

            equal, error = value.eq_to(other.value[key])
            if error is not None:
                return None, error
            if not equal.is_true():
                return Boolean(False), None

        return Boolean(True), None

    def eq_to(self: Self, other: Any) -> Any:
        equal, error = self._compare(other)
        if error is not None:
            return None, error
        return equal.set_pos(self.start_pos, other.end_pos), None

    def ne_to(self: Self, other: Any) -> Any:
        equal, error = self._compare(other)
        if error is not None:
            return None, error
        return Boolean(not equal.is_true()).set_pos(self.start_pos, other.end_pos), None

    @staticmethod
    def _check_args(
        args: Any, count: Any, name: Any, start_pos: Any, end_pos: Any
    ) -> None:
        if len(args) != count:
            raise exception.TypeErrorForFC(
                start_pos,
                end_pos,
                f"Method '{name}' takes {count} arg(s), but {len(args)} were passed",
            )

    @staticmethod
    def _check_key(value: Any, start_pos: Any, end_pos: Any) -> None:
        if not isinstance(value, String):
            raise exception.TypeErrorForFC(
                start_pos,
                end_pos,
                f"Dictionary key must be 'String', not '{type(value).__name__}'",
            )

    def call_method(
        self: Self, name: Any, args: Any, start_pos: Any, end_pos: Any
    ) -> Any:
        if name in ("set", "设置"):
            self._check_args(args, 2, name, start_pos, end_pos)
            self._check_key(args[0], start_pos, end_pos)
            value = args[1]
            if isinstance(value, BaseNullCallBackButValue):
                value = value.copy_value
            self.value[args[0].value] = value
            return BaseNullCallBackButValue(value)

        if name in ("get", "取"):
            if len(args) not in (1, 2):
                raise exception.TypeErrorForFC(
                    start_pos,
                    end_pos,
                    f"Method '{name}' takes 1 or 2 arg(s), but {len(args)} were passed",
                )
            self._check_key(args[0], start_pos, end_pos)
            if args[0].value in self.value:
                return self.value[args[0].value]
            if len(args) == 2:
                default = args[1]
                if isinstance(default, BaseNullCallBackButValue):
                    default = default.copy_value
                return default
            return Boolean(None)

        if name in ("has", "有"):
            self._check_args(args, 1, name, start_pos, end_pos)
            self._check_key(args[0], start_pos, end_pos)
            return Boolean(args[0].value in self.value)

        if name in ("remove", "删除"):
            self._check_args(args, 1, name, start_pos, end_pos)
            self._check_key(args[0], start_pos, end_pos)
            if args[0].value not in self.value:
                return Boolean(None)
            return self.value.pop(args[0].value)

        if name in ("keys", "键"):
            self._check_args(args, 0, name, start_pos, end_pos)
            return Array([String(key) for key in self.value])

        if name in ("values", "值"):
            self._check_args(args, 0, name, start_pos, end_pos)
            return Array(list(self.value.values()))

        if name in ("length", "长度"):
            self._check_args(args, 0, name, start_pos, end_pos)
            return Integer(len(self.value))

        if name in ("clear", "清空"):
            self._check_args(args, 0, name, start_pos, end_pos)
            self.value.clear()
            return BaseNullCallBackButValue(Boolean(None))

        raise exception.NameErrorForFC(
            start_pos, end_pos, f"Method '{name}' is not defined in Dictionary"
        )

    def __repr__(self: Self) -> str:
        pairs = [f'"{key}": {value}' for key, value in self.value.items()]
        return "{" + ", ".join(pairs) + "}"


class Superposition(BaseDataStructure):
    __slots__ = ("values", "collapsed")

    def __init__(self: Self, values: Any) -> None:
        super().__init__(self)
        self.values = values
        self.collapsed = None
        self.start_pos = self.end_pos = None

    def collapse(self: Self) -> Any:
        if self.collapsed is None:
            value = self.values[random.randrange(len(self.values))]
            if isinstance(value, Superposition):
                value = value.collapse()
            self.collapsed = value
        return self.collapsed

    def is_true(self: Self) -> Any:
        return self.collapse().is_true()

    def sub_block(
        self: Self, from_: Any, to: Any, step: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        return self.collapse().sub_block(from_, to, step)

    def add_to(self: Self, other: Any) -> Any:
        return self.collapse().add_to(other)

    def sub_by(self: Self, other: Any) -> Any:
        return self.collapse().sub_by(other)

    def mul_by(self: Self, other: Any) -> Any:
        return self.collapse().mul_by(other)

    def div_by(self: Self, other: Any) -> Any:
        return self.collapse().div_by(other)

    def pow_by(self: Self, other: Any) -> Any:
        return self.collapse().pow_by(other)

    def mod_by(self: Self, other: Any) -> Any:
        return self.collapse().mod_by(other)

    def eq_to(self: Self, other: Any) -> Any:
        return self.collapse().eq_to(other)

    def ne_to(self: Self, other: Any) -> Any:
        return self.collapse().ne_to(other)

    def gt_to(self: Self, other: Any) -> Any:
        return self.collapse().gt_to(other)

    def lt_to(self: Self, other: Any) -> Any:
        return self.collapse().lt_to(other)

    def gte_to(self: Self, other: Any) -> Any:
        return self.collapse().gte_to(other)

    def lte_to(self: Self, other: Any) -> Any:
        return self.collapse().lte_to(other)

    def __repr__(self: Self) -> str:
        return str(self.collapse())


class Integer(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self: Self, value: int | str | decimal.Decimal) -> None:
        super().__init__(self)
        self.value = str(value)
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(
        self: Self,
        pos_start: token.Position | None = None,
        pos_end: token.Position | None = None,
    ) -> Self:
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def add_to(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "+", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Integer(left + right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) + decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) + decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def sub_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "-", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Integer(left - right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) - decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) - decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def mul_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return String(int(self.value) * other.value).set_pos(
                self.start_pos, other.end_pos
            ), None
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Integer(left * right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) * decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) * decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def div_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "/", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                if right == 0:
                    return None, RuntimeResult().failure(
                        exception.ValueErrorForFC(
                            other.start_pos,
                            other.end_pos,
                            "Divide by zero (disagreed dividend is 0)",
                        )
                    )
                if left % right == 0:
                    return Integer(left // right).set_pos(
                        self.start_pos, other.end_pos
                    ), None
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    "Divide by zero (disagreed dividend is 0)",
                )
            )
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) / decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) / decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def pow_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "**", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None and right >= 0:
                return Integer(left**right).set_pos(self.start_pos, other.end_pos), None
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) ** decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) ** decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def mod_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "%", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                if right == 0:
                    return None, RuntimeResult().failure(
                        exception.ValueErrorForFC(
                            other.start_pos,
                            other.end_pos,
                            "Module by zero (disagreed module is 0)",
                        )
                    )
                quotient = abs(left) // abs(right)
                if (left < 0) != (right < 0):
                    quotient = -quotient
                remainder = left - quotient * right
                return Integer(remainder).set_pos(self.start_pos, other.end_pos), None
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    "Module by zero (disagreed module is 0)",
                )
            )
        if isinstance(other, Float):
            with decimal.localcontext() as context:
                context.prec = max(DEFAULT_DECIMAL_PRECISION, other.prec)
                value = decimal.Decimal(self.value) % decimal.Decimal(other.value)
        else:
            value = decimal.Decimal(self.value) % decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def eq_to(self: Self, other: Any) -> Any:

        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left == right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) == decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        return super().eq_to(other)

    def ne_to(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left != right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) != decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        return super().ne_to(other)

    def gt_to(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left > right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) > decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        ">", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def lt_to(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left < right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) < decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "<", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def gte_to(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left >= right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) >= decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        ">=", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def lte_to(self: Self, other: Any) -> Any:
        if isinstance(other, Integer):
            left = _plain_integer(self.value)
            right = _plain_integer(other.value)
            if left is not None and right is not None:
                return Boolean(left <= right).set_pos(
                    self.start_pos, other.end_pos
                ), None
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) <= decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "<=", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def is_true(self: Self) -> bool:
        integer = _plain_integer(self.value)
        if integer is not None:
            return integer != 0
        return decimal.Decimal(self.value) != 0

    def __repr__(self: Self) -> str:
        return f"{self.value}"


class Float(BaseDataStructure):
    __slots__ = ("value", "prec")

    def __init__(self: Self, value: float | str | decimal.Decimal, prec: int) -> None:
        super().__init__(self)
        self.value = str(value)
        self.prec = prec
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(
        self: Self,
        pos_start: token.Position | None = None,
        pos_end: token.Position | None = None,
    ) -> Self:
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def _calculate_prec(self: Self, other: Any) -> int:
        other_precision = other.prec if isinstance(other, Float) else 0
        return max(DEFAULT_DECIMAL_PRECISION, self.prec, other_precision)

    def add_to(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "+", type(self).__name__, type(other).__name__
                    ),
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) + decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def sub_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "-", type(self).__name__, type(other).__name__
                    ),
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) - decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def mul_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "*", type(self).__name__, type(other).__name__
                    ),
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) * decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def div_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "/", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    "Divide by zero (disagreed dividend is 0)",
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) / decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def pow_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "**", type(self).__name__, type(other).__name__
                    ),
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) ** decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def mod_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if isinstance(other, String):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "%", type(self).__name__, type(other).__name__
                    ),
                )
            )
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    "Module by zero (disagreed module is 0)",
                )
            )
        with decimal.localcontext() as context:
            context.prec = self._calculate_prec(other)
            value = decimal.Decimal(self.value) % decimal.Decimal(other.value)
        return Integer(value).set_pos(self.start_pos, other.end_pos), None

    def eq_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) == decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        return super().eq_to(other)

    def ne_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) != decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        return super().ne_to(other)

    def gt_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) > decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        ">", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def gte_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) >= decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        ">=", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def lt_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) < decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "<", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def lte_to(self: Self, other: Any) -> Any:
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(
                decimal.Decimal(self.value) <= decimal.Decimal(other.value)
            ).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    other.start_pos,
                    other.end_pos,
                    _unsupported_operator_message(
                        "<=", type(self).__name__, type(other).__name__
                    ),
                )
            )

    def is_true(self: Self) -> bool:
        if decimal.Decimal(self.value) == decimal.Decimal("0") or decimal.Decimal(
            self.value
        ) == decimal.Decimal("0.0"):
            return False
        else:
            return True

    def __repr__(self: Self) -> str:
        return f"{self.value}"


class MemoryBlock:
    __slots__ = ("cells", "base")

    def __init__(self: Self, cells: Any, base: Any) -> None:
        self.cells = cells
        self.base = base


class VariableLocation:
    __slots__ = ("symbol", "name")

    def __init__(self: Self, symbol: Any, name: Any) -> None:
        self.symbol = symbol
        self.name = name

    def read(self: Self) -> Any:
        return self.symbol.symbol_table[self.name]

    def write(self: Self, value: Any) -> None:
        self.symbol.set(self.name, value)

    def __eq__(self: Self, other: Any) -> Any:
        return (
            isinstance(other, VariableLocation)
            and self.symbol is other.symbol
            and self.name == other.name
        )

    def __hash__(self: Self) -> Any:
        return hash((id(self.symbol), self.name))

    def __repr__(self: Self) -> str:
        return f"to '{self.name}'"


class MemoryLocation:
    __slots__ = ("block", "index")

    def __init__(self: Self, block: Any, index: Any) -> None:
        self.block = block
        self.index = index

    def read(self: Self) -> Any:
        return self.block.cells[self.index]

    def write(self: Self, value: Any) -> None:
        self.block.cells[self.index] = value

    def __eq__(self: Self, other: Any) -> Any:
        return (
            isinstance(other, MemoryLocation)
            and self.block is other.block
            and self.index == other.index
        )

    def __hash__(self: Self) -> Any:
        return hash((id(self.block), self.index))

    def __repr__(self: Self) -> str:
        return str(self.block.base + self.index)


class Pointer(BaseDataStructure):
    __slots__ = ("location", "value")

    def __init__(self: Self, location: Any) -> None:
        super().__init__(self)
        self.location = location
        self.value = f"<pointer {location!r}>"
        self.start_pos = self.end_pos = None

    def is_true(self: Self) -> bool:
        return True

    def add_to(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    _unsupported_operator_message("+", "Pointer", type(other).__name__),
                )
            )
        if not isinstance(self.location, MemoryLocation):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    "A pointer to a variable can not be moved",
                )
            )

        try:
            index = self.location.index + int(other.value)
        except ValueError:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    "A pointer can only move by an integer",
                )
            )

        if not 0 <= index < len(self.location.block.cells):
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    self.start_pos, other.end_pos, "Pointer is out of range"
                )
            )

        return Pointer(MemoryLocation(self.location.block, index)).set_pos(
            self.start_pos, other.end_pos
        ), None

    def sub_by(
        self: Self, other: Any
    ) -> tuple[BaseDataStructure | None, RuntimeResult | None]:
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    _unsupported_operator_message("-", "Pointer", type(other).__name__),
                )
            )
        try:
            delta = int(other.value)
        except ValueError:
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    "A pointer can only move by an integer",
                )
            )

        if not isinstance(self.location, MemoryLocation):
            return None, RuntimeResult().failure(
                exception.TypeErrorForFC(
                    self.start_pos,
                    other.end_pos,
                    "A pointer to a variable can not be moved",
                )
            )

        index = self.location.index - delta
        if not 0 <= index < len(self.location.block.cells):
            return None, RuntimeResult().failure(
                exception.ValueErrorForFC(
                    self.start_pos, other.end_pos, "Pointer is out of range"
                )
            )

        return Pointer(MemoryLocation(self.location.block, index)).set_pos(
            self.start_pos, other.end_pos
        ), None

    def eq_to(self: Self, other: Any) -> Any:
        equal = isinstance(other, Pointer) and self.location == other.location
        return Boolean(equal).set_pos(self.start_pos, other.end_pos), None

    def ne_to(self: Self, other: Any) -> Any:
        equal = isinstance(other, Pointer) and self.location == other.location
        return Boolean(not equal).set_pos(self.start_pos, other.end_pos), None

    def __repr__(self: Self) -> str:
        return self.value


class Interpreter:
    owner_class = None

    politeness = 0

    politeness_enabled = False

    active_politeness = 0

    _visitors = {}

    def __init__(self: Self) -> None:
        self._call_frames: list[SymbolTable] = []
        self._call_depth = 0

    def acquire_call_frame(self: Self, parent: Any) -> SymbolTable:
        index = self._call_depth
        if index == len(self._call_frames):
            frame = SymbolTable()
            self._call_frames.append(frame)
        else:
            frame = self._call_frames[index]
        frame.symbol_table.clear()
        frame.import_cache.clear()
        frame.parent = parent
        frame.is_module = False
        self._call_depth += 1
        return frame

    def release_call_frame(self: Self, frame: SymbolTable) -> None:
        index = self._call_depth - 1
        if index < 0 or self._call_frames[index] is not frame:
            raise RuntimeError("Function call frames must be released in order")
        frame.symbol_table.clear()
        frame.import_cache.clear()
        frame.parent = None
        self._call_depth = index

    def visit(
        self: Self,
        node: Any,
        symbol: SymbolTable,
        support_chinese: bool,
        father_call: BaseDataStructure | None,
    ) -> Any:
        node_type = type(node)
        method = self._visitors.get(node_type)
        if method is None:
            method = getattr(
                type(self), f"visit_{node_type.__name__}", type(self).no_visit_node
            )
            self._visitors[node_type] = method
        try:
            return method(self, node, symbol, support_chinese, father_call)
        except (ReturnSignal, BreakSignal, ContinueSignal):
            raise
        except exception.BaseExceptionForFC:
            raise
        except decimal.Overflow:
            raise exception.OverflowErrorForFC(
                node.pos_start, node.pos_end, "Number too large to calculate"
            )
        except Exception as e:
            raise exception.ProgramInternalBugErrorForFC(
                node.pos_start,
                node.pos_end,
                f"Program when interpreting raised an error: "
                f"\033[1;32;40m{type(e).__name__}: {e}\033[0m\n\n"
                f"\033[35mHere is details\033[0m: \n"
                f"\033[91m{traceback.format_exc()}\033[0m\n"
                f"\033[35mNoticeWarning\033[0m: "
                f"\033[93mThis error meant that your code might be right, "
                f"but language you using cores raised an error.\033[0m",
            )

    def no_visit_node(self: Self, node: Any, *_: Any) -> None:
        raise Exception(f"No visit_{type(node).__name__} method include in Interpreter")

    def can_touch_private(self: Self, instance: Any) -> bool:

        if self.owner_class is None:
            return False

        group = instance.group
        while group is not None:
            if group is self.owner_class:
                return True
            group = group.parent

        group = self.owner_class
        while group is not None:
            if group is instance.group:
                return True
            group = group.parent
        return False

    def visit_VarAssignNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        evaluated_value = self.visit(
            node.var_value_node, symbol, support_chinese, father_call
        )
        if isinstance(evaluated_value, BaseNullCallBackButValue):
            evaluated_value = evaluated_value.copy_value

        if node.is_reassignment and symbol.get(node.var_name_token.value) is None:
            raise exception.NameErrorForFC(
                node.var_name_token.pos_start,
                node.var_name_token.pos_end,
                f"'{node.var_name_token.value}' is not defined",
            )

        symbol.set(node.var_name_token.value, evaluated_value)
        return BaseNullCallBackButValue(evaluated_value)

    def visit_VarAccessNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        before_node = node
        if father_call is not None:
            node = father_call

        name = node.var_name_token.value
        table = symbol
        while table is not None:
            symbol_value = table.symbol_table.get(name)
            if symbol_value is not None:
                return symbol_value
            table = table.parent

        raise exception.NameErrorForFC(
            before_node.var_name_token.pos_start,
            before_node.var_name_token.pos_end,
            f"'{name}' is not defined",
        )

    def visit_AddressNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        name = node.var_access_node.var_name_token.value
        table = symbol
        while table is not None:
            if name in table.symbol_table:
                return Pointer(VariableLocation(table, name)).set_pos(
                    node.pos_start, node.pos_end
                )
            table = table.parent

        raise exception.NameErrorForFC(
            node.var_access_node.pos_start,
            node.var_access_node.pos_end,
            f"'{name}' is not defined",
        )

    def visit_DerefNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        pointer = self.visit(node.pointer_node, symbol, support_chinese, father_call)
        if not isinstance(pointer, Pointer):
            raise exception.TypeErrorForFC(
                node.pos_start,
                node.pos_end,
                f"The value is not a pointer, it is '{type(pointer).__name__}'",
            )
        return pointer.location.read().set_pos(node.pos_start, node.pos_end)

    def visit_PointerAssignNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        pointer = self.visit(node.pointer_node, symbol, support_chinese, father_call)
        if not isinstance(pointer, Pointer):
            raise exception.TypeErrorForFC(
                node.pos_start,
                node.pos_end,
                f"The value is not a pointer, it is '{type(pointer).__name__}'",
            )

        value = self.visit(node.value_node, symbol, support_chinese, father_call)
        if isinstance(value, BaseNullCallBackButValue):
            value = value.copy_value

        pointer.location.write(value)
        return BaseNullCallBackButValue(value)

    @staticmethod
    def locate_module(package: Any, quote_file: Any) -> Any:
        suffix = os.path.splitext(package)[1].lower()
        if suffix in (".eps", ".epsc"):
            names = [package]
        elif suffix == ".py":
            names = []
        else:
            names = [package, package + ".eps", package + ".epsc"]

        directories = []
        if quote_file not in (None, "<Stdio Console>", "<Built-In>"):
            directories.append(os.path.dirname(os.path.abspath(quote_file)))
        directories.append(os.getcwd())

        tried = []
        for directory in directories:
            for name in names:
                candidate = os.path.abspath(os.path.join(directory, name))
                if candidate in tried:
                    continue
                tried.append(candidate)
                if os.path.isfile(candidate):
                    return candidate, tried

        library = libs.locate(package)
        if library is not None:
            return library, tried

        tried.append(f"<built-in>/{package}")
        return None, tried

    @staticmethod
    def bind_imported_names(
        node: Any, symbol: Any, module_symbol: Any, module_name: Any
    ) -> None:
        for name_token, alias_token in node.module_names:
            value = module_symbol.symbol_table.get(name_token.value)
            if value is None:
                raise exception.NameErrorForFC(
                    name_token.pos_start,
                    name_token.pos_end,
                    f"'{name_token.value}' is not defined in module '{module_name}'",
                )
            symbol.set((alias_token or name_token).value, value)

    def visit_ImportNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        package = node.package_token.value
        quote_file = node.pos_start.quote_file
        request_key = (package, quote_file)
        cached = symbol.import_cache.get(request_key)
        if cached is not None:
            cached_path, cached_mtime, cached_size, module_symbol = cached
            try:
                stat = os.stat(cached_path)
            except OSError:
                symbol.import_cache.pop(request_key, None)
            else:
                if stat.st_mtime_ns == cached_mtime and stat.st_size == cached_size:
                    module_name = os.path.splitext(os.path.basename(cached_path))[0]
                    self.bind_imported_names(node, symbol, module_symbol, module_name)
                    return BaseNullCallBackButValue(None)
                symbol.import_cache.pop(request_key, None)

        path, tried = self.locate_module(package, quote_file)
        if path is None:
            raise exception.FileNotFoundErrorForFC(
                node.package_token.pos_start,
                node.package_token.pos_end,
                f"Module '{node.package_token.value}' does not exist, tried "
                + ", ".join(f"'{item}'" for item in tried),
            )

        module_name = os.path.splitext(os.path.basename(path))[0]

        if path.lower().endswith(".py"):
            from .. import bridge

            try:
                module_symbol = bridge.load_library(path, symbol)
                stat = os.stat(path)
                symbol.import_cache[request_key] = (
                    path,
                    stat.st_mtime_ns,
                    stat.st_size,
                    module_symbol,
                )
            except Exception as error:
                raise exception.RuntimeErrorForFC(
                    node.pos_start,
                    node.pos_end,
                    f"Failed to load library '{module_name}'\n\n"
                    f"\033[35mBecause\033[0m: \033[91m\n"
                    f"{type(error).__name__}: {error}\033[0m",
                )
        else:
            support_chinese_module = path.lower().endswith(".epsc")
            key, (parse_error, ast_node) = compile_file(
                path, support_chinese_module, module_name
            )
            if key in IMPORT_STACK:
                raise exception.RuntimeErrorForFC(
                    node.pos_start,
                    node.pos_end,
                    f"Circular import of module '{module_name}'",
                )

            if parse_error is not None:
                raise exception.RuntimeErrorForFC(
                    node.pos_start,
                    node.pos_end,
                    f"Failed to import module '{module_name}'\n\n"
                    f"\033[35mBecause\033[0m: \033[91m\n"
                    f"{parse_error.as_string()}\033[0m",
                )

            module_symbol = SymbolTable(symbol, is_module=True)
            IMPORT_STACK.append(key)
            try:
                if ast_node is not None:
                    try:
                        module_interpreter = Interpreter()
                        module_interpreter.politeness_enabled = self.politeness_enabled
                        module_interpreter.visit(
                            ast_node, module_symbol, support_chinese_module, None
                        )
                    except (ReturnSignal, BreakSignal, ContinueSignal):
                        pass
                    except exception.BaseExceptionForFC as failure:
                        raise exception.RuntimeErrorForFC(
                            node.pos_start,
                            node.pos_end,
                            f"Failed to import module '{module_name}'\n\n"
                            f"\033[35mBecause\033[0m: \033[91m\n"
                            f"{failure.as_string()}\033[0m",
                        )
            finally:
                IMPORT_STACK.pop()
            symbol.import_cache[request_key] = (path, key[1], key[2], module_symbol)

        self.bind_imported_names(node, symbol, module_symbol, module_name)
        return BaseNullCallBackButValue(None)

    def visit_PolitenessNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        if not self.politeness_enabled:
            return self.visit(node.statement, symbol, support_chinese, father_call)

        previous = self.politeness
        previous_active = Interpreter.active_politeness
        if node.level < 0:
            self.politeness = -1
        else:
            self.politeness = max(previous, node.level)
        Interpreter.active_politeness = self.politeness
        try:
            return self.visit(node.statement, symbol, support_chinese, father_call)
        finally:
            self.politeness = previous
            Interpreter.active_politeness = previous_active

    def visit_IfNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        for condition, expression, should_return_null in node.cases:
            if self.visit(condition, symbol, support_chinese, father_call).is_true():
                value = self.visit(expression, symbol, support_chinese, father_call)
                return Boolean(None) if should_return_null else value

        if node.else_case:
            expr, should_return_null = node.else_case
            value = self.visit(expr, symbol, support_chinese, father_call)
            return Boolean(None) if should_return_null else value

        return BaseNullCallBackButValue(None)

    def visit_FunctionDefineNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        func_name = node.var_name_token.value if node.var_name_token else None
        body_node = node.body_node
        arg_names = [arg_name.value for arg_name in node.arg_name_tokens]
        memoize, cache_signature = self.analyze_memoizable_function(
            func_name, arg_names, body_node
        )
        func_value = Function(
            func_name,
            body_node,
            arg_names,
            support_chinese,
            father_call,
            symbol if symbol.is_module else None,
            self.politeness,
            self.politeness_enabled,
            memoize,
            cache_signature,
        ).set_pos(node.pos_start, node.pos_end)

        if node.var_name_token:
            symbol.set(func_name, func_value)

        return func_value

    def visit_ClassDefineNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        parent = None
        if node.parent_node is not None:
            parent_value = self.visit(
                node.parent_node, symbol, support_chinese, father_call
            )
            if not isinstance(parent_value, Class):
                raise exception.TypeErrorForFC(
                    node.parent_node.pos_start,
                    node.parent_node.pos_end,
                    f"Can not inherit from '{type(parent_value).__name__}'",
                )
            parent = parent_value

        methods = {}
        statics = {}
        abstract_names = set()
        for modifier, method_node in node.method_nodes:
            method_name = method_node.var_name_token.value
            method_args = [arg_name.value for arg_name in method_node.arg_name_tokens]
            memoize, cache_signature = self.analyze_memoizable_function(
                method_name, method_args, method_node.body_node
            )
            function = Function(
                method_name,
                method_node.body_node,
                method_args,
                support_chinese,
                father_call,
                symbol if symbol.is_module else None,
                self.politeness,
                self.politeness_enabled,
                memoize,
                cache_signature,
            ).set_pos(method_node.pos_start, method_node.pos_end)

            if modifier == "static":
                statics[method_name] = function
            else:
                methods[method_name] = function
                if modifier == "abstract":
                    abstract_names.add(method_name)

        class_name = node.class_name_token.value
        class_value = Class(
            class_name, methods, parent, statics, abstract_names
        ).set_pos(node.pos_start, node.pos_end)
        symbol.set(class_name, class_value)

        return class_value

    def visit_AttributeAssignNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        owner = self.visit(node.object_node, symbol, support_chinese, father_call)
        if not isinstance(owner, ClassInstance):
            raise exception.TypeErrorForFC(
                node.pos_start,
                node.pos_end,
                f"Can not set attribute on '{type(owner).__name__}'",
            )

        attribute_name = node.attribute_name_token.value
        if attribute_name.startswith("_") and not self.can_touch_private(owner):
            raise exception.NameErrorForFC(
                node.pos_start,
                node.pos_end,
                f"'{attribute_name}' is private to '{owner.group.name}'",
            )

        evaluated_value = self.visit(
            node.value_node, symbol, support_chinese, father_call
        )
        if isinstance(evaluated_value, BaseNullCallBackButValue):
            evaluated_value = evaluated_value.copy_value

        owner.set_field(attribute_name, evaluated_value)
        return BaseNullCallBackButValue(evaluated_value)

    def call_value_method(
        self: Self, owner: Any, call_node: Any, symbol: Any, support_chinese: Any
    ) -> Any:
        method_name = call_node.node_to_call.var_name_token.value
        args = [
            self.visit(arg_node, symbol, support_chinese, None)
            for arg_node in call_node.arg_nodes
        ]

        if isinstance(owner, ClassInstance):
            owner_group, method = owner.group.find_method(method_name)
            if method is None:
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start,
                    call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is not defined in '{owner.group.name}'",
                )

            if method_name.startswith("_") and not self.can_touch_private(owner):
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start,
                    call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is private to '{owner.group.name}'",
                )

            return method.execute_method(
                args, symbol, owner, owner_group, interpreter_context=self
            )

        if isinstance(owner, Class):
            owner_group, static = owner.find_static(method_name)
            if static is None:
                if owner.find_method(method_name)[1] is not None:
                    raise exception.TypeErrorForFC(
                        call_node.node_to_call.pos_start,
                        call_node.node_to_call.pos_end,
                        f"'{method_name}' is an instance method of '{owner.name}', "
                        "call it on an instance",
                    )
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start,
                    call_node.node_to_call.pos_end,
                    f"Static method '{method_name}' is not defined in '{owner.name}'",
                )

            return static.execute_method(args, symbol, None, interpreter_context=self)

        if isinstance(owner, SuperProxy):
            owner_group, method = (
                owner.group.find_method(method_name)
                if owner.group is not None
                else (None, None)
            )
            if method is None:
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start,
                    call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is not defined in the parent of "
                    f"'{owner.instance.group.name}'",
                )

            return method.execute_method(
                args,
                symbol,
                owner.instance,
                owner_group,
                interpreter_context=self,
            )

        if isinstance(owner, Dict):
            return owner.call_method(
                method_name,
                args,
                call_node.node_to_call.pos_start,
                call_node.node_to_call.pos_end,
            )

        if hasattr(owner, "call_attribute"):
            return owner.call_attribute(
                method_name, args, call_node.pos_start, call_node.pos_end
            )

        if not hasattr(owner, method_name):
            raise exception.NameErrorForFC(
                call_node.node_to_call.pos_start,
                call_node.node_to_call.pos_end,
                f"Method '{method_name}' is not defined.",
            )

        method = getattr(owner, method_name)
        try:
            return method(*args)
        except TypeError:
            raise exception.TypeErrorForFC(
                call_node.pos_start,
                call_node.pos_end,
                f"Method '{method_name}' does not take {len(args)} arg(s)",
            )

    def visit_ClassCallNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:

        owner = self.visit(node.father_token_call, symbol, support_chinese, father_call)

        for child_node in node.child_nodes:
            if isinstance(child_node, parser.nodes.VarAccessNode):
                if isinstance(owner, ClassInstance):
                    field_name = child_node.var_name_token.value
                    field_value = owner.get_field(field_name)
                    if field_value is _UNSET_FIELD:
                        raise exception.NameErrorForFC(
                            child_node.pos_start,
                            child_node.pos_end,
                            f"'{field_name}' is not defined in '{owner.group.name}'",
                        )

                    if field_name.startswith("_") and not self.can_touch_private(owner):
                        raise exception.NameErrorForFC(
                            child_node.pos_start,
                            child_node.pos_end,
                            f"'{field_name}' is private to '{owner.group.name}'",
                        )

                    owner = field_value
                    continue

                if hasattr(owner, "get_attribute"):
                    try:
                        owner = owner.get_attribute(child_node.var_name_token.value)
                    except AttributeError:
                        raise exception.NameErrorForFC(
                            child_node.pos_start,
                            child_node.pos_end,
                            f"'{child_node.var_name_token.value}' is not defined "
                            f"on {owner!r}",
                        )
                continue

            if isinstance(child_node, parser.nodes.FunctionCallNode):
                owner = self.call_value_method(
                    owner, child_node, symbol, support_chinese
                )
                continue

            if isinstance(child_node, parser.nodes.IndexNode):
                owner = self.apply_index(
                    owner, child_node, symbol, support_chinese, father_call
                )
                continue

            raise exception.SyntaxErrorForFC(
                child_node.pos_start, child_node.pos_end, "Invalid syntax"
            )

        return owner

    def visit_FunctionCallNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        value_to_call = self.visit(
            node.node_to_call, symbol, support_chinese, father_call
        )
        if isinstance(value_to_call, BuiltinFunction):
            if not support_chinese and value_to_call.is_chinese():
                raise exception.NameErrorForFC(
                    node.node_to_call.pos_start,
                    node.node_to_call.pos_end,
                    f"{node.node_to_call.var_name_token.value} is not defined.",
                )

        value_to_call = value_to_call.copy().set_pos(node.pos_start, node.pos_end)
        args = [
            self.visit(arg_node, symbol, support_chinese, father_call)
            for arg_node in node.arg_nodes
        ]

        if isinstance(value_to_call, Function):
            return_value = value_to_call.execute(args, symbol, self)
        elif isinstance(value_to_call, Class):
            return_value = value_to_call.execute(args, symbol, self)
        else:
            return_value = value_to_call.execute(args, symbol)
        return return_value.set_pos(node.pos_start, node.pos_end)

    def literal_integer(self: Self, node: Any) -> Any:
        if isinstance(node, parser.nodes.IntegerNode):
            try:
                return int(node.token.value)
            except ValueError:
                return None
        if (
            isinstance(node, parser.nodes.UnaryOperationNode)
            and node.operator_token.type == token.tokens.MINUS
            and isinstance(node.node, parser.nodes.IntegerNode)
        ):
            try:
                return -int(node.node.token.value)
            except ValueError:
                return None
        return None

    def loop_fold_info(
        self: Self,
        node: Any,
        symbol: Any,
        start_value: Any,
        end_value: Any,
        step_value: Any,
    ) -> Any:
        body = node.body_node
        if isinstance(body, parser.nodes.ExecutableNode):
            elements = body.element_nodes
            if len(elements) != 1:
                return None
            statement = elements[0]
        else:
            statement = body

        if (
            not isinstance(statement, parser.nodes.VarAssignNode)
            or not statement.is_reassignment
        ):
            return None

        name = statement.var_name_token.value
        if name == node.var_name_token.value:
            return None

        expression = statement.var_value_node
        if not isinstance(expression, parser.nodes.BinaryOperationNode):
            return None
        if expression.operator_token.type not in (
            token.tokens.PLUS,
            token.tokens.MINUS,
        ):
            return None
        if (
            not isinstance(expression.left_node, parser.nodes.VarAccessNode)
            or expression.left_node.var_name_token.value != name
        ):
            return None

        delta = self.literal_integer(expression.right_node)
        if delta is None:
            return None
        if expression.operator_token.type == token.tokens.MINUS:
            delta = -delta

        current_value = symbol.get(name)
        if not isinstance(current_value, Integer):
            return None
        try:
            current = int(current_value.value)
        except ValueError:
            return None

        start = int(start_value.value)
        end = int(end_value.value)
        step = int(step_value.value)
        count = len(range(start, end + step, step))
        final = current + delta * count
        last = start + step * (count - 1) if count else None
        key = (delta, start, end, step, current)
        return name, key, final, last

    def apply_loop_values(
        self: Self, node: Any, symbol: Any, info: Any, final: Any, last: Any
    ) -> None:
        symbol.set(info[0], Integer(final))
        if last is not None:
            symbol.set(node.var_name_token.value, Integer(last))

    def apply_loop_fold(self: Self, node: Any, symbol: Any, info: Any) -> None:
        self.apply_loop_values(node, symbol, info, info[2], info[3])

    @staticmethod
    def encode_cache_value(value: Any) -> Any:
        if isinstance(value, Integer):
            return ["i", value.value]
        if isinstance(value, Float):
            return ["f", value.value, value.prec]
        if isinstance(value, String):
            return ["s", value.value]
        if isinstance(value, Boolean):
            return ["b", value.value]
        return None

    @staticmethod
    def decode_cache_value(data: Any) -> Any:
        if not isinstance(data, list):
            return None
        kind = data[0] if data else None
        try:
            if kind == "i" and len(data) == 2:
                return Integer(data[1])
            if kind == "f" and len(data) == 3:
                return Float(data[1], int(data[2]))
            if kind == "s" and len(data) == 2:
                return String(data[1])
            if kind == "b" and len(data) == 2:
                if data[1] == "1":
                    return Boolean(True)
                if data[1] == "0":
                    return Boolean(False)
                if data[1] == "null":
                    return Boolean(None)
        except (TypeError, ValueError):
            return None
        return None

    def analyze_state(self: Self, roots: Any, exclude_name: Any = None) -> Any:
        roles = {}
        names = []
        reads = set()
        writes = set()

        def role(name: Any) -> Any:
            if name not in roles:
                roles[name] = len(names)
                names.append(name)
            return roles[name]

        def visit(current: Any) -> Any:
            if isinstance(current, parser.nodes.VarAccessNode):
                name = current.var_name_token.value
                reads.add(name)
                return ["v", role(name)]

            if isinstance(current, parser.nodes.VarAssignNode):
                name = current.var_name_token.value
                writes.add(name)
                value = visit(current.var_value_node)
                if value is None:
                    return None
                return ["set", role(name), current.is_reassignment, value]

            if isinstance(current, parser.nodes.BinaryOperationNode):
                left = visit(current.left_node)
                right = visit(current.right_node)
                if left is None or right is None:
                    return None
                return ["bin", current.operator_token.type, left, right]

            if isinstance(current, parser.nodes.UnaryOperationNode):
                value = visit(current.node)
                if value is None:
                    return None
                return ["un", current.operator_token.type, value]

            if isinstance(current, parser.nodes.IfNode):
                cases = []
                for condition, body, should_return_null in current.cases:
                    condition_signature = visit(condition)
                    body_signature = visit(body)
                    if condition_signature is None or body_signature is None:
                        return None
                    cases.append(
                        [condition_signature, body_signature, bool(should_return_null)]
                    )

                else_signature = None
                if current.else_case is not None:
                    body, should_return_null = current.else_case
                    body_signature = visit(body)
                    if body_signature is None:
                        return None
                    else_signature = [body_signature, bool(should_return_null)]
                return ["if", cases, else_signature]

            if isinstance(current, parser.nodes.ForNode):
                name = current.var_name_token.value
                writes.add(name)
                loop_role = role(name)
                start = visit(current.start_value_node)
                end = visit(current.end_value_node)
                step = (
                    visit(current.step_value_node)
                    if current.step_value_node is not None
                    else None
                )
                body = visit(current.body_node)
                if start is None or end is None or body is None:
                    return None
                return ["for", loop_role, start, end, step, body]

            if isinstance(current, parser.nodes.WhileNode):
                condition = visit(current.condition_node)
                body = visit(current.body_node)
                if condition is None or body is None:
                    return None
                return ["while", condition, body]

            if isinstance(current, parser.nodes.ExecutableNode):
                elements = []
                for element in current.element_nodes:
                    signature = visit(element)
                    if signature is None:
                        return None
                    elements.append(signature)
                return ["block", elements]

            if isinstance(current, parser.nodes.IntegerNode):
                return ["int", current.token.value]
            if isinstance(current, parser.nodes.FloatNode):
                return ["float", current.token.value, current.prec]
            if isinstance(current, parser.nodes.StringNode):
                return ["str", current.token.value]
            if isinstance(current, parser.nodes.BooleanNode):
                return ["bool", current.boolean]
            return None

        signatures = []
        for root in roots:
            signature = visit(root)
            if signature is None:
                return None
            signatures.append(signature)

        if exclude_name is not None and exclude_name in writes:
            return None

        ordered_names = [names[index] for index in sorted(roles.values())]
        read_names = [
            name for name in ordered_names if name in reads and name != exclude_name
        ]
        write_names = [name for name in ordered_names if name in writes]
        text = json.dumps(signatures, ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return digest, read_names, write_names

    def analyze_loop_state(self: Self, node: Any) -> Any:
        return self.analyze_state([node.body_node], node.var_name_token.value)

    def analyze_while_state(self: Self, node: Any) -> Any:
        return self.analyze_state([node.condition_node, node.body_node])

    def analyze_memoizable_function(
        self: Self, func_name: Any, arg_names: Any, body_node: Any
    ) -> Any:
        if not func_name:
            return False, None

        params = set(arg_names)
        locals_ = set(arg_names)
        accesses = set()

        def collect(current: Any) -> None:
            if isinstance(current, parser.nodes.VarAssignNode):
                locals_.add(current.var_name_token.value)
                collect(current.var_value_node)
            elif isinstance(current, parser.nodes.ForNode):
                locals_.add(current.var_name_token.value)
                collect(current.start_value_node)
                collect(current.end_value_node)
                if current.step_value_node is not None:
                    collect(current.step_value_node)
                collect(current.body_node)
            elif isinstance(current, parser.nodes.WhileNode):
                collect(current.condition_node)
                collect(current.body_node)
            elif isinstance(current, parser.nodes.IfNode):
                for condition, body, _ in current.cases:
                    collect(condition)
                    collect(body)
                if current.else_case is not None:
                    collect(current.else_case[0])
            elif isinstance(current, parser.nodes.ExecutableNode):
                for element in current.element_nodes:
                    collect(element)
            elif isinstance(current, parser.nodes.FunctionCallNode):
                for arg in current.arg_nodes:
                    collect(arg)
            elif isinstance(current, parser.nodes.ReturnNode):
                if current.node_to_return is not None:
                    collect(current.node_to_return)
            elif isinstance(current, parser.nodes.VarAccessNode):
                accesses.add(current.var_name_token.value)
            elif isinstance(current, parser.nodes.BinaryOperationNode):
                collect(current.left_node)
                collect(current.right_node)
            elif isinstance(current, parser.nodes.UnaryOperationNode):
                collect(current.node)

        collect(body_node)
        allowed = params | locals_ | {func_name}
        if any(name not in allowed for name in accesses):
            return False, None

        def check_assigned(current: Any, assigned: Any) -> Any:
            if isinstance(current, parser.nodes.VarAccessNode):
                name = current.var_name_token.value
                return name in assigned or name == func_name

            if isinstance(current, parser.nodes.VarAssignNode):
                if not check_assigned(current.var_value_node, assigned):
                    return False
                assigned.add(current.var_name_token.value)
                return True

            if isinstance(current, parser.nodes.BinaryOperationNode):
                return check_assigned(current.left_node, assigned) and check_assigned(
                    current.right_node, assigned
                )

            if isinstance(current, parser.nodes.UnaryOperationNode):
                return check_assigned(current.node, assigned)

            if isinstance(current, parser.nodes.IfNode):
                for condition, body, _ in current.cases:
                    if not check_assigned(condition, assigned):
                        return False
                    if not check_assigned(body, set(assigned)):
                        return False
                if current.else_case is not None and not check_assigned(
                    current.else_case[0], set(assigned)
                ):
                    return False
                return True

            if isinstance(current, parser.nodes.WhileNode):
                return check_assigned(
                    current.condition_node, assigned
                ) and check_assigned(current.body_node, set(assigned))

            if isinstance(current, parser.nodes.ForNode):
                if not check_assigned(current.start_value_node, assigned):
                    return False
                if not check_assigned(current.end_value_node, assigned):
                    return False
                if current.step_value_node is not None and not check_assigned(
                    current.step_value_node, assigned
                ):
                    return False
                body_assigned = set(assigned)
                body_assigned.add(current.var_name_token.value)
                return check_assigned(current.body_node, body_assigned)

            if isinstance(current, parser.nodes.ExecutableNode):
                for element in current.element_nodes:
                    if not check_assigned(element, assigned):
                        return False
                return True

            if isinstance(current, parser.nodes.ReturnNode):
                return current.node_to_return is None or check_assigned(
                    current.node_to_return, assigned
                )

            if isinstance(current, parser.nodes.FunctionCallNode):
                callee = current.node_to_call
                if (
                    not isinstance(callee, parser.nodes.VarAccessNode)
                    or callee.var_name_token.value != func_name
                ):
                    return False
                return all(check_assigned(arg, assigned) for arg in current.arg_nodes)

            if isinstance(current, (parser.nodes.BreakNode, parser.nodes.ContinueNode)):
                return True
            if isinstance(
                current,
                (
                    parser.nodes.IntegerNode,
                    parser.nodes.FloatNode,
                    parser.nodes.StringNode,
                    parser.nodes.BooleanNode,
                ),
            ):
                return True
            return False

        if not check_assigned(body_node, set(params)):
            return False, None

        def visit(current: Any) -> Any:
            if isinstance(current, parser.nodes.VarAccessNode):
                return ["v", current.var_name_token.value]

            if isinstance(current, parser.nodes.VarAssignNode):
                value = visit(current.var_value_node)
                if value is None:
                    return None
                return [
                    "set",
                    current.var_name_token.value,
                    current.is_reassignment,
                    value,
                ]

            if isinstance(current, parser.nodes.BinaryOperationNode):
                left = visit(current.left_node)
                right = visit(current.right_node)
                if left is None or right is None:
                    return None
                return ["bin", current.operator_token.type, left, right]

            if isinstance(current, parser.nodes.UnaryOperationNode):
                value = visit(current.node)
                if value is None:
                    return None
                return ["un", current.operator_token.type, value]

            if isinstance(current, parser.nodes.IfNode):
                cases = []
                for condition, body, should_return_null in current.cases:
                    condition_signature = visit(condition)
                    body_signature = visit(body)
                    if condition_signature is None or body_signature is None:
                        return None
                    cases.append(
                        [condition_signature, body_signature, bool(should_return_null)]
                    )
                else_signature = None
                if current.else_case is not None:
                    body, should_return_null = current.else_case
                    body_signature = visit(body)
                    if body_signature is None:
                        return None
                    else_signature = [body_signature, bool(should_return_null)]
                return ["if", cases, else_signature]

            if isinstance(current, parser.nodes.WhileNode):
                condition = visit(current.condition_node)
                body = visit(current.body_node)
                if condition is None or body is None:
                    return None
                return ["while", condition, body]

            if isinstance(current, parser.nodes.ForNode):
                start = visit(current.start_value_node)
                end = visit(current.end_value_node)
                step = (
                    visit(current.step_value_node)
                    if current.step_value_node is not None
                    else None
                )
                body = visit(current.body_node)
                if start is None or end is None or body is None:
                    return None
                return ["for", current.var_name_token.value, start, end, step, body]

            if isinstance(current, parser.nodes.ExecutableNode):
                elements = []
                for element in current.element_nodes:
                    signature = visit(element)
                    if signature is None:
                        return None
                    elements.append(signature)
                return ["block", elements]

            if isinstance(current, parser.nodes.ReturnNode):
                value = (
                    visit(current.node_to_return)
                    if current.node_to_return is not None
                    else None
                )
                if current.node_to_return is not None and value is None:
                    return None
                return ["return", value]

            if isinstance(current, parser.nodes.FunctionCallNode):
                callee = current.node_to_call
                if (
                    not isinstance(callee, parser.nodes.VarAccessNode)
                    or callee.var_name_token.value != func_name
                ):
                    return None
                args = []
                for arg in current.arg_nodes:
                    signature = visit(arg)
                    if signature is None:
                        return None
                    args.append(signature)
                return ["call", args]

            if isinstance(current, parser.nodes.BreakNode):
                return ["break"]
            if isinstance(current, parser.nodes.ContinueNode):
                return ["continue"]
            if isinstance(current, parser.nodes.IntegerNode):
                return ["int", current.token.value]
            if isinstance(current, parser.nodes.FloatNode):
                return ["float", current.token.value, current.prec]
            if isinstance(current, parser.nodes.StringNode):
                return ["str", current.token.value]
            if isinstance(current, parser.nodes.BooleanNode):
                return ["bool", current.boolean]
            return None

        signature = visit(body_node)
        if signature is None:
            return False, None

        payload = ["fn", func_name, list(arg_names), signature]
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return True, digest

    def apply_state_writes(self: Self, symbol: Any, analysis: Any, cached: Any) -> bool:
        if not isinstance(cached, dict):
            return False
        writes = cached.get("writes")
        if not isinstance(writes, list) or len(writes) != len(analysis[2]):
            return False

        values = []
        for item in writes:
            value = self.decode_cache_value(item)
            if value is None:
                return False
            values.append(value)

        for name, value in zip(analysis[2], values):
            symbol.set(name, value)
        return True

    def apply_state_cache(
        self: Self, node: Any, symbol: Any, analysis: Any, cached: Any
    ) -> bool:
        if not self.apply_state_writes(symbol, analysis, cached):
            return False

        last_data = cached.get("last")
        last = None
        if last_data is not None:
            last = self.decode_cache_value(last_data)
            if last is None:
                return False

        if last is not None:
            symbol.set(node.var_name_token.value, last)
        return True

    def encode_state_writes(self: Self, symbol: Any, analysis: Any) -> Any:
        writes = []
        for name in analysis[2]:
            encoded = self.encode_cache_value(symbol.get(name))
            if encoded is None:
                return None
            writes.append(encoded)
        return writes

    def store_state_cache(
        self: Self,
        symbol: Any,
        analysis: Any,
        key: Any,
        start: Any,
        end: Any,
        step: Any,
    ) -> None:
        writes = self.encode_state_writes(symbol, analysis)
        if writes is None:
            return

        count = len(range(start, end + step, step))
        last = None
        if count:
            last = self.encode_cache_value(Integer(start + step * (count - 1)))
        cache.put(key, {"writes": writes, "last": last})

    def store_while_state_cache(
        self: Self, symbol: Any, analysis: Any, key: Any
    ) -> None:
        writes = self.encode_state_writes(symbol, analysis)
        if writes is not None:
            cache.put(key, {"writes": writes})

    def visit_ForNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        var_name = node.var_name_token.value
        start_value = self.visit(
            node.start_value_node, symbol, support_chinese, father_call
        )
        if not isinstance(start_value, Integer):
            raise exception.TypeErrorForFC(
                node.start_value_node.pos_start,
                node.start_value_node.pos_end,
                f"Loop start must be 'Integer', not '{type(start_value).__name__}'",
            )

        end_value = self.visit(
            node.end_value_node, symbol, support_chinese, father_call
        )
        if not isinstance(end_value, Integer):
            raise exception.TypeErrorForFC(
                node.end_value_node.pos_start,
                node.end_value_node.pos_end,
                f"Loop end must be 'Integer', not '{type(end_value).__name__}'",
            )

        if node.step_value_node:
            step_value = self.visit(
                node.step_value_node, symbol, support_chinese, father_call
            )
            if not isinstance(step_value, Integer):
                raise exception.TypeErrorForFC(
                    node.step_value_node.pos_start,
                    node.step_value_node.pos_end,
                    f"Loop step must be 'Integer', not '{type(step_value).__name__}'",
                )
            if int(step_value.value) == 0:
                raise exception.ValueErrorForFC(
                    node.step_value_node.pos_start,
                    node.step_value_node.pos_end,
                    "Loop step can not be 0",
                )
        else:
            step_value = Integer(1)

        info = None
        if self.politeness >= 0:
            info = self.loop_fold_info(node, symbol, start_value, end_value, step_value)
            if info is not None:
                cache_key = cache.loop_key(*info[1])
                cached = cache.get(cache_key)
                if (
                    isinstance(cached, list)
                    and len(cached) == 2
                    and isinstance(cached[0], int)
                    and (cached[1] is None or isinstance(cached[1], int))
                ):
                    self.apply_loop_values(node, symbol, info, cached[0], cached[1])
                    return BaseNullCallBackButValue(None)

                if self.politeness >= 2:
                    self.apply_loop_fold(node, symbol, info)
                    cache.put(cache_key, [info[2], info[3]])
                    return BaseNullCallBackButValue(None)

                cached = node.fold_cache.get(info[1])
                if cached is not None:
                    self.apply_loop_values(node, symbol, info, cached[0], cached[1])
                    cache.put(cache_key, [cached[0], cached[1]])
                    return BaseNullCallBackButValue(None)

        state = None
        state_key = None
        if info is None and self.politeness >= 0 and cache.ENABLED:
            if node.state_cache_info is None:
                node.state_cache_info = self.analyze_loop_state(node) or False
            state = node.state_cache_info or None
            if state is not None:
                reads = []
                for name in state[1]:
                    encoded = self.encode_cache_value(symbol.get(name))
                    if encoded is None:
                        reads = None
                        break
                    reads.append(encoded)

                if reads is not None:
                    state_key = cache.state_key(
                        state[0],
                        int(start_value.value),
                        int(end_value.value),
                        int(step_value.value),
                        reads,
                    )
                    cached = cache.get(state_key)
                    if self.apply_state_cache(node, symbol, state, cached):
                        return BaseNullCallBackButValue(None)

        for i in range(
            int(start_value.value),
            int(end_value.value) + int(step_value.value),
            int(step_value.value),
        ):
            symbol.set(var_name, Integer(i))
            try:
                self.visit(node.body_node, symbol, support_chinese, father_call)
            except ContinueSignal:
                continue
            except BreakSignal:
                break

        if info is not None:
            node.fold_cache[info[1]] = (info[2], info[3])
            cache.put(cache.loop_key(*info[1]), [info[2], info[3]])

        if state is not None and state_key is not None:
            self.store_state_cache(
                symbol,
                state,
                state_key,
                int(start_value.value),
                int(end_value.value),
                int(step_value.value),
            )

        return BaseNullCallBackButValue(None)

    def visit_WhileNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        state = None
        state_key = None
        if self.politeness >= 0 and cache.ENABLED:
            if node.state_cache_info is None:
                node.state_cache_info = self.analyze_while_state(node) or False
            state = node.state_cache_info or None
            if state is not None:
                reads = []
                for name in state[1]:
                    encoded = self.encode_cache_value(symbol.get(name))
                    if encoded is None:
                        reads = None
                        break
                    reads.append(encoded)

                if reads is not None:
                    state_key = cache.while_key(state[0], reads)
                    if self.apply_state_writes(symbol, state, cache.get(state_key)):
                        return BaseNullCallBackButValue(None)

        while True:
            if not self.visit(
                node.condition_node, symbol, support_chinese, father_call
            ).is_true():
                break

            try:
                self.visit(node.body_node, symbol, support_chinese, father_call)
            except ContinueSignal:
                continue
            except BreakSignal:
                break

        if state is not None and state_key is not None:
            self.store_while_state_cache(symbol, state, state_key)

        return BaseNullCallBackButValue(None)

    def apply_index(
        self: Self,
        value: Any,
        index_node: Any,
        symbol: Any,
        support_chinese: Any,
        father_call: Any,
    ) -> Any:
        indexes = [
            self.visit(item, symbol, support_chinese, father_call)
            for item in index_node.index_nodes
        ]
        from_index = indexes[0]
        to_index = indexes[1] if len(indexes) > 1 else None
        step_index = indexes[2] if len(indexes) > 2 else None

        result, error = value.sub_block(from_index, to_index, step_index)
        if error is not None:
            raise error.error
        return result.set_pos(index_node.pos_start, index_node.pos_end)

    def visit_SubBlockNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        value = self.visit(node.element_nodes, symbol, support_chinese, father_call)
        from_index_token = self.visit(
            node.from_index_token, symbol, support_chinese, father_call
        )
        to_index_token = (
            self.visit(node.to_index_token, symbol, support_chinese, father_call)
            if node.to_index_token
            else None
        )
        step_token_token = (
            self.visit(node.step_token_token, symbol, support_chinese, father_call)
            if node.step_token_token
            else None
        )

        result, error = value.sub_block(
            from_index_token, to_index_token, step_token_token
        )
        if error is not None:
            raise error.error
        return result.set_pos(node.pos_start, node.pos_end)

    def visit_SubscriptAssignNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        target = self.visit(node.target_node, symbol, support_chinese, father_call)
        if not isinstance(target, Dict):
            raise exception.TypeErrorForFC(
                node.pos_start,
                node.pos_end,
                f"Can not assign to a subscript of '{type(target).__name__}'",
            )

        key_node = node.index_nodes[0]
        key = self.visit(key_node, symbol, support_chinese, father_call)
        if not isinstance(key, String):
            raise exception.TypeErrorForFC(
                key_node.pos_start,
                key_node.pos_end,
                f"Dictionary key must be 'String', not '{type(key).__name__}'",
            )

        value = self.visit(node.value_node, symbol, support_chinese, father_call)
        if isinstance(value, BaseNullCallBackButValue):
            value = value.copy_value

        target.value[key.value] = value
        return BaseNullCallBackButValue(value)

    def visit_BooleanNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        return Boolean(node.boolean).set_pos(node.pos_start, node.pos_end)

    def visit_StringNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        return String(node.token.value).set_pos(node.pos_start, node.pos_end)

    def visit_IntegerNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        return Integer(node.token.value).set_pos(node.pos_start, node.pos_end)

    def visit_FloatNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        return Float(node.token.value, node.prec).set_pos(node.pos_start, node.pos_end)

    def visit_ArrayNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        elements = [
            self.visit(element, symbol, support_chinese, father_call)
            for element in node.element_nodes
        ]
        return Array(elements).set_pos(node.pos_start, node.pos_end)

    def visit_DictNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        result = Dict()
        for key_node, value_node in node.pairs:
            key = self.visit(key_node, symbol, support_chinese, father_call)
            if not isinstance(key, String):
                raise exception.TypeErrorForFC(
                    key_node.pos_start,
                    key_node.pos_end,
                    f"Dictionary key must be 'String', not '{type(key).__name__}'",
                )

            value = self.visit(value_node, symbol, support_chinese, father_call)
            if isinstance(value, BaseNullCallBackButValue):
                value = value.copy_value
            result.value[key.value] = value

        return result.set_pos(node.pos_start, node.pos_end)

    def visit_SuperpositionNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        values = []
        for value_node in node.values:
            value = self.visit(value_node, symbol, support_chinese, father_call)
            if isinstance(value, BaseNullCallBackButValue):
                value = value.copy_value
            values.append(value)
        return Superposition(values).set_pos(node.pos_start, node.pos_end)

    def visit_BinaryOperationNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        left = self.visit(node.left_node, symbol, support_chinese, father_call)
        if isinstance(left, Superposition):
            left = left.collapse()

        if node.operator_token.type == token.tokens.AND and not left.is_true():
            return Boolean(False).set_pos(node.pos_start, node.pos_end)
        if node.operator_token.type == token.tokens.OR and left.is_true():
            return Boolean(True).set_pos(node.pos_start, node.pos_end)

        right = self.visit(node.right_node, symbol, support_chinese, father_call)
        if isinstance(right, Superposition):
            right = right.collapse()

        if node.operator_token.type in (token.tokens.AND, token.tokens.OR):
            return Boolean(right.is_true()).set_pos(node.pos_start, node.pos_end)

        if node.operator_token.type == token.tokens.PLUS:
            result, error = left.add_to(right)
        elif node.operator_token.type == token.tokens.MINUS:
            result, error = left.sub_by(right)
        elif node.operator_token.type == token.tokens.MULTIPLY:
            result, error = left.mul_by(right)
        elif node.operator_token.type == token.tokens.DIVIDE:
            result, error = left.div_by(right)
        elif node.operator_token.type == token.tokens.POW:
            result, error = left.pow_by(right)
        elif node.operator_token.type == token.tokens.MOD:
            result, error = left.mod_by(right)
        elif node.operator_token.type == token.tokens.EQUAL:
            result, error = left.eq_to(right)
        elif node.operator_token.type == token.tokens.NOT_EQUAL:
            result, error = left.ne_to(right)
        elif node.operator_token.type == token.tokens.LESSER:
            result, error = left.lt_to(right)
        elif node.operator_token.type == token.tokens.GREATER:
            result, error = left.gt_to(right)
        elif node.operator_token.type == token.tokens.LESSER_EQUAL:
            result, error = left.lte_to(right)
        elif node.operator_token.type == token.tokens.GREATER_EQUAL:
            result, error = left.gte_to(right)
        else:
            raise Exception(f"No such binary operation '{node.operator_token}'")

        if error is not None:
            raise error.error
        return result.set_pos(node.pos_start, node.pos_end)

    def visit_UnaryOperationNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        if node.operator_token.type == token.tokens.MINUS:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            if isinstance(number, Superposition):
                number = number.collapse()
            number, error = number.mul_by(Integer(-1))
        elif node.operator_token.type == token.tokens.NOT:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            if isinstance(number, Superposition):
                number = number.collapse()
            number, error = Boolean(not number.is_true()), None
        else:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            if isinstance(number, Superposition):
                number = number.collapse()
            number, error = number.mul_by(Integer(1))

        if error is not None:
            raise error.error
        return number.set_pos(node.pos_start, node.pos_end)

    def visit_BreakNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> None:
        raise BreakSignal()

    def visit_ContinueNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> None:
        raise ContinueSignal()

    def visit_ReturnNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> None:
        if node.node_to_return:
            value = self.visit(
                node.node_to_return, symbol, support_chinese, father_call
            )

            if isinstance(value, Superposition):
                value = value.collapse()
        else:
            value = Boolean(None)

        raise ReturnSignal(value)

    def visit_ExecutableNode(
        self: Self, node: Any, symbol: Any, support_chinese: Any, father_call: Any
    ) -> Any:
        elements = node.element_nodes

        if not elements:
            return []
        if len(elements) == 1:
            return self.visit(elements[0], symbol, support_chinese, father_call)

        return [
            self.visit(element, symbol, support_chinese, father_call)
            for element in elements
        ]


BuiltinFunction.output = BuiltinFunction("output")
BuiltinFunction.readline = BuiltinFunction("readline")
BuiltinFunction.readline_cnkeyword = BuiltinFunction("readline_cnkeyword")
BuiltinFunction.output_cnkeyword = BuiltinFunction("output_cnkeyword")
BuiltinFunction.run = BuiltinFunction("run")
BuiltinFunction.run_cnkeyword = BuiltinFunction("run_cnkeyword")
BuiltinFunction.set_cache = BuiltinFunction("set_cache")
BuiltinFunction.set_cache_cnkeyword = BuiltinFunction("set_cache_cnkeyword")
BuiltinFunction.set_cache_size = BuiltinFunction("set_cache_size")
BuiltinFunction.set_cache_size_cnkeyword = BuiltinFunction("set_cache_size_cnkeyword")
BuiltinFunction.Integer = BuiltinFunction("Integer")
BuiltinFunction.Integer_cnkeyword = BuiltinFunction("Integer_cnkeyword")
BuiltinFunction.Float = BuiltinFunction("Float")
BuiltinFunction.Float_cnkeyword = BuiltinFunction("Float_cnkeyword")
BuiltinFunction.String = BuiltinFunction("String")
BuiltinFunction.String_cnkeyword = BuiltinFunction("String_cnkeyword")
BuiltinFunction.isinstance = BuiltinFunction("isinstance")
BuiltinFunction.isinstance_cnkeyword = BuiltinFunction("isinstance_cnkeyword")
BuiltinFunction.memory = BuiltinFunction("memory")
BuiltinFunction.memory_cnkeyword = BuiltinFunction("memory_cnkeyword")

SymbolTable_ = SymbolTable()
SymbolTable_.set("output", BuiltinFunction.output)
SymbolTable_.set("输出", BuiltinFunction.output_cnkeyword)
SymbolTable_.set("readline", BuiltinFunction.readline)
SymbolTable_.set("输入", BuiltinFunction.readline_cnkeyword)
SymbolTable_.set("run", BuiltinFunction.run)
SymbolTable_.set("运行", BuiltinFunction.run_cnkeyword)
SymbolTable_.set("set_cache", BuiltinFunction.set_cache)
SymbolTable_.set("设置缓存", BuiltinFunction.set_cache_cnkeyword)
SymbolTable_.set("set_cache_size", BuiltinFunction.set_cache_size)
SymbolTable_.set("设置缓存大小", BuiltinFunction.set_cache_size_cnkeyword)
SymbolTable_.set("Integer", BuiltinFunction.Integer)
SymbolTable_.set("整数", BuiltinFunction.Integer_cnkeyword)
SymbolTable_.set("Float", BuiltinFunction.Float)
SymbolTable_.set("小数", BuiltinFunction.Float_cnkeyword)
SymbolTable_.set("String", BuiltinFunction.String)
SymbolTable_.set("文本", BuiltinFunction.String_cnkeyword)
SymbolTable_.set("isinstance", BuiltinFunction.isinstance)
SymbolTable_.set("属于", BuiltinFunction.isinstance_cnkeyword)
SymbolTable_.set("memory", BuiltinFunction.memory)
SymbolTable_.set("内存", BuiltinFunction.memory_cnkeyword)


def run(
    syntax_: str,
    support_chinese_keyword: bool,
    quote_file: str,
    quote_module: str,
    symbol: Any = SymbolTable_,
    politeness_enabled: Any = None,
) -> RuntimeResult | exception.BaseExceptionForFC:

    decimal.getcontext().prec = DEFAULT_DECIMAL_PRECISION

    if politeness_enabled is None:
        politeness_enabled = POLITENESS_ENABLED

    error, ast_node = _parse_source(
        syntax_, support_chinese_keyword, quote_file, quote_module
    )
    if error is not None:
        return error
    if ast_node is None:
        return RuntimeResult().success(BaseNullCallBackButValue(None))

    try:
        interpreter_ = Interpreter()
        interpreter_.politeness_enabled = bool(politeness_enabled)
        value = interpreter_.visit(ast_node, symbol, support_chinese_keyword, None)
    except exception.BaseExceptionForFC as failure:
        return failure
    except (ReturnSignal, BreakSignal, ContinueSignal):
        value = BaseNullCallBackButValue(None)

    return RuntimeResult().success(value)
