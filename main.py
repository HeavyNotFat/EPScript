import os

import core


if __name__ == "__main__":
    os.system("color 0")
    while True:
        codes = input("EPScript > ")
        if not codes.strip(): continue
        result = core.interpret(codes, True, "<Stdio Console>", "<Built-In>")
        if result is None: continue
        print(result)
