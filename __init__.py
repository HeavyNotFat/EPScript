if __name__ == "__main__":
    import core
else:
    from . import core

import os

set_politeness = core.set_politeness
politeness_enabled = core.politeness_enabled


def escape_python(string: str):
    string = string.replace("True", "true").replace("False", "false").replace("None", "null")
    return string


def run(codes, politeness_enabled=None):
    if not codes.strip(): return  None
    result = core.interpret(codes, True, "<Stdio Console>", "<Built-In>",
                            politeness_enabled=politeness_enabled)
    if result is None: return None
    return result


def load(path, support_chinese=None):
    return core.bridge.load(path, support_chinese)


if __name__ == "__main__":
    os.system("color 0")
    try:
        while True:
            r = run(input(">>> "))
            if r is None: continue
            print(r)
    except (EOFError, KeyboardInterrupt):
        pass
    while True:
        print(run(input(">>> ")))

