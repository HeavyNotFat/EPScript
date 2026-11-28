import os
import pathlib
import decimal
import traceback
from abc import abstractmethod

from .. import token
from .. import parser
from .. import exception
from .. import libs

# 正在加载的模块，用来拦住循环导入；解释器每个函数调用都会新建，只能放在模块层
IMPORT_STACK = []


class ControlFlowSignal(Exception):
    pass


class ReturnSignal(ControlFlowSignal):
    def __init__(self, value):
        self.value = value


class BreakSignal(ControlFlowSignal):
    pass


class ContinueSignal(ControlFlowSignal):
    pass


# (绝对路径, mtime, 大小, 是否中文) -> (语法错误或 None, AST 或 None)
PARSE_CACHE = {}

# memory() 分配到的下一个地址，只用来显示指针
MEMORY_TOP = 0


def compile_file(path, support_chinese, module_name):
    stat = os.stat(path)
    key = (os.path.abspath(path), stat.st_mtime_ns, stat.st_size, support_chinese)
    cached = PARSE_CACHE.get(key)
    if cached is not None:
        return key, cached

    with open(path, "r", encoding="utf-8") as handle:
        code = handle.read()

    error, tokens = token.Lexer(code, support_chinese, path, module_name).make_token()
    if error is not None:
        cached = (error, None)
    elif len(tokens) == 1:
        cached = (None, None)
    else:
        parsed = parser.Parser(tokens).parse()
        cached = (parsed.error, parsed.node)

    PARSE_CACHE[key] = cached
    return key, cached


class RuntimeResult:
    __slots__ = ("value", "error", "func_return_value", "loop_should_continue", "loop_should_break")

    def __init__(self):
        self.value = None
        self.error = None
        self.func_return_value = None
        self.loop_should_continue = False
        self.loop_should_break = False

    def reset(self):
        self.value = None
        self.error = None
        self.func_return_value = None
        self.loop_should_continue = False
        self.loop_should_break = False

    def register(self, res):
        self.error = res.error
        self.func_return_value = res.func_return_value
        self.loop_should_continue = res.loop_should_continue
        self.loop_should_break = res.loop_should_break
        return res.value

    def success(self, value):
        self.reset()
        self.value = value
        return self

    def success_return(self, value):
        self.reset()
        self.func_return_value = value
        return self

    def success_continue(self):
        self.reset()
        self.loop_should_continue = True
        return self

    def success_break(self):
        self.reset()
        self.loop_should_break = True
        return self

    def failure(self, error):
        self.reset()
        self.error = error
        return self

    def should_return(self):
        return (
                self.error or
                self.func_return_value or
                self.loop_should_continue or
                self.loop_should_break
        )


class SymbolTable:
    __slots__ = ("symbol_table", "parent", "is_module")

    def __init__(self, parent=None, is_module: bool = False):
        """
        Structure:
            {'name': attribute, 'class': [attribute, {<objects>}]}
        """
        self.symbol_table = {}
        self.parent = parent
        self.is_module = is_module

    def set(self, name, value):
        self.symbol_table[name] = value

    def get(self, name):
        table = self
        while table is not None:
            value = table.symbol_table.get(name)
            if value is not None:
                return value
            table = table.parent
        return None


class BaseDataStructure:
    __slots__ = ("child", "start_pos", "end_pos")

    def __init__(self, child):
        self.child = child
        self.start_pos = self.end_pos = None

    def add_to(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '+' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def sub_by(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '-' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def mul_by(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '*' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def div_by(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '/' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def pow_by(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '**' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def mod_by(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '%' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def eq_to(self, other):
        return Boolean(self.child.value == other.value).set_pos(self.child.start_pos, other.end_pos), None

    def ne_to(self, other):
        return Boolean(self.child.value != other.value).set_pos(self.child.start_pos, other.end_pos), None

    def gt_to(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '>' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def lt_to(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '<' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def gte_to(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '>=' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def lte_to(self, other):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, other.end_pos,
            f"Unsupported operator '<=' for '{type(self.child).__name__}' and '{type(other).__name__}'"))

    def sub_block(self, from_, to, step):
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            self.child.start_pos, self.child.end_pos,
            f"Unsupported operator sub-block for '{type(self.child).__name__}'"))

    @abstractmethod
    def is_true(self):
        return Boolean(None)

    def set_pos(self, start_pos=None, end_pos=None):
        self.start_pos = start_pos
        self.end_pos = end_pos

        return self


class BaseNullCallBackButValue(BaseDataStructure):
    __slots__ = ("value", "copy_value")

    def __init__(self, copy_value):
        super().__init__(self)
        self.value = None
        self.copy_value = copy_value

    def is_true(self):
        return False

    def __repr__(self):
        return "null"


class BaseFunction(BaseDataStructure):
    __slots__ = ("name",)

    def __init__(self, name):
        super().__init__(self)
        self.name = name or "<anonymous>"

    @staticmethod
    def generate_new_context(parent_symbol):
        new_symbol = SymbolTable(parent_symbol)
        return new_symbol

    def check_args(self, arg_names, args):
        if len(args) > len(arg_names):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"{len(args) - len(arg_names)} too many args passed into {self}",
            )

        if len(args) < len(arg_names):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"{len(arg_names) - len(args)} too few args passed into {self}",
            )

    @staticmethod
    def populate_args(arg_names, args, new_symbol):
        for i in range(len(args)):
            arg_name = arg_names[i]
            arg_value = args[i]
            new_symbol.set(arg_name, arg_value)

    def check_and_populate_args(self, arg_names, args, new_symbol):
        self.check_args(arg_names, args)
        self.populate_args(arg_names, args, new_symbol)

    def is_true(self):
        return True

    @abstractmethod
    def copy(self):
        pass


class Function(BaseFunction):
    __slots__ = ("value", "show_value", "body_node", "arg_names", "support_chinese", "father_call", "closure")

    def __init__(self, name, body_node, arg_names, support_chinese, father_call, closure=None):
        super().__init__(name)
        self.value = f"<Function {self.name} @ self>"
        self.show_value = None
        self.body_node = body_node
        self.arg_names = arg_names
        self.support_chinese = support_chinese
        self.father_call = father_call
        self.closure = closure

    def execute(self, args, parent_symbol):
        return self.execute_method(args, parent_symbol, None)

    def execute_method(self, args, parent_symbol, instance, owner_class=None):
        interpreter = Interpreter()
        interpreter.owner_class = owner_class
        # 模块里的函数按定义处的作用域找名字，否则导入后调不到同模块的其它函数
        exec_ctx = self.generate_new_context(self.closure if self.closure is not None else parent_symbol)

        self.check_and_populate_args(self.arg_names, args, exec_ctx)

        if instance is not None:
            # 两种关键字写法指向同一个实例，中文方言里就不用混着写 self
            exec_ctx.set("self", instance)
            exec_ctx.set("自身", instance)

            # super 从定义这个方法的类的父类开始找，而不是从实例的类开始
            proxy = SuperProxy(instance, owner_class.parent if owner_class is not None else None)
            exec_ctx.set("super", proxy)
            exec_ctx.set("父类", proxy)

        try:
            interpreter.visit(self.body_node, exec_ctx, self.support_chinese, self.father_call)
        except ReturnSignal as signal:
            return signal.value

        return Boolean(None)

    def copy(self):
        copy = Function(self.name, self.body_node, self.arg_names, self.support_chinese, self.father_call,
                        self.closure)
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def __repr__(self):
        return f"<Function {self.name} @ self>"


class Class(BaseDataStructure):
    __slots__ = ("name", "methods", "statics", "abstract_names", "parent", "value", "method_cache", "static_cache")

    def __init__(self, name, methods, parent=None, statics=None, abstract_names=None):
        super().__init__(self)
        self.name = name
        self.methods = methods
        self.statics = statics or {}
        self.abstract_names = abstract_names or set()
        self.parent = parent
        self.value = f"<Class {self.name}>"
        self.start_pos = self.end_pos = None
        # 类定义完就不再变，方法解析结果可以一直留着
        self.method_cache = {}
        self.static_cache = {}

    def find_method(self, name):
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

    def find_static(self, name):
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

    def missing_abstracts(self):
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
            if function is not None and owner is not None and name in owner.abstract_names:
                missing.append(name)
        return missing

    def execute(self, args, parent_symbol):
        missing = self.missing_abstracts()
        if missing:
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"'{self.name}' is abstract, '{missing[0]}' has no implementation")

        instance = ClassInstance(self)
        instance.set_pos(self.start_pos, self.end_pos)

        # 构造方法按名字找，找不到就沿父类往上找
        owner_group, initializer = self.find_method("init")
        if initializer is None:
            owner_group, initializer = self.find_method("初始化")

        if initializer is None:
            if args:
                raise exception.TypeErrorForFC(
                    self.start_pos, self.end_pos,
                    f"Class '{self.name}' takes no args, but {len(args)} were passed")
            return instance

        initializer.execute_method(args, parent_symbol, instance, owner_group)
        return instance

    def is_true(self):
        return True

    def copy(self):
        # 类是不可变的值，复制会把实例的 group 和符号表里的类变成两个对象，
        # isinstance 就认不出来了，所以直接返回自己
        return self

    def __repr__(self):
        return f"<Class {self.name}>"


class SuperProxy(BaseDataStructure):
    __slots__ = ("instance", "group", "value")

    def __init__(self, instance, group):
        super().__init__(self)
        self.instance = instance
        self.group = group
        self.value = f"<super of {instance.group.name}>"
        self.start_pos = self.end_pos = None

    def is_true(self):
        return True

    def copy(self):
        return SuperProxy(self.instance, self.group)

    def __repr__(self):
        return f"<super of {self.instance.group.name}>"


class ClassInstance(BaseDataStructure):
    __slots__ = ("group", "fields", "value")

    def __init__(self, group: Class):
        super().__init__(self)
        self.group = group
        self.fields = {}
        self.value = f"<{group.name} instance>"
        self.start_pos = self.end_pos = None

    def execute(self, args, parent_symbol):
        raise exception.TypeErrorForFC(
            self.start_pos, self.end_pos,
            f"'{self.group.name}' instance is not callable")

    def eq_to(self, other):
        # 同一个类的两个实例只是长得一样，不能算相等
        return Boolean(self is other).set_pos(self.start_pos, self.end_pos), None

    def ne_to(self, other):
        return Boolean(self is not other).set_pos(self.start_pos, self.end_pos), None

    def is_true(self):
        return True

    def copy(self):
        copy = ClassInstance(self.group)
        copy.fields = self.fields
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def __repr__(self):
        return f"<{self.group.name} instance>"


def stringify(value, parent_symbol):
    # 实例定义了 toString 就让它决定自己的文本形式
    if isinstance(value, ClassInstance):
        owner, method = value.group.find_method("toString")
        if method is None:
            owner, method = value.group.find_method("转文本")
        if method is not None:
            return str(method.execute_method([], parent_symbol, value, owner))
    return str(value)


class BuiltinFunction(BaseFunction):
    __slots__ = ("value",)

    def __init__(self, name):
        super().__init__(name)
        self.value = f"<Built-in Function {self.name} @ self>"

    def execute(self, args, parent_symbol):
        symbol = self.generate_new_context(parent_symbol)

        method_name = f'execute_{self.name}'
        method = getattr(self, method_name, self.no_visit_method)

        self.check_and_populate_args(method.arg_names, args, symbol)
        return method(symbol)

    def no_visit_method(self, symbol):
        raise Exception(f'No execute_{self.name} method defined')

    def execute_output(self, symbol):
        content = symbol.get('content')
        if isinstance(content, BaseNullCallBackButValue):
            return BaseNullCallBackButValue(Boolean(None))

        # 走 repr，Boolean 才会打印成 true/false 而不是内部的 1/0
        print(stringify(content, symbol))
        return BaseNullCallBackButValue(Boolean(None))
    execute_output.arg_names = ['content']

    def execute_output_cnkeyword(self, symbol):
        return self.execute_output(symbol)
    execute_output_cnkeyword.arg_names = ['content']

    def execute_readline(self, symbol):
        return String(input(symbol.get("content")))
    execute_readline.arg_names = ['content']

    def execute_readline_cnkeyword(self, symbol):
        return self.execute_readline(symbol)
    execute_readline_cnkeyword.arg_names = ['content']

    def execute_run(self, symbol):
        filename = symbol.get('filename')
        if not isinstance(filename, String):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'filename' must be 'String', not '{type(filename).__name__}'")
        filename = filename.value
        if not os.path.exists(filename):
            raise exception.FileNotFoundErrorForFC(
                self.start_pos, self.end_pos,
                f"File {filename} does not exist")
        with open(filename, 'r', encoding='utf-8') as f:
            code = f.read()

        interpreted_ = run(code, pathlib.Path(filename).suffix.lower() == ".epsc",
                           filename, self.start_pos.quote_module, symbol)
        if isinstance(interpreted_, exception.BaseExceptionForFC):
            raise exception.RuntimeErrorForFC(
                self.start_pos, self.end_pos,
                f"Failed to run script '{filename}'\n\n"
                f"\033[35mBecause\033[0m: \033[91m\n{interpreted_.as_string()}\033[0m"
            )
        return BaseNullCallBackButValue(None)
    execute_run.arg_names = ['filename']

    def execute_run_cnkeyword(self, symbol):
        return self.execute_run(symbol)
    execute_run_cnkeyword.arg_names = ['filename']

    def execute_Integer(self, symbol):
        try:
            return Integer(int(symbol.get('value').value))
        except (ValueError, TypeError):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'value' can not convert to 'Integer'")
    execute_Integer.arg_names = ['value']

    def execute_Integer_cnkeyword(self, symbol):
        return self.execute_Integer(symbol)
    execute_Integer_cnkeyword.arg_names = ['value']

    def execute_String(self, symbol):
        return String(stringify(symbol.get('value'), symbol))
    execute_String.arg_names = ['value']

    def execute_String_cnkeyword(self, symbol):
        return self.execute_String(symbol)
    execute_String_cnkeyword.arg_names = ['value']

    def execute_isinstance(self, symbol):
        value = symbol.get('value')
        group = symbol.get('class')
        if not isinstance(group, Class):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'class' must be 'Class', not '{type(group).__name__}'")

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
    execute_isinstance.arg_names = ['value', 'class']

    def execute_isinstance_cnkeyword(self, symbol):
        return self.execute_isinstance(symbol)
    execute_isinstance_cnkeyword.arg_names = ['value', 'class']

    def execute_Float(self, symbol):
        try:
            return Float(float(symbol.get('value').value), len(str(symbol.get('value').value)))
        except (ValueError, TypeError):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'value' can not convert to 'Float'")
    execute_Float.arg_names = ['value']

    def execute_Float_cnkeyword(self, symbol):
        return self.execute_Float(symbol)
    execute_Float_cnkeyword.arg_names = ['value']

    def execute_memory(self, symbol):
        global MEMORY_TOP

        size = symbol.get('size')
        if not isinstance(size, Integer):
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'size' must be 'Integer', not '{type(size).__name__}'")

        try:
            count = int(size.value)
        except ValueError:
            raise exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                "The argument 'size' must be a whole number")

        if count <= 0:
            raise exception.ValueErrorForFC(
                self.start_pos, self.end_pos,
                "Memory size must be greater than 0")

        block = MemoryBlock([Boolean(None) for _ in range(count)], MEMORY_TOP)
        MEMORY_TOP += count
        return Pointer(MemoryLocation(block, 0))
    execute_memory.arg_names = ['size']

    def execute_memory_cnkeyword(self, symbol):
        return self.execute_memory(symbol)
    execute_memory_cnkeyword.arg_names = ['size']

    def copy(self):
        copy = BuiltinFunction(self.name)
        copy.set_pos(self.start_pos, self.end_pos)
        return copy

    def is_chinese(self):
        return "_cnkeyword" in self.name

    def __repr__(self):
        return f"<Built-in function {self.name}>"


class Array(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self, element_nodes: list[BaseDataStructure]):
        super().__init__(self)
        self.value = element_nodes
        self.start_pos = self.end_pos = None

    def set_pos(self, pos_start: token.Position | None = None, pos_end: token.Position | None = None):
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def sub_block(self, from_, to, step):
        if not isinstance(from_, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'from_' must be 'Integer', not '{type(from_).__name__}'"))
        if to is not None and not isinstance(to, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'to' must be 'Integer', not '{type(to).__name__}'"))
        if step is not None and not isinstance(step, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'step' must be 'Integer', not '{type(step).__name__}'"))
        if hasattr(from_, "value"): from_ = int(from_.value)
        if hasattr(to, "value"): to = int(to.value)
        if hasattr(step, "value"): step = int(step.value)
        if step is None: step = 1
        if step == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(
                self.start_pos, self.end_pos,
                "Slice step can not be 0"))
        if to is None:
            # 只给起点时按下标取单个元素，越界要报 ValueErrorForFC，不能漏成 Python 的 IndexError
            if not -len(self.value) <= from_ < len(self.value):
                return None, RuntimeResult().failure(exception.ValueErrorForFC(
                    self.start_pos, self.end_pos,
                    f"Index {from_} is out of range for 'Array' of length {len(self.value)}"))
            return self.value[from_], None
        return Array(self.value[from_:to:step]), None

    def add_to(self, other):
        # 用新列表，别把左边那个数组改掉，否则 a + x 会顺手污染 a
        return Array(self.value + [other]), None

    def mul_by(self, other):
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'other' must be 'Integer', not '{type(other).__name__}'"))
        return Array(self.value * int(other.value)), None

    def is_true(self):
        return len(self.value) > 0

    # customize
    def append(self, other):
        self.value.append(other)
        return BaseNullCallBackButValue(None)

    def 添加(self, other):
        self.value.append(other)
        return BaseNullCallBackButValue(None)

    def __repr__(self):
        return f"[{', '.join([str(element) for element in self.value])}]"


class Boolean(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self, value: bool | None):
        super().__init__(self)
        if value is True:
            self.value = "1"
        elif value is False:
            self.value = "0"
        elif value is None:
            self.value = "null"
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(self, pos_start: token.Position | None = None, pos_end: token.Position | None = None):
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def eq_to(self, other):
        return Boolean(self.value == other.value).set_pos(self.start_pos, other.end_pos), None

    def is_true(self):
        if self.value == "0":
            return False
        else:
            return True

    def __repr__(self):
        if self.value == "1":
            return "true"
        elif self.value == "0":
            return "false"
        else:
            return "null"


class String(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self, value: str):
        super().__init__(self)
        self.value = value
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(self, pos_start: token.Position | None = None, pos_end: token.Position | None = None):
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def add_to(self, other):
        if not isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '+' for '{type(self).__name__}' and '{type(other).__name__}'"))
        return String(self.value + other.value).set_pos(self.start_pos, other.end_pos), None

    def mul_by(self, other):
        if isinstance(other, Integer):
            return String(self.value * int(other.value)).set_pos(self.start_pos, other.end_pos), None
        return None, RuntimeResult().failure(exception.TypeErrorForFC(
            other.start_pos, other.end_pos,
            f"Unsupported operator '*' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def sub_block(self, from_, to, step):
        if not isinstance(from_, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'from_' must be 'Integer', not '{type(from_).__name__}'"))
        if to is not None and not isinstance(to, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'to' must be 'Integer', not '{type(to).__name__}'"))
        if step is not None and not isinstance(step, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"The argument 'step' must be 'Integer', not '{type(step).__name__}'"))
        if hasattr(from_, "value"): from_ = int(from_.value)
        if hasattr(to, "value"): to = int(to.value)
        if hasattr(step, "value"): step = int(step.value)
        if step is None: step = 1
        if step == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(
                self.start_pos, self.end_pos,
                "Slice step can not be 0"))
        if to is None:
            if not -len(self.value) <= from_ < len(self.value):
                return None, RuntimeResult().failure(exception.ValueErrorForFC(
                    self.start_pos, self.end_pos,
                    f"Index {from_} is out of range for 'String' of length {len(self.value)}"))
            return String(self.value[from_]), None
        return String(self.value[from_:to:step]), None

    def is_true(self):
        return self.value != ""

    def __repr__(self):
        return f"{self.value}"


class Dict(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self):
        super().__init__(self)
        self.value = {}
        self.start_pos = self.end_pos = None

    def is_true(self):
        return len(self.value) > 0

    def sub_block(self, from_, to, step):
        if to is not None or step is not None:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                "Dictionary does not support slices"))

        if not isinstance(from_, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, self.end_pos,
                f"Dictionary key must be 'String', not '{type(from_).__name__}'"))

        if from_.value not in self.value:
            return None, RuntimeResult().failure(exception.NameErrorForFC(
                self.start_pos, self.end_pos,
                f"'{from_.value}' is not defined in dictionary"))

        return self.value[from_.value], None

    def _compare(self, other):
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

    def eq_to(self, other):
        equal, error = self._compare(other)
        if error is not None:
            return None, error
        return equal.set_pos(self.start_pos, other.end_pos), None

    def ne_to(self, other):
        equal, error = self._compare(other)
        if error is not None:
            return None, error
        return Boolean(not equal.is_true()).set_pos(self.start_pos, other.end_pos), None

    @staticmethod
    def _check_args(args, count, name, start_pos, end_pos):
        if len(args) != count:
            raise exception.TypeErrorForFC(
                start_pos, end_pos,
                f"Method '{name}' takes {count} arg(s), but {len(args)} were passed")

    @staticmethod
    def _check_key(value, start_pos, end_pos):
        if not isinstance(value, String):
            raise exception.TypeErrorForFC(
                start_pos, end_pos,
                f"Dictionary key must be 'String', not '{type(value).__name__}'")

    def call_method(self, name, args, start_pos, end_pos):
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
                    start_pos, end_pos,
                    f"Method '{name}' takes 1 or 2 arg(s), but {len(args)} were passed")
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
            start_pos, end_pos,
            f"Method '{name}' is not defined in Dictionary")

    def __repr__(self):
        pairs = [f'"{key}": {value}' for key, value in self.value.items()]
        return "{" + ", ".join(pairs) + "}"


class Integer(BaseDataStructure):
    __slots__ = ("value",)

    def __init__(self, value: int | str | decimal.Decimal):
        super().__init__(self)
        self.value = str(value)
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(self, pos_start: token.Position | None = None, pos_end: token.Position | None = None):
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def add_to(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '+' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) + decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def sub_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '-' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) - decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def mul_by(self, other) -> tuple:
        if isinstance(other, String):
            return String(int(self.value) * other.value).set_pos(self.start_pos, other.end_pos), None
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) * decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def div_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '/' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(other.start_pos, other.end_pos,
                                                   "Divide by zero (disagreed dividend is 0)"))
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) / decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def pow_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '**' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) ** decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def mod_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '%' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(other.start_pos, other.end_pos,
                                                   "Module by zero (disagreed module is 0)"))
        if isinstance(other, Float):
            decimal.getcontext().prec = other.prec
        return Integer(decimal.Decimal(self.value) % decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def eq_to(self, other):
        # 直接比字符串会让 1 == 1.0 为假，两个数字都转成 Decimal 再比
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) == decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        return super().eq_to(other)

    def ne_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) != decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        return super().ne_to(other)

    def gt_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) > decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '>' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def lt_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) < decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '<' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def gte_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) >= decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '>=' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def lte_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) <= decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '<=' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def is_true(self):
        if decimal.Decimal(self.value) == decimal.Decimal("0") or decimal.Decimal(self.value) == decimal.Decimal("0.0"):
            return False
        else:
            return True

    def __repr__(self):
        return f"{self.value}"


class Float(BaseDataStructure):
    __slots__ = ("value", "prec")

    def __init__(self, value: float | str | decimal.Decimal, prec: int):
        super().__init__(self)
        self.value = str(value)
        self.prec = prec
        self.start_pos = self.end_pos = None

        self.set_pos()

    def set_pos(self, pos_start: token.Position | None = None, pos_end: token.Position | None = None):
        self.start_pos = pos_start
        self.end_pos = pos_end
        return self

    def _calculate_prec(self, other):
        if isinstance(other, Float):
            decimal.getcontext().prec = max(self.prec, other.prec)
        else:
            decimal.getcontext().prec = self.prec

    def add_to(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '+' for '{type(self).__name__}' and '{type(other).__name__}'"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) + decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def sub_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '-' for '{type(self).__name__}' and '{type(other).__name__}'"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) - decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def mul_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '*' for '{type(self).__name__}' and '{type(other).__name__}'"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) * decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def div_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '/' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(other.start_pos, other.end_pos,
                                                   "Divide by zero (disagreed dividend is 0)"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) / decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def pow_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '**' for '{type(self).__name__}' and '{type(other).__name__}'"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) ** decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def mod_by(self, other) -> tuple:
        if isinstance(other, String):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '%' for '{type(self).__name__}' and '{type(other).__name__}'"))
        if decimal.Decimal(other.value) == 0:
            return None, RuntimeResult().failure(exception.ValueErrorForFC(other.start_pos, other.end_pos,
                                                   "Module by zero (disagreed module is 0)"))
        self._calculate_prec(other)
        return Integer(decimal.Decimal(self.value) % decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None

    def eq_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) == decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        return super().eq_to(other)

    def ne_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) != decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        return super().ne_to(other)

    def gt_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) > decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '>' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def gte_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) >= decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '>=' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def lt_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) < decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '<' for '{type(self).__name__}' and '{type(other).__name__}'"))

    def lte_to(self, other):
        if isinstance(other, Float) or isinstance(other, Integer):
            return Boolean(decimal.Decimal(self.value) <= decimal.Decimal(other.value)).set_pos(self.start_pos, other.end_pos), None
        else:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                other.start_pos, other.end_pos,
                f"Unsupported operator '<=' for '{type(self).__name__}' and '{type(other).__name__}'"
            ))

    def is_true(self):
        if decimal.Decimal(self.value) == decimal.Decimal("0") or decimal.Decimal(self.value) == decimal.Decimal("0.0"):
            return False
        else:
            return True

    def __repr__(self):
        return f"{self.value}"


class MemoryBlock:
    __slots__ = ("cells", "base")

    def __init__(self, cells, base):
        self.cells = cells
        self.base = base


class VariableLocation:
    __slots__ = ("symbol", "name")

    def __init__(self, symbol, name):
        self.symbol = symbol
        self.name = name

    def read(self):
        return self.symbol.symbol_table[self.name]

    def write(self, value):
        self.symbol.set(self.name, value)

    def __eq__(self, other):
        return isinstance(other, VariableLocation) and self.symbol is other.symbol and self.name == other.name

    def __hash__(self):
        return hash((id(self.symbol), self.name))

    def __repr__(self):
        return f"to '{self.name}'"


class MemoryLocation:
    __slots__ = ("block", "index")

    def __init__(self, block, index):
        self.block = block
        self.index = index

    def read(self):
        return self.block.cells[self.index]

    def write(self, value):
        self.block.cells[self.index] = value

    def __eq__(self, other):
        return isinstance(other, MemoryLocation) and self.block is other.block and self.index == other.index

    def __hash__(self):
        return hash((id(self.block), self.index))

    def __repr__(self):
        return str(self.block.base + self.index)


class Pointer(BaseDataStructure):
    __slots__ = ("location", "value")

    def __init__(self, location):
        super().__init__(self)
        self.location = location
        self.value = f"<pointer {location!r}>"
        self.start_pos = self.end_pos = None

    def is_true(self):
        return True

    def add_to(self, other) -> tuple:
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                f"Unsupported operator '+' for 'Pointer' and '{type(other).__name__}'"))
        if not isinstance(self.location, MemoryLocation):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                "A pointer to a variable can not be moved"))

        try:
            index = self.location.index + int(other.value)
        except ValueError:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                "A pointer can only move by an integer"))

        if not 0 <= index < len(self.location.block.cells):
            return None, RuntimeResult().failure(exception.ValueErrorForFC(
                self.start_pos, other.end_pos,
                "Pointer is out of range"))

        return Pointer(MemoryLocation(self.location.block, index)).set_pos(self.start_pos, other.end_pos), None

    def sub_by(self, other) -> tuple:
        if not isinstance(other, Integer):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                f"Unsupported operator '-' for 'Pointer' and '{type(other).__name__}'"))
        try:
            delta = int(other.value)
        except ValueError:
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                "A pointer can only move by an integer"))

        if not isinstance(self.location, MemoryLocation):
            return None, RuntimeResult().failure(exception.TypeErrorForFC(
                self.start_pos, other.end_pos,
                "A pointer to a variable can not be moved"))

        index = self.location.index - delta
        if not 0 <= index < len(self.location.block.cells):
            return None, RuntimeResult().failure(exception.ValueErrorForFC(
                self.start_pos, other.end_pos,
                "Pointer is out of range"))

        return Pointer(MemoryLocation(self.location.block, index)).set_pos(self.start_pos, other.end_pos), None

    def eq_to(self, other):
        equal = isinstance(other, Pointer) and self.location == other.location
        return Boolean(equal).set_pos(self.start_pos, other.end_pos), None

    def ne_to(self, other):
        equal = isinstance(other, Pointer) and self.location == other.location
        return Boolean(not equal).set_pos(self.start_pos, other.end_pos), None

    def __repr__(self):
        return self.value


class Interpreter:
    owner_class = None
    # 节点类型到 visit_* 函数的缓存，避免每个节点都拼字符串再 getattr
    _visitors = {}

    def visit(self, node, symbol: SymbolTable, support_chinese: bool, father_call: BaseDataStructure | None):
        node_type = type(node)
        method = self._visitors.get(node_type)
        if method is None:
            method = getattr(type(self), f"visit_{node_type.__name__}", type(self).no_visit_node)
            self._visitors[node_type] = method
        try:
            return method(self, node, symbol, support_chinese, father_call)
        except (ReturnSignal, BreakSignal, ContinueSignal):
            raise
        except exception.BaseExceptionForFC:
            raise
        except decimal.Overflow:
            raise exception.OverflowErrorForFC(
                node.pos_start, node.pos_end,
                "Number too large to calculate")
        except Exception as e:
            raise exception.ProgramInternalBugErrorForFC(
                node.pos_start, node.pos_end,
                f"Program when interpreting raised an error: \033[1;32;40m{type(e).__name__}: {e}\033[0m\n\n"
                f"\033[35mHere is details\033[0m: \n\033[91m{traceback.format_exc()}\033[0m\n"
                f"\033[35mNoticeWarning\033[0m: "
                f"\033[93mThis error meant that your code might be right, but language you using cores raised an error.\033[0m")

    def no_visit_node(self, node, *_):
        raise Exception(f"No visit_{type(node).__name__} method include in Interpreter")

    def can_touch_private(self, instance):
        # 下划线开头的成员只给同一条继承链上的类用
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

    # 语法
    def visit_VarAssignNode(self, node, symbol, support_chinese, father_call):
        evaluated_value = self.visit(node.var_value_node, symbol, support_chinese, father_call)
        if isinstance(evaluated_value, BaseNullCallBackButValue):
            evaluated_value = evaluated_value.copy_value

        if node.is_reassignment and symbol.get(node.var_name_token.value) is None:
            raise exception.NameErrorForFC(node.var_name_token.pos_start, node.var_name_token.pos_end,
                                           f"'{node.var_name_token.value}' is not defined")

        symbol.set(node.var_name_token.value, evaluated_value)
        return BaseNullCallBackButValue(evaluated_value)

    def visit_VarAccessNode(self, node, symbol, support_chinese, father_call):
        before_node = node
        if father_call is not None:
            node = father_call

        # 热路径，查找内联，省掉 SymbolTable.get 的递归
        name = node.var_name_token.value
        table = symbol
        while table is not None:
            symbol_value = table.symbol_table.get(name)
            if symbol_value is not None:
                return symbol_value
            table = table.parent

        raise exception.NameErrorForFC(before_node.var_name_token.pos_start, before_node.var_name_token.pos_end,
                                       f"'{name}' is not defined")

    def visit_AddressNode(self, node, symbol, support_chinese, father_call):
        name = node.var_access_node.var_name_token.value
        table = symbol
        while table is not None:
            if name in table.symbol_table:
                return Pointer(VariableLocation(table, name)).set_pos(node.pos_start, node.pos_end)
            table = table.parent

        raise exception.NameErrorForFC(
            node.var_access_node.pos_start, node.var_access_node.pos_end,
            f"'{name}' is not defined")

    def visit_DerefNode(self, node, symbol, support_chinese, father_call):
        pointer = self.visit(node.pointer_node, symbol, support_chinese, father_call)
        if not isinstance(pointer, Pointer):
            raise exception.TypeErrorForFC(
                node.pos_start, node.pos_end,
                f"The value is not a pointer, it is '{type(pointer).__name__}'")
        return pointer.location.read().set_pos(node.pos_start, node.pos_end)

    def visit_PointerAssignNode(self, node, symbol, support_chinese, father_call):
        pointer = self.visit(node.pointer_node, symbol, support_chinese, father_call)
        if not isinstance(pointer, Pointer):
            raise exception.TypeErrorForFC(
                node.pos_start, node.pos_end,
                f"The value is not a pointer, it is '{type(pointer).__name__}'")

        value = self.visit(node.value_node, symbol, support_chinese, father_call)
        if isinstance(value, BaseNullCallBackButValue):
            value = value.copy_value

        pointer.location.write(value)
        return BaseNullCallBackButValue(value)

    @staticmethod
    def locate_module(package, quote_file):
        suffix = os.path.splitext(package)[1].lower()
        if suffix in (".eps", ".epsc"):
            names = [package]
        elif suffix == ".py":
            # 本地不认 .py，Python 库只从 core/libs 里取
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

        # 本地没找到才去内置库，同名文件可以盖掉内置库
        library = libs.locate(package)
        if library is not None:
            return library, tried

        tried.append(f"<built-in>/{package}")
        return None, tried

    @staticmethod
    def bind_imported_names(node, symbol, module_symbol, module_name):
        for name_token, alias_token in node.module_names:
            # 只认模块自己那张表，别把内置函数当成导出的名字
            value = module_symbol.symbol_table.get(name_token.value)
            if value is None:
                raise exception.NameErrorForFC(
                    name_token.pos_start, name_token.pos_end,
                    f"'{name_token.value}' is not defined in module '{module_name}'")
            symbol.set((alias_token or name_token).value, value)

    def visit_ImportNode(self, node, symbol, support_chinese, father_call):
        path, tried = self.locate_module(node.package_token.value, node.pos_start.quote_file)
        if path is None:
            raise exception.FileNotFoundErrorForFC(
                node.package_token.pos_start, node.package_token.pos_end,
                f"Module '{node.package_token.value}' does not exist, tried "
                + ", ".join(f"'{item}'" for item in tried))

        module_name = os.path.splitext(os.path.basename(path))[0]

        if path.lower().endswith(".py"):
            # bridge 反过来要用解释器的值类型，放到调用时导入才不会循环
            from .. import bridge
            try:
                module_symbol = bridge.load_library(path, symbol)
            except Exception as error:
                raise exception.RuntimeErrorForFC(
                    node.pos_start, node.pos_end,
                    f"Failed to load library '{module_name}'\n\n"
                    f"\033[35mBecause\033[0m: \033[91m\n{type(error).__name__}: {error}\033[0m")
        else:
            support_chinese_module = path.lower().endswith(".epsc")
            key, (parse_error, ast_node) = compile_file(path, support_chinese_module, module_name)
            if key in IMPORT_STACK:
                raise exception.RuntimeErrorForFC(
                    node.pos_start, node.pos_end,
                    f"Circular import of module '{module_name}'")

            if parse_error is not None:
                raise exception.RuntimeErrorForFC(
                    node.pos_start, node.pos_end,
                    f"Failed to import module '{module_name}'\n\n"
                    f"\033[35mBecause\033[0m: \033[91m\n{parse_error.as_string()}\033[0m")

            # 模块表挂在当前作用域下面，和 run 一样能读导入方的名字，自己声明的名字留在表里
            module_symbol = SymbolTable(symbol, is_module=True)
            IMPORT_STACK.append(key)
            try:
                if ast_node is not None:
                    try:
                        Interpreter().visit(ast_node, module_symbol, support_chinese_module, None)
                    except (ReturnSignal, BreakSignal, ContinueSignal):
                        pass
                    except exception.BaseExceptionForFC as failure:
                        raise exception.RuntimeErrorForFC(
                            node.pos_start, node.pos_end,
                            f"Failed to import module '{module_name}'\n\n"
                            f"\033[35mBecause\033[0m: \033[91m\n{failure.as_string()}\033[0m")
            finally:
                IMPORT_STACK.pop()

        self.bind_imported_names(node, symbol, module_symbol, module_name)
        return BaseNullCallBackButValue(None)

    def visit_IfNode(self, node, symbol, support_chinese, father_call):
        for condition, expression, should_return_null in node.cases:
            if self.visit(condition, symbol, support_chinese, father_call).is_true():
                value = self.visit(expression, symbol, support_chinese, father_call)
                return Boolean(None) if should_return_null else value

        if node.else_case:
            expr, should_return_null = node.else_case
            value = self.visit(expr, symbol, support_chinese, father_call)
            return Boolean(None) if should_return_null else value

        return BaseNullCallBackButValue(None)

    def visit_FunctionDefineNode(self, node, symbol, support_chinese, father_call):
        func_name = node.var_name_token.value if node.var_name_token else None
        body_node = node.body_node
        arg_names = [arg_name.value for arg_name in node.arg_name_tokens]
        func_value = Function(func_name, body_node, arg_names, support_chinese, father_call,
                              symbol if symbol.is_module else None
                              ).set_pos(node.pos_start, node.pos_end)

        if node.var_name_token:
            symbol.set(func_name, func_value)

        return func_value

    def visit_ClassDefineNode(self, node, symbol, support_chinese, father_call):
        parent = None
        if node.parent_node is not None:
            parent_value = self.visit(node.parent_node, symbol, support_chinese, father_call)
            if not isinstance(parent_value, Class):
                raise exception.TypeErrorForFC(
                    node.parent_node.pos_start, node.parent_node.pos_end,
                    f"Can not inherit from '{type(parent_value).__name__}'")
            parent = parent_value

        methods = {}
        statics = {}
        abstract_names = set()
        for modifier, method_node in node.method_nodes:
            method_name = method_node.var_name_token.value
            function = Function(
                method_name, method_node.body_node,
                [arg_name.value for arg_name in method_node.arg_name_tokens],
                support_chinese, father_call, symbol if symbol.is_module else None
            ).set_pos(method_node.pos_start, method_node.pos_end)

            if modifier == "static":
                statics[method_name] = function
            else:
                methods[method_name] = function
                if modifier == "abstract":
                    abstract_names.add(method_name)

        class_name = node.class_name_token.value
        class_value = Class(class_name, methods, parent, statics, abstract_names
                            ).set_pos(node.pos_start, node.pos_end)
        symbol.set(class_name, class_value)

        return class_value

    def visit_AttributeAssignNode(self, node, symbol, support_chinese, father_call):
        owner = self.visit(node.object_node, symbol, support_chinese, father_call)
        if not isinstance(owner, ClassInstance):
            raise exception.TypeErrorForFC(
                node.pos_start, node.pos_end,
                f"Can not set attribute on '{type(owner).__name__}'")

        attribute_name = node.attribute_name_token.value
        if attribute_name.startswith("_") and not self.can_touch_private(owner):
            raise exception.NameErrorForFC(
                node.pos_start, node.pos_end,
                f"'{attribute_name}' is private to '{owner.group.name}'")

        evaluated_value = self.visit(node.value_node, symbol, support_chinese, father_call)
        if isinstance(evaluated_value, BaseNullCallBackButValue):
            evaluated_value = evaluated_value.copy_value

        owner.fields[attribute_name] = evaluated_value
        return BaseNullCallBackButValue(evaluated_value)

    def call_value_method(self, owner, call_node, symbol, support_chinese):
        method_name = call_node.node_to_call.var_name_token.value
        args = [self.visit(arg_node, symbol, support_chinese, None)
                for arg_node in call_node.arg_nodes]

        if isinstance(owner, ClassInstance):
            owner_group, method = owner.group.find_method(method_name)
            if method is None:
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is not defined in '{owner.group.name}'")

            if method_name.startswith("_") and not self.can_touch_private(owner):
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is private to '{owner.group.name}'")

            return method.execute_method(args, symbol, owner, owner_group)

        if isinstance(owner, Class):
            owner_group, static = owner.find_static(method_name)
            if static is None:
                if owner.find_method(method_name)[1] is not None:
                    raise exception.TypeErrorForFC(
                        call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                        f"'{method_name}' is an instance method of '{owner.name}', call it on an instance")
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                    f"Static method '{method_name}' is not defined in '{owner.name}'")

            return static.execute_method(args, symbol, None)

        if isinstance(owner, SuperProxy):
            owner_group, method = owner.group.find_method(method_name) if owner.group is not None else (None, None)
            if method is None:
                raise exception.NameErrorForFC(
                    call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                    f"Method '{method_name}' is not defined in the parent of '{owner.instance.group.name}'")

            return method.execute_method(args, symbol, owner.instance, owner_group)

        if isinstance(owner, Dict):
            return owner.call_method(method_name, args,
                                     call_node.node_to_call.pos_start, call_node.node_to_call.pos_end)

        # Python 对象自己负责参数和返回值转换
        if hasattr(owner, "call_attribute"):
            return owner.call_attribute(method_name, args, call_node.pos_start, call_node.pos_end)

        if not hasattr(owner, method_name):
            raise exception.NameErrorForFC(
                call_node.node_to_call.pos_start, call_node.node_to_call.pos_end,
                f"Method '{method_name}' is not defined.")

        method = getattr(owner, method_name)
        try:
            return method(*args)
        except TypeError:
            # 这些方法没有参数表，只能靠异常判断个数不对
            raise exception.TypeErrorForFC(
                call_node.pos_start, call_node.pos_end,
                f"Method '{method_name}' does not take {len(args)} arg(s)"
            )

    def visit_ClassCallNode(self, node, symbol, support_chinese, father_call):
        # 点号左边先算出一个值，后面每段都在这个值上继续取，链式调用才连得起来
        owner = self.visit(node.father_token_call, symbol, support_chinese, father_call)

        for child_node in node.child_nodes:
            if isinstance(child_node, parser.nodes.VarAccessNode):
                if isinstance(owner, ClassInstance):
                    field_name = child_node.var_name_token.value
                    if field_name not in owner.fields:
                        raise exception.NameErrorForFC(
                            child_node.pos_start, child_node.pos_end,
                            f"'{field_name}' is not defined in '{owner.group.name}'")

                    if field_name.startswith("_") and not self.can_touch_private(owner):
                        raise exception.NameErrorForFC(
                            child_node.pos_start, child_node.pos_end,
                            f"'{field_name}' is private to '{owner.group.name}'")

                    owner = owner.fields[field_name]
                    continue

                # Python 对象的属性交给兼容层去取，取回来还是 EPScript 值
                if hasattr(owner, "get_attribute"):
                    try:
                        owner = owner.get_attribute(child_node.var_name_token.value)
                    except AttributeError:
                        raise exception.NameErrorForFC(
                            child_node.pos_start, child_node.pos_end,
                            f"'{child_node.var_name_token.value}' is not defined on {owner!r}")
                continue

            if isinstance(child_node, parser.nodes.FunctionCallNode):
                owner = self.call_value_method(owner, child_node, symbol, support_chinese)
                continue

            if isinstance(child_node, parser.nodes.IndexNode):
                owner = self.apply_index(owner, child_node, symbol, support_chinese, father_call)
                continue

            raise exception.SyntaxErrorForFC(
                child_node.pos_start, child_node.pos_end,
                "Invalid syntax")

        return owner

    def visit_FunctionCallNode(self, node, symbol, support_chinese, father_call):
        value_to_call = self.visit(node.node_to_call, symbol, support_chinese, father_call)
        if isinstance(value_to_call, BuiltinFunction):
            if not support_chinese and value_to_call.is_chinese():
                raise exception.NameErrorForFC(
                    node.node_to_call.pos_start, node.node_to_call.pos_end,
                    f"{node.node_to_call.var_name_token.value} is not defined.")

        value_to_call = value_to_call.copy().set_pos(node.pos_start, node.pos_end)
        args = [self.visit(arg_node, symbol, support_chinese, father_call)
                for arg_node in node.arg_nodes]

        return_value = value_to_call.execute(args, symbol)
        return return_value.set_pos(node.pos_start, node.pos_end)

    def visit_ForNode(self, node, symbol, support_chinese, father_call):
        var_name = node.var_name_token.value
        start_value = self.visit(node.start_value_node, symbol, support_chinese, father_call)
        if not isinstance(start_value, Integer):
            raise exception.TypeErrorForFC(
                node.start_value_node.pos_start, node.start_value_node.pos_end,
                f"Loop start must be 'Integer', not '{type(start_value).__name__}'")

        end_value = self.visit(node.end_value_node, symbol, support_chinese, father_call)
        if not isinstance(end_value, Integer):
            raise exception.TypeErrorForFC(
                node.end_value_node.pos_start, node.end_value_node.pos_end,
                f"Loop end must be 'Integer', not '{type(end_value).__name__}'")

        if node.step_value_node:
            step_value = self.visit(node.step_value_node, symbol, support_chinese, father_call)
            if not isinstance(step_value, Integer):
                raise exception.TypeErrorForFC(
                    node.step_value_node.pos_start, node.step_value_node.pos_end,
                    f"Loop step must be 'Integer', not '{type(step_value).__name__}'")
            if int(step_value.value) == 0:
                raise exception.ValueErrorForFC(
                    node.step_value_node.pos_start, node.step_value_node.pos_end,
                    "Loop step can not be 0")
        else:
            step_value = Integer(1)

        for i in range(int(start_value.value), int(end_value.value) + int(step_value.value),
                       int(step_value.value)):
            symbol.set(var_name, Integer(i))
            try:
                self.visit(node.body_node, symbol, support_chinese, father_call)
            except ContinueSignal:
                continue
            except BreakSignal:
                break

        return BaseNullCallBackButValue(None)

    def visit_WhileNode(self, node, symbol, support_chinese, father_call):
        while True:
            if not self.visit(node.condition_node, symbol, support_chinese, father_call).is_true():
                break

            try:
                self.visit(node.body_node, symbol, support_chinese, father_call)
            except ContinueSignal:
                continue
            except BreakSignal:
                break

        return BaseNullCallBackButValue(None)

    # 语法糖
    def apply_index(self, value, index_node, symbol, support_chinese, father_call):
        indexes = [self.visit(item, symbol, support_chinese, father_call)
                   for item in index_node.index_nodes]
        from_index = indexes[0]
        to_index = indexes[1] if len(indexes) > 1 else None
        step_index = indexes[2] if len(indexes) > 2 else None

        result, error = value.sub_block(from_index, to_index, step_index)
        if error is not None:
            raise error.error
        return result.set_pos(index_node.pos_start, index_node.pos_end)

    def visit_SubBlockNode(self, node, symbol, support_chinese, father_call):
        value = self.visit(node.element_nodes, symbol, support_chinese, father_call)
        from_index_token = self.visit(node.from_index_token, symbol, support_chinese, father_call)
        to_index_token = self.visit(node.to_index_token, symbol, support_chinese, father_call) \
            if node.to_index_token else None
        step_token_token = self.visit(node.step_token_token, symbol, support_chinese, father_call) \
            if node.step_token_token else None

        result, error = value.sub_block(from_index_token, to_index_token, step_token_token)
        if error is not None:
            raise error.error
        return result.set_pos(node.pos_start, node.pos_end)

    def visit_SubscriptAssignNode(self, node, symbol, support_chinese, father_call):
        target = self.visit(node.target_node, symbol, support_chinese, father_call)
        if not isinstance(target, Dict):
            raise exception.TypeErrorForFC(
                node.pos_start, node.pos_end,
                f"Can not assign to a subscript of '{type(target).__name__}'")

        key_node = node.index_nodes[0]
        key = self.visit(key_node, symbol, support_chinese, father_call)
        if not isinstance(key, String):
            raise exception.TypeErrorForFC(
                key_node.pos_start, key_node.pos_end,
                f"Dictionary key must be 'String', not '{type(key).__name__}'")

        value = self.visit(node.value_node, symbol, support_chinese, father_call)
        if isinstance(value, BaseNullCallBackButValue):
            value = value.copy_value

        target.value[key.value] = value
        return BaseNullCallBackButValue(value)

    def visit_BooleanNode(self, node, symbol, support_chinese, father_call):
        return Boolean(node.boolean).set_pos(node.pos_start, node.pos_end)

    def visit_StringNode(self, node, symbol, support_chinese, father_call):
        return String(node.token.value).set_pos(node.pos_start, node.pos_end)

    def visit_IntegerNode(self, node, symbol, support_chinese, father_call):
        return Integer(node.token.value).set_pos(node.pos_start, node.pos_end)

    def visit_FloatNode(self, node, symbol, support_chinese, father_call):
        return Float(node.token.value, node.prec).set_pos(node.pos_start, node.pos_end)

    def visit_ArrayNode(self, node, symbol, support_chinese, father_call):
        elements = [self.visit(element, symbol, support_chinese, father_call)
                    for element in node.element_nodes]
        return Array(elements).set_pos(node.pos_start, node.pos_end)

    def visit_DictNode(self, node, symbol, support_chinese, father_call):
        result = Dict()
        for key_node, value_node in node.pairs:
            key = self.visit(key_node, symbol, support_chinese, father_call)
            if not isinstance(key, String):
                raise exception.TypeErrorForFC(
                    key_node.pos_start, key_node.pos_end,
                    f"Dictionary key must be 'String', not '{type(key).__name__}'")

            value = self.visit(value_node, symbol, support_chinese, father_call)
            if isinstance(value, BaseNullCallBackButValue):
                value = value.copy_value
            result.value[key.value] = value

        return result.set_pos(node.pos_start, node.pos_end)

    def visit_BinaryOperationNode(self, node, symbol, support_chinese, father_call):
        left = self.visit(node.left_node, symbol, support_chinese, father_call)

        # and / or 先看左边，结果定得下来就不算右边
        if node.operator_token.type == token.tokens.AND and not left.is_true():
            return Boolean(False).set_pos(node.pos_start, node.pos_end)
        if node.operator_token.type == token.tokens.OR and left.is_true():
            return Boolean(True).set_pos(node.pos_start, node.pos_end)

        right = self.visit(node.right_node, symbol, support_chinese, father_call)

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

    def visit_UnaryOperationNode(self, node, symbol, support_chinese, father_call):
        if node.operator_token.type == token.tokens.MINUS:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            number, error = number.mul_by(Integer(-1))
        elif node.operator_token.type == token.tokens.NOT:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            number, error = Boolean(not number.is_true()), None
        else:
            number = self.visit(node.node, symbol, support_chinese, father_call)
            number, error = number.mul_by(Integer(1))

        if error is not None:
            raise error.error
        return number.set_pos(node.pos_start, node.pos_end)

    def visit_BreakNode(self, node, symbol, support_chinese, father_call):
        raise BreakSignal()

    def visit_ContinueNode(self, node, symbol, support_chinese, father_call):
        raise ContinueSignal()

    def visit_ReturnNode(self, node, symbol, support_chinese, father_call):
        if node.node_to_return:
            value = self.visit(node.node_to_return, symbol, support_chinese, father_call)
        else:
            value = Boolean(None)

        raise ReturnSignal(value)

    def visit_ExecutableNode(self, node, symbol, support_chinese, father_call):
        elements = node.element_nodes

        if not elements:
            return []
        if len(elements) == 1:
            return self.visit(elements[0], symbol, support_chinese, father_call)

        return [self.visit(element, symbol, support_chinese, father_call)
                for element in elements]


# 内置函数
BuiltinFunction.output = BuiltinFunction("output")
BuiltinFunction.readline = BuiltinFunction("readline")
BuiltinFunction.readline_cnkeyword =BuiltinFunction("readline_cnkeyword")
BuiltinFunction.output_cnkeyword = BuiltinFunction("output_cnkeyword")
BuiltinFunction.run = BuiltinFunction("run")
BuiltinFunction.run_cnkeyword = BuiltinFunction("run_cnkeyword")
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


def run(syntax_: str, support_chinese_keyword: bool,
              quote_file: str, quote_module: str, symbol=SymbolTable_
        ) -> RuntimeResult | exception.BaseExceptionForFC:
    error, tokens = token.Lexer(syntax_, support_chinese_keyword, quote_file, quote_module).make_token()

    if len(tokens) == 1: return RuntimeResult().success(BaseNullCallBackButValue(None))
    if error: return error

    parser_ = parser.Parser(tokens)
    ast = parser_.parse()
    if ast.error: return ast.error

    try:
        value = Interpreter().visit(ast.node, symbol, support_chinese_keyword, None)
    except exception.BaseExceptionForFC as failure:
        return failure
    except (ReturnSignal, BreakSignal, ContinueSignal):
        value = BaseNullCallBackButValue(None)

    return RuntimeResult().success(value)
