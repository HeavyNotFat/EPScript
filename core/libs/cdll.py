import ctypes


def load_dll(path: str) -> ctypes.CDLL:
    dll = ctypes.CDLL(path)
    return dll
