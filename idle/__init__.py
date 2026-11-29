import json
import os
import re
import sys
import tkinter as tk
import tkinter.filedialog as filedialog
import tkinter.font as font
import tkinter.messagebox as messagebox

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Any, Self

from core import interpreter, token

from . import completion, editing, highlight, preference
from . import run as runner

APP_TITLE = "EPScript IDLE"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
FONT_FALLBACKS = (
    "JetBrains Mono",
    "JetBrains Mono NL",
    "Consolas",
    "Menlo",
    "DejaVu Sans Mono",
    "Courier New",
)

DEFAULT_SETTINGS = {
    "indent": 4,
    "highlight": {
        "keyword": "#C46A00",
        "builtin": "#7B1FA2",
        "number": "#008B8B",
        "string": "#207520",
        "comment": "#8C8C8C",
        "including": ["#DAA520", "green", "#00CD00", "#48D1CC", "#1E90FF", "#FF00FF"],
    },
    "view": {"font": {"name": "JetBrains Mono", "size": 12}},
}

run_ui = []


def load_settings() -> Any:
    for path in (CONFIG_PATH, SETTINGS_PATH):
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            continue
    return json.loads(json.dumps(DEFAULT_SETTINGS))


class IdleFunction:
    def __init__(self: Self, idle: Any) -> None:
        self.idle = idle

    def create(self: Self) -> None:
        if not self.idle.confirm_save():
            return
        self.idle.set_content("", "undefined")
        self.idle.content_bar.focus_set()

    def new_file(self: Self) -> None:
        if not self.idle.confirm_save():
            return
        filename = filedialog.asksaveasfilename(
            defaultextension=".eps",
            filetypes=[
                ("EPScript ASCII", "*.eps"),
                ("EPScript 中文", "*.epsc"),
                ("All files", "*.*"),
            ],
        )
        if not filename:
            return
        self.idle.set_content("", filename)
        self.idle.content_bar.focus_set()

    def open_file(self: Self) -> None:
        if not self.idle.confirm_save():
            return
        filename = filedialog.askopenfilename(
            defaultextension=".eps",
            filetypes=[
                ("EPScript Source File", "*.eps *.epsc"),
                ("EPScript ASCII", "*.eps"),
                ("EPScript 中文", "*.epsc"),
                ("All files", "*.*"),
            ],
        )
        if not filename:
            return
        try:
            with open(filename, "r", encoding="utf-8") as handle:
                content = handle.read()
        except OSError as error:
            messagebox.showerror(APP_TITLE, f"Can not read file:\n{error}")
            return
        self.idle.set_content(content, filename)

    def save_file(self: Self) -> Any:
        if self.idle.filename == "undefined":
            return self.save_as_file()
        return self._write_file(self.idle.filename)

    def save_as_file(self: Self) -> Any:
        filename = filedialog.asksaveasfilename(
            defaultextension=".eps",
            filetypes=[
                ("EPScript ASCII", "*.eps"),
                ("EPScript 中文", "*.epsc"),
                ("All files", "*.*"),
            ],
        )
        if not filename:
            return False
        return self._write_file(filename)

    def _write_file(self: Self, filename: Any) -> bool:
        try:
            with open(filename, "w", encoding="utf-8") as handle:
                handle.write(self.idle.content_bar.get("1.0", "end-1c"))
        except OSError as error:
            messagebox.showerror(APP_TITLE, f"Can not save file:\n{error}")
            return False

        self.idle.filename = filename
        self.idle.saved_lines = self.idle.lines()
        self.idle.update_line()
        self.idle.update_status()
        return True

    @staticmethod
    def preference(
        x: Any, y: Any, config: Any, syntaxes: Any = None, function: Any = None
    ) -> None:
        preference.Configure(x, y, config, syntaxes, function)

    @staticmethod
    def auto_indent(event: Any) -> str:
        text = event.widget

        line = text.get("insert linestart", "insert")
        match = re.match(r"^(\s+)", line)
        whitespace = match.group(0) if match else ""

        text.insert("insert", f"\n{whitespace}")
        return "break"

    def run(self: Self, is_selection: Any = False) -> Any:
        global run_ui
        for window in run_ui:
            try:
                window.destroy()
            except tk.TclError:
                pass
        run_ui = []

        x, y = self.idle.outer_position()
        window = runner.RunUI(
            self.idle,
            x,
            y,
            self.idle.winfo_width(),
            is_selection,
        )
        run_ui.append(window)
        return window


class Idle(tk.Tk):
    def __init__(self: Self, syntaxes: Any, builtin: Any) -> None:
        super().__init__()

        self.filename = "undefined"
        self.saved_lines = [""]
        self.syntaxes = list(syntaxes)
        self.builtin = list(builtin)
        self.settings = load_settings()
        self.font_name = self._pick_font(self.settings["view"]["font"]["name"])
        self.font_size = int(self.settings["view"]["font"]["size"])
        self.highlight_job = None
        self.suppress_completion = False

        self.title(f"{self.filename} | {APP_TITLE}")
        self.geometry("560x700+140+60")
        self.minsize(340, 550)

        self._build_menu()
        self._build_view()
        self._bind_events()

        self.completion = completion.CompletionPopup(self)
        self.assistant = editing.Assistant(self)
        self.set_content(
            "# F5 运行全文，Alt+F5 运行选中，Ctrl+Space 补全\n"
            "# F5 run whole file, Alt+F5 run selection, Ctrl+Space complete\n"
            "function greet(name) {\n"
            '    output("Hello, " + name + "!")\n'
            "}\n"
            "\n"
            'greet("EPScript")\n',
            "undefined",
        )
        self.content_bar.focus_set()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _pick_font(self: Self, configured: Any) -> Any:
        families = set(font.families(self))
        if configured in families:
            return configured
        for candidate in FONT_FALLBACKS:
            if candidate in families:
                return candidate
        return font.nametofont("TkFixedFont").actual("family")

    def _build_menu(self: Self) -> None:
        menu_bar = tk.Menu(self)

        self.edit_menu = tk.Menu(menu_bar, tearoff=False)
        self.edit_menu.add_command(
            label="New",
            accelerator="Ctrl+N",
            command=lambda: IdleFunction(self).create(),
        )
        self.edit_menu.add_command(
            label="New File",
            accelerator="Ctrl+Shift+N",
            command=lambda: IdleFunction(self).new_file(),
        )
        self.edit_menu.add_command(
            label="Open ...",
            accelerator="Ctrl+O",
            command=lambda: IdleFunction(self).open_file(),
        )
        self.edit_menu.add_command(
            label="Save",
            accelerator="Ctrl+S",
            command=lambda: IdleFunction(self).save_file(),
        )
        self.edit_menu.add_command(
            label="Save As ...",
            accelerator="Ctrl+Shift+S",
            command=lambda: IdleFunction(self).save_as_file(),
        )
        menu_bar.add_cascade(label="Edit", menu=self.edit_menu)

        self.view_menu = tk.Menu(menu_bar, tearoff=False)
        self.view_menu.add_command(
            label="Preference", accelerator="Ctrl+Shift+P", command=self.open_preference
        )
        menu_bar.add_cascade(label="View", menu=self.view_menu)

        self.run_menu = tk.Menu(menu_bar, tearoff=False)
        self.run_menu.add_command(
            label="Run Whole",
            accelerator="F5",
            command=lambda: IdleFunction(self).run(),
        )
        self.run_menu.add_command(
            label="Run Selection",
            accelerator="Alt+F5",
            command=lambda: IdleFunction(self).run(is_selection=True),
        )
        menu_bar.add_cascade(label="Run", menu=self.run_menu)

        self["menu"] = menu_bar

    def _build_view(self: Self) -> None:
        self.status_bar = tk.Frame(self, bg="#F0F0F0")
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        self.yscroll_bar = tk.Scrollbar(self, orient=tk.VERTICAL)
        self.line_bar = tk.Text(
            self,
            width=3,
            bg="#E8E8E8",
            state=tk.DISABLED,
            yscrollcommand=self.yscroll_bar.set,
            font=(self.font_name, self.font_size),
            padx=4,
            pady=4,
            borderwidth=0,
            highlightthickness=0,
        )
        self.line_bar.pack(side=tk.LEFT, fill=tk.Y)

        self.xscroll_bar = tk.Scrollbar(self, orient=tk.HORIZONTAL)
        self.content_bar = tk.Text(
            self,
            wrap=tk.NONE,
            undo=True,
            xscrollcommand=self.xscroll_bar.set,
            yscrollcommand=self._on_scroll,
            font=(self.font_name, self.font_size),
            padx=6,
            pady=4,
            borderwidth=0,
            highlightthickness=0,
        )

        self.xscroll_bar.configure(command=self.content_bar.xview)
        self.yscroll_bar.configure(command=self.content_bar.yview)
        self.xscroll_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.yscroll_bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.content_bar.pack(fill=tk.BOTH, expand=True)

        colors = self.settings["highlight"]
        for tag in ("keyword", "builtin", "number", "string", "comment"):
            self.content_bar.tag_config(tag, foreground=colors[tag])
        self.content_bar.tag_config("match", background="#CFE3FF")
        self.content_bar.tag_config("error_line", background="#FDE7E9")

        self.status_left = tk.Label(
            self.status_bar,
            text="",
            anchor="w",
            bg="#F0F0F0",
            fg="#333333",
            padx=8,
            pady=1,
            font=(self.font_name, 8),
        )
        self.status_left.pack(side="left")
        self.status_right = tk.Label(
            self.status_bar,
            text="",
            anchor="e",
            bg="#F0F0F0",
            fg="#666666",
            padx=8,
            pady=1,
            font=(self.font_name, 8),
        )
        self.status_right.pack(side="right")

    def _bind_events(self: Self) -> None:
        self.bind("<F5>", lambda event: IdleFunction(self).run())
        self.bind("<Alt-F5>", lambda event: IdleFunction(self).run(is_selection=True))
        self.bind("<Control-n>", lambda event: IdleFunction(self).create())
        self.bind("<Control-N>", lambda event: IdleFunction(self).new_file())
        self.bind("<Control-o>", lambda event: IdleFunction(self).open_file())
        self.bind("<Control-s>", lambda event: IdleFunction(self).save_file())
        self.bind("<Control-S>", lambda event: IdleFunction(self).save_as_file())
        self.bind("<Control-Shift-P>", lambda event: self.open_preference())
        self.bind("<Control-P>", lambda event: self.open_preference())

        self.content_bar.bind("<KeyRelease>", self._collect)
        self.content_bar.bind(
            "<ButtonRelease-1>", lambda event: self.update_status(), add="+"
        )
        self.content_bar.bind("<Return>", self._on_return)
        self.content_bar.bind("<Tab>", self._on_tab)
        self.content_bar.bind("<Shift-Tab>", self._on_shift_tab)
        self.content_bar.bind("<ISO_Left_Tab>", self._on_shift_tab)
        self.content_bar.bind("<Control-space>", self._on_complete)
        self.content_bar.bind("<Control-KP_Space>", self._on_complete)
        self.content_bar.bind("<Up>", lambda event: self._popup_move(event, -1))
        self.content_bar.bind("<Down>", lambda event: self._popup_move(event, 1))
        self.content_bar.bind("<Escape>", self._on_escape)

    def _on_scroll(self: Self, first: Any, last: Any) -> None:
        self.yscroll_bar.set(first, last)
        self.line_bar.yview_moveto(first)

    def _collect(self: Self, event: Any = None) -> None:
        char = event.char if event is not None else ""
        word_char = bool(char) and bool(re.match(r"\w", char))

        if self.completion.is_open():
            if char and not word_char and char not in (".", "。"):
                self.completion.close()
            else:
                start, prefix = self.word_before_cursor()
                if not prefix or not self.completion.refilter(prefix):
                    self.completion.close()
                else:
                    self.completion.word_start = start
        elif char in (".", "。") and not self.suppress_completion:
            self.after(10, lambda: self.completion.open(members=True))
        elif word_char and not self.suppress_completion:
            start, prefix = self.word_before_cursor()
            if len(prefix) >= 2 and self.completion.has_candidates(prefix):
                self.after(10, lambda: self.completion.open(members=False))

        if char and not word_char:
            self.suppress_completion = False

        self.content_bar.tag_remove("error_line", "1.0", "end")
        self.update_line()
        self.schedule_highlight()
        self.update_status()

    def _on_return(self: Self, event: Any = None) -> Any:
        if self.completion.is_open():
            self.completion.accept()
            return "break"
        if self.assistant.on_return(event):
            self.update_line()
            self.schedule_highlight()
            self.update_status()
            return "break"
        return IdleFunction.auto_indent(event)

    def _on_tab(self: Self, event: Any = None) -> str:
        if self.completion.is_open():
            self.completion.accept()
            return "break"
        if self.assistant.expand_snippet():
            self.update_line()
            self.schedule_highlight()
            self.update_status()
            return "break"
        self.content_bar.insert(tk.INSERT, " " * int(self.settings["indent"]))
        return "break"

    def _on_shift_tab(self: Self, event: Any = None) -> str:
        line_start = self.content_bar.index("insert linestart")
        prefix = self.content_bar.get(line_start, tk.INSERT)
        spaces = len(prefix) - len(prefix.lstrip(" "))
        if spaces:
            count = min(int(self.settings["indent"]), spaces)
            self.content_bar.delete(f"insert -{count}c", tk.INSERT)
        return "break"

    def _on_complete(self: Self, event: Any = None) -> str:
        self.completion.open(members=False)
        return "break"

    def _popup_move(self: Self, event: Any, delta: Any) -> str | None:
        if not self.completion.is_open():
            return None
        self.completion.move(delta)
        return "break"

    def _on_escape(self: Self, event: Any = None) -> str | None:
        self.suppress_completion = True
        if not self.completion.is_open():
            return None
        self.completion.close()
        return "break"

    def schedule_highlight(self: Self) -> None:
        if self.highlight_job is not None:
            self.after_cancel(self.highlight_job)
        self.highlight_job = self.after(120, self.update_highlight)

    def update_highlight(self: Self) -> None:
        self.highlight_job = None
        highlight.highlight(
            self.content_bar, self.syntaxes, self.builtin, self.settings
        )

    def lines(self: Self) -> Any:
        return self.content_bar.get("1.0", "end-1c").split("\n")

    def word_before_cursor(self: Self) -> Any:
        index = self.content_bar.index(tk.INSERT)
        prefix = ""
        while True:
            previous = self.content_bar.index(f"{index} -1c")
            if previous == index:
                break
            char = self.content_bar.get(previous, index)
            if not re.match(r"\w", char):
                break
            prefix = char + prefix
            index = previous
        return index, prefix

    def update_status(self: Self) -> None:
        line, column = self.content_bar.index(tk.INSERT).split(".")
        name = (
            os.path.basename(self.filename)
            if self.filename != "undefined"
            else "untitled.eps"
        )
        mark = "*" if self.is_modified() else ""
        self.status_left.configure(text=f"{name}{mark}")
        self.status_right.configure(text=f"Ln {line}, Col {int(column) + 1}")

    def mark_error_line(self: Self, line_number: Any) -> None:
        self.content_bar.tag_remove("error_line", "1.0", "end")
        self.content_bar.tag_add(
            "error_line", f"{line_number}.0", f"{line_number}.end +1c"
        )
        self.content_bar.see(f"{line_number}.0")
        self.content_bar.mark_set(tk.INSERT, f"{line_number}.0")
        self.content_bar.focus_set()
        self.update_status()

    def outer_position(self: Self) -> Any:
        match = re.match(r"\d+x\d+\+(-?\d+)\+(-?\d+)", self.wm_geometry())
        if match:
            return int(match.group(1)), int(match.group(2))
        return self.winfo_x(), self.winfo_y()

    def is_modified(self: Self) -> Any:
        return self.lines() != self.saved_lines

    def update_line(self: Self) -> None:
        lines = self.lines()
        mark = "*" if lines != self.saved_lines else ""
        self.title(f"{mark}{self.filename} | {APP_TITLE}")

        digits = len(str(len(lines)))
        self.line_bar.configure(state=tk.NORMAL, width=max(3, digits + 1))
        self.line_bar.delete("1.0", tk.END)
        self.line_bar.insert(
            tk.END, "\n".join(str(number) for number in range(1, len(lines) + 1))
        )
        self.line_bar.configure(state=tk.DISABLED)
        self.line_bar.yview_moveto(self.content_bar.yview()[0])

    def set_content(self: Self, content: Any, filename: Any) -> None:
        self.filename = filename
        self.content_bar.delete("1.0", tk.END)
        self.content_bar.insert("1.0", content)
        self.content_bar.edit_reset()
        self.content_bar.mark_set(tk.INSERT, "1.0")
        self.saved_lines = self.lines()
        self.update_line()
        self.update_highlight()
        self.update_status()

    def confirm_save(self: Self) -> Any:
        if not self.is_modified():
            return True
        answer = messagebox.askyesnocancel(
            APP_TITLE, "当前文件有改动，要先保存吗？\nSave changes first?"
        )
        if answer is None:
            return False
        if answer:
            return bool(IdleFunction(self).save_file())
        return True

    def open_preference(self: Self) -> None:
        preference.Configure(
            self.winfo_x(), self.winfo_y(), self.settings, self.syntaxes, self.builtin
        )

    def on_close(self: Self) -> None:
        if not self.confirm_save():
            return
        self.destroy()


def main() -> None:
    Idle(
        list(token.tokens.KWLIST_EN) + list(token.tokens.KWLIST_ZH),
        sorted(interpreter.SymbolTable_.symbol_table),
    ).mainloop()
