if __name__ == "__main__":
    import core
else:
    from . import core

import os


def escape_python(string: str):
    string = string.replace("True", "true").replace("False", "false").replace("None", "null")
    return string


def run(codes):
    if not codes.strip(): return  None
    result = core.interpret(codes, True, "<Stdio Console>", "<Built-In>")
    if result is None: return None
    return result


if __name__ == "__main__":
    os.system("color 0")
<<<<<<< HEAD
    try:
        while True:
            r = run(input(">>> "))
            if r is None: continue
            print(r)
    except (EOFError, KeyboardInterrupt):
        pass
=======
    while True:
        print(run(input(">>> ")))
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

