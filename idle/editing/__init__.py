import re
import tkinter as tk
from typing import Any, Self

PAIRS = {
    "(": ")",
    "[": "]",
    "{": "}",
    "（": "）",
    "【": "】",
    "「": "」",
}
QUOTES = {
    '"': '"',
    "'": "'",
    "“": "”",
    "‘": "’",
}
OPENERS = set(PAIRS) | set(QUOTES)
CLOSERS = set(PAIRS.values()) | set(QUOTES.values())

CURSOR_MARK = "|"

SNIPPETS = {
    "if": "if (|) {\n    \n}",
    "while": "while (|) {\n    \n}",
    "for": "for i from 1 to 10 {\n    |\n}",
    "function": "function name(a) {\n    |\n}",
    "class": "class Name {\n    function init() {\n        |\n    }\n}",
    "var": "var name = |",
    "from": "from | import name",
    "如果": "如果 （|） 「\n    \n」",
    "重复当": "重复当 （|） 「\n    \n」",
    "循环": "循环 已 从 1 到 10 「\n    |\n」",
    "函数": "函数 名字（甲） 「\n    |\n」",
    "类": "类 名字 「\n    函数 初始化（） 「\n        |\n    」\n」",
    "设置": "设置 名字 = |",
    "导入": "从 package 导入 |",
}

MAX_MATCH_LENGTH = 200_000


class Assistant:
    def __init__(self: Self, idle: Any) -> None:
        self.idle = idle
        self.text = idle.content_bar
        self.match_job = None
        self.attach()

    def attach(self: Self) -> None:
        self.text.bind("<Key>", self.on_key, add="+")
        self.text.bind("<BackSpace>", self.on_backspace, add="+")
        self.text.bind("<KeyRelease>", self.on_cursor_moved, add="+")
        self.text.bind("<ButtonRelease-1>", self.on_cursor_moved, add="+")
        self.idle.bind("<Control-slash>", self.toggle_comment)
        self.idle.bind("<Control-Key-slash>", self.toggle_comment)

    def indent(self: Self) -> Any:
        return " " * int(self.idle.settings["indent"])

    def on_key(self: Self, event: Any) -> Any:
        char = event.char
        if not char:
            return None
        if char in OPENERS:
            return self.open_pair(char)
        if char in CLOSERS:
            return self.close_pair(char)
        return None

    def open_pair(self: Self, char: Any) -> str:
        close = PAIRS.get(char, QUOTES.get(char))

        if self.has_selection():
            start = self.text.index("sel.first")
            end = self.text.index("sel.last")
            selected = self.text.get(start, end)
            self.text.delete(start, end)
            self.text.insert(start, char + selected + close)
            self.text.tag_remove("sel", "1.0", "end")
            self.text.mark_set(tk.INSERT, f"{start} +{len(char) + len(selected)}c")
            return "break"

        if close and self.next_char() == close:
            self.text.mark_set(tk.INSERT, "insert +1c")
            return "break"

        self.text.insert(tk.INSERT, char + close)
        self.text.mark_set(tk.INSERT, "insert -1c")
        return "break"

    def close_pair(self: Self, char: Any) -> str | None:
        if self.next_char() == char:
            self.text.mark_set(tk.INSERT, "insert +1c")
            return "break"

        line_start = self.text.index("insert linestart")
        before = self.text.get(line_start, tk.INSERT)
        step = len(self.indent())
        if not before.strip() and len(before) >= step:
            self.text.delete(line_start, tk.INSERT)
            self.text.insert(line_start, before[:-step])
        return None

    def on_backspace(self: Self, event: Any = None) -> str | None:
        if self.has_selection():
            return None

        before = self.text.get("insert -1c", tk.INSERT)
        after = self.text.get(tk.INSERT, "insert +1c")
        if (
            before
            and after
            and (PAIRS.get(before) == after or QUOTES.get(before) == after)
        ):
            self.text.delete("insert -1c", "insert +1c")
            return "break"
        return None

    def on_return(self: Self, event: Any = None) -> bool:
        before = self.text.get("insert -1c", tk.INSERT)
        after = self.text.get(tk.INSERT, "insert +1c")
        indent = self.line_indent()

        if before in OPENERS and before in PAIRS and PAIRS[before] == after:
            inner = indent + self.indent()
            self.text.insert(tk.INSERT, "\n" + inner + "\n" + indent)
            self.text.mark_set(tk.INSERT, f"insert -{len(indent) + 1}c")
            return True

        if before in OPENERS and not self.text.get(tk.INSERT, "insert lineend").strip():
            self.text.insert(tk.INSERT, "\n" + indent + self.indent())
            return True

        return False

    def line_indent(self: Self) -> Any:
        line = self.text.get(self.text.index("insert linestart"), tk.INSERT)
        return re.match(r"[ \t]*", line).group(0)

    def has_selection(self: Self) -> Any:
        return bool(self.text.tag_ranges("sel"))

    def next_char(self: Self) -> Any:
        return self.text.get(tk.INSERT, "insert +1c")

    def expand_snippet(self: Self) -> bool:
        if not self.idle.settings.get("snippet", True):
            return False

        start, prefix = self.idle.word_before_cursor()
        template = SNIPPETS.get(prefix)
        if template is None:
            return False

        caret = (
            template.index(CURSOR_MARK) if CURSOR_MARK in template else len(template)
        )
        body = template.replace(CURSOR_MARK, "", 1)
        self.text.delete(start, tk.INSERT)
        self.text.insert(start, body)
        self.text.mark_set(tk.INSERT, f"{start} +{caret}c")
        return True

    def toggle_comment(self: Self, event: Any = None) -> str:
        text = self.text
        try:
            start = text.index("sel.first")
            end = text.index("sel.last")
        except tk.TclError:
            start = text.index("insert linestart")
            end = text.index("insert lineend")

        first = int(start.split(".")[0])
        last = int(end.split(".")[0])
        lines = [
            text.get(f"{number}.0", f"{number}.end")
            for number in range(first, last + 1)
        ]
        commented = all(line.lstrip().startswith("#") for line in lines if line.strip())

        for number in range(first, last + 1):
            line = text.get(f"{number}.0", f"{number}.end")
            if commented:
                new_line = re.sub(r"^(\s*)#\s?", r"\1", line, count=1)
            else:
                if not line.strip():
                    continue
                new_line = re.sub(r"^(\s*)", r"\1# ", line, count=1)
            text.replace(f"{number}.0", f"{number}.end", new_line)
        return "break"

    def on_cursor_moved(self: Self, event: Any = None) -> None:
        if self.match_job is not None:
            self.text.after_cancel(self.match_job)
        self.match_job = self.text.after(40, self.update_match)

    def update_match(self: Self) -> None:
        self.match_job = None
        self.text.tag_remove("match", "1.0", "end")

        content = self.text.get("1.0", "end-1c")
        if len(content) > MAX_MATCH_LENGTH:
            return

        cursor = len(self.text.get("1.0", tk.INSERT))
        for index in (cursor - 1, cursor):
            if 0 <= index < len(content) and content[index] in OPENERS | CLOSERS:
                partner = self.find_partner(content, index)
                if partner is None:
                    continue
                self.text.tag_add("match", f"1.0+{index}c", f"1.0+{index + 1}c")
                self.text.tag_add("match", f"1.0+{partner}c", f"1.0+{partner + 1}c")
                return

    @staticmethod
    def find_partner(content: Any, index: Any) -> Any:
        char = content[index]

        if char in OPENERS:
            close = PAIRS.get(char, QUOTES.get(char))
            if close == char:
                position = content.find(char, index + 1)
                return position if position >= 0 else None

            depth = 0
            for position in range(index, len(content)):
                if content[position] == char:
                    depth += 1
                elif content[position] == close:
                    depth -= 1
                    if depth == 0:
                        return position
            return None

        opener = None
        for candidate, close in list(PAIRS.items()) + list(QUOTES.items()):
            if close == char:
                opener = candidate
                break
        if opener is None:
            return None

        if opener == char:
            position = content.rfind(char, 0, index)
            return position if position >= 0 else None

        depth = 0
        for position in range(index, -1, -1):
            if content[position] == char:
                depth += 1
            elif content[position] == opener:
                depth -= 1
                if depth == 0:
                    return position
        return None
