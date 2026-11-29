import json
import os
from collections import OrderedDict
from typing import Any

CACHE_VERSION = 1

CACHE_PATH = os.path.abspath(
    os.environ.get("EPSCRIPT_CACHE_PATH") or ".epscript_cache.json"
)

MAX_SIZE = 4096
ENABLED = True
_LOADED = False
_ENTRIES = OrderedDict()


def set_enabled(enabled: bool) -> None:
    global ENABLED
    ENABLED = bool(enabled)
    if ENABLED:
        _load()


def set_max_size(size: int) -> None:
    global MAX_SIZE
    MAX_SIZE = int(size)
    if not ENABLED:
        return
    _load()
    if MAX_SIZE > 0:
        while len(_ENTRIES) > MAX_SIZE:
            _ENTRIES.popitem(last=False)
    _save()


def loop_key(delta: int, start: int, end: int, step: int, current: int) -> str:

    return f"acc1:{delta}:{start}:{end}:{step}:{current}"


def state_key(digest: str, start: int, end: int, step: int, reads: list[Any]) -> str:
    return f"loop3:{digest}:{start}:{end}:{step}:" + json.dumps(
        reads, ensure_ascii=False, separators=(",", ":")
    )


def while_key(digest: str, reads: list[Any]) -> str:
    return f"while3:{digest}:" + json.dumps(
        reads, ensure_ascii=False, separators=(",", ":")
    )


def function_key(digest: str, args: list[Any]) -> str:
    return f"fn3:{digest}:" + json.dumps(
        args, ensure_ascii=False, separators=(",", ":")
    )


def get(key: str) -> Any:
    if not ENABLED:
        return None
    _load()
    if key not in _ENTRIES:
        return None
    _ENTRIES.move_to_end(key)
    return _ENTRIES[key]


def put(key: str, value: Any) -> None:
    if not ENABLED:
        return
    _load()
    if key in _ENTRIES and _ENTRIES[key] == value:
        _ENTRIES.move_to_end(key)
        return

    _ENTRIES[key] = value
    _ENTRIES.move_to_end(key)
    if MAX_SIZE > 0:
        while len(_ENTRIES) > MAX_SIZE:
            _ENTRIES.popitem(last=False)
    _save()


def _load() -> None:
    global _LOADED
    if _LOADED:
        return
    _LOADED = True

    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return

    if not isinstance(payload, dict) or payload.get("version") != CACHE_VERSION:
        return
    loops = payload.get("loops")
    if not isinstance(loops, dict):
        return

    for key, value in loops.items():
        if isinstance(key, str):
            _ENTRIES[key] = value

    if MAX_SIZE > 0:
        while len(_ENTRIES) > MAX_SIZE:
            _ENTRIES.popitem(last=False)


def _save() -> None:
    payload = {"version": CACHE_VERSION, "loops": dict(_ENTRIES)}
    temporary = CACHE_PATH + ".tmp"
    try:
        directory = os.path.dirname(CACHE_PATH)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        os.replace(temporary, CACHE_PATH)
    except OSError:
        try:
            os.remove(temporary)
        except OSError:
            pass
