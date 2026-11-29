import time


def get_time() -> float:
    return time.time()


def get_ns_time() -> int:
    return time.time_ns()
