import argparse
import contextlib
import cProfile
import importlib
import io
import os
import pstats
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

exception = importlib.import_module("core.exception")
interpreter = importlib.import_module("core.interpreter")

CASES = {
    "fib(18)": """
function fib(n) {
    if (n < 2) {
        return n
    }
    return fib(n - 1) + fib(n - 2)
}
output(fib(18))
""",
    "for 20000": """
var total = 0
for i from 1 to 20000 {
    total = total + i
}
output(total)
""",
    "while 20000": """
var i = 0
var total = 0
while (i < 20000) {
    total = total + i
    i = i + 1
}
output(total)
""",
    "class 3000": """
class Counter {
    function init() {
        self.value = 0
    }

    function bump(n) {
        self.value = self.value + n
        return self.value
    }
}

var c = Counter()
for i from 1 to 3000 {
    c.bump(1)
}
output(c.value)
""",
    "string 2000": """
var text = ""
for i from 1 to 2000 {
    text = text + "x"
}
output(text[0:3])
""",
    "import x200": """
for i from 1 to 200 {
    from math import max
}
output(max(1, 2))
""",
}


def fresh_table() -> interpreter.SymbolTable:
    table = interpreter.SymbolTable()
    table.symbol_table.update(interpreter.SymbolTable_.symbol_table)
    return table


def run_once(source: str) -> interpreter.RuntimeResult:
    with contextlib.redirect_stdout(io.StringIO()):
        result = interpreter.run(source, False, "<bench>", "<module>", fresh_table())

    if isinstance(result, exception.BaseExceptionForFC):
        raise RuntimeError(result.as_string())
    if result.error is not None:
        raise RuntimeError(result.error.as_string())
    return result


def measure(source: str, rounds: int) -> float:
    run_once(source)
    times = []
    for _ in range(rounds):
        start = time.perf_counter()
        run_once(source)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def profile(source: str) -> None:
    profiler = cProfile.Profile()
    profiler.enable()
    run_once(source)
    profiler.disable()
    pstats.Stats(profiler).sort_stats("tottime").print_stats(20)


def main() -> None:
    argument_parser = argparse.ArgumentParser()
    argument_parser.add_argument("--rounds", type=int, default=5)
    argument_parser.add_argument("--profile", action="store_true")
    argument_parser.add_argument("--case", default="fib(18)")
    arguments = argument_parser.parse_args()

    os.chdir(ROOT)

    if arguments.profile:
        profile(CASES[arguments.case])
        return

    for name, source in CASES.items():
        elapsed = measure(source, arguments.rounds)
        print(f"{name:14s} {elapsed * 1000:9.2f} ms")


if __name__ == "__main__":
    main()
