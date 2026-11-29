from . import bridge as bridge
from . import cache as cache
from . import exception, interpreter


def set_politeness(enabled: bool) -> None:
    interpreter.POLITENESS_ENABLED = bool(enabled)


def politeness_enabled() -> bool:
    return interpreter.POLITENESS_ENABLED


def interpret(
    syntax: str,
    support_chinese_keyword: bool,
    quote_file: str,
    quote_module: str,
    politeness_enabled: bool | None = None,
) -> str | None:
    interpreted = interpreter.run(
        syntax,
        support_chinese_keyword,
        quote_file,
        quote_module,
        politeness_enabled=politeness_enabled,
    )
    if isinstance(interpreted, exception.BaseExceptionForFC):
        return interpreted.as_string()
    if hasattr(interpreted.value, "show_value"):
        return interpreted.value.show_value
    elif interpreted.value is None:
        return None
    else:
        if not hasattr(interpreted.value, "__iter__"):
            if isinstance(interpreted.value, interpreter.BaseNullCallBackButValue):
                return None
            else:
                return str(interpreted.value)
        result = []
        for value in interpreted.value:
            if isinstance(
                value,
                (
                    interpreter.BaseNullCallBackButValue,
                    interpreter.BaseFunction,
                    interpreter.Class,
                ),
            ):
                continue

            if isinstance(value, interpreter.Boolean) and value.value == "null":
                continue
            result.append(str(value))
        if result:
            return "\n".join(result)
        return None
