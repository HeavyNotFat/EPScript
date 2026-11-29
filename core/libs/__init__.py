import os

LIBRARY_DIR = os.path.dirname(os.path.abspath(__file__))
LIBRARY_SUFFIXES = (".eps", ".epsc", ".py")


def locate(name: str) -> str | None:
    names = [name]
    if os.path.splitext(name)[1].lower() not in LIBRARY_SUFFIXES:
        names = [name + suffix for suffix in LIBRARY_SUFFIXES]

    for candidate in names:
        path = os.path.abspath(os.path.join(LIBRARY_DIR, candidate))
        if os.path.dirname(path) != LIBRARY_DIR:
            continue
        if os.path.isfile(path):
            return path
    return None
