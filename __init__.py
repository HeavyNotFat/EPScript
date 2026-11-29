import os

if __name__ == "__main__":
    import core
else:
    from . import core

set_politeness = core.set_politeness
politeness_enabled = core.politeness_enabled


def escape_python(string: str) -> str:
    string = (
        string.replace("True", "true").replace("False", "false").replace("None", "null")
    )
    return string


def run(codes: str, politeness_enabled: bool | None = None) -> str | None:
    if not codes.strip():
        return None
    result = core.interpret(
        codes,
        True,
        "<Stdio Console>",
        "<Built-In>",
        politeness_enabled=politeness_enabled,
    )
    if result is None:
        return None
    return result


def load(path: str, support_chinese: bool | None = None) -> core.bridge.Script:
    return core.bridge.load(path, support_chinese)


def main() -> None:
    if os.name == "nt":
        os.system("color 0")
    try:
        while True:
            result = run(input(">>> "))
            if result is None:
                continue
            print(result)
    except (EOFError, KeyboardInterrupt):
        return


if __name__ == "__main__":
    main()
