from . import interpreter
from . import exception
from . import bridge
from . import cache


def set_politeness(enabled: bool):
    interpreter.POLITENESS_ENABLED = bool(enabled)


def politeness_enabled() -> bool:
    return interpreter.POLITENESS_ENABLED


def interpret(syntax: str, support_chinese_keyword: bool, quote_file: str, quote_module: str,
              politeness_enabled=None):
    interpreted = interpreter.run(syntax, support_chinese_keyword, quote_file, quote_module,
                                  politeness_enabled=politeness_enabled)
    if isinstance(interpreted, exception.BaseExceptionForFC): return interpreted.as_string()
    if hasattr(interpreted.value, "show_value"): return interpreted.value.show_value
    elif interpreted.value is None: return None
    else:
        if not hasattr(interpreted.value, "__iter__"):
            if isinstance(interpreted.value, interpreter.BaseNullCallBackButValue): return None
            else: return str(interpreted.value)
        result = []
        for value in interpreted.value:
            # 函数和类本身的返回值只是定义，没必要回显
            if isinstance(value, (interpreter.BaseNullCallBackButValue, interpreter.BaseFunction, interpreter.Class)):
                continue
            # 没写 return 的函数返回 null，语句级的结果也不回显
            if isinstance(value, interpreter.Boolean) and value.value == "null":
                continue
            result.append(str(value))
        if result:
            return '\n'.join(result)
        return None
