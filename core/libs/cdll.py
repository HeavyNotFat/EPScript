import ctypes


def load_dll(path):
    dll = ctypes.CDLL(path)
    return dll
