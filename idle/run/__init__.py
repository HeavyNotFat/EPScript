import os
import platform
import queue
import re
import sys
import threading
import time
import tkinter as tk

sys.path.append(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from typing import Any, Self

from core import exception, interpreter

ANSI_PATTERN = re.compile(r"\x1b\[[0-9;]*m")
BASELINE = dict(interpreter.SymbolTable_.symbol_table)

WINDOW_HEIGHT = 700
MAX_DRAIN_ITEMS = 256
MAX_DRAIN_CHARS = 32_768
MAX_DRAIN_SECONDS = 0.008


class IdleCall(interpreter.BaseFunction):
    def __init__(self: Self, name: Any, handler: Any) -> None:
        super().__init__(name)
        self.handler = handler
        self.arg_names = ["content"]

    def execute(self: Self, args: Any, parent_symbol: Any) -> Any:
        self.check_args(self.arg_names, args)
        return self.handler(args[0])

    def copy(self: Self) -> Any:
        copy = IdleCall(self.name, self.handler)
        copy.set_pos(self.start_pos, self.end_pos)
        return copy


class RunSink:
    def __init__(self: Self, window: Any) -> None:
        self.window = window

    def write(self: Self, text: Any) -> None:
        self.window.output_queue.put(("output", text))

    def read(self: Self, prompt: Any) -> Any:
        return self.window.ask(prompt)


def build_symbol_table(sink: Any) -> Any:
    table = interpreter.SymbolTable()
    table.symbol_table.update(BASELINE)

    def emit(value: Any) -> Any:
        if not isinstance(value, interpreter.BaseNullCallBackButValue):
            sink.write(str(value) + "\n")
        return interpreter.BaseNullCallBackButValue(interpreter.Boolean(None))

    def ask(value: Any) -> Any:
        return interpreter.String(sink.read(str(value)))

    for name in ("output", "输出"):
        table.set(name, IdleCall(name, emit))
    for name in ("readline", "输入"):
        table.set(name, IdleCall(name, ask))

    return table


def _value_text(value: Any) -> Any:
    if value is None or isinstance(value, (list, interpreter.BaseNullCallBackButValue)):
        return None
    if isinstance(
        value, (interpreter.BaseFunction, interpreter.Class, interpreter.ClassInstance)
    ):
        return None
    if isinstance(value, interpreter.Boolean) and value.value == "null":
        return None
    return str(value)


def runner(text: Any, file: Any, sink: Any) -> Any:
    result = interpreter.run(text, True, file, "<module>", build_symbol_table(sink))
    if isinstance(result, exception.BaseExceptionForFC):
        return [ANSI_PATTERN.sub("", result.as_string()), None]
    return [None, _value_text(result.value)]


class RunUI(tk.Toplevel):
    def __init__(
        self: Self, father: Any, x: Any, y: Any, ox: Any, is_selection: Any = False
    ) -> None:
        super().__init__(father)

        self.father = father
        self.is_selection = is_selection
        self.output_queue = queue.Queue()
        self.pending_output = ""
        self.pending_output_offset = 0
        self.input_event = threading.Event()
        self.input_payload = None
        self.running = True

        size = father.settings["view"]["font"]["size"]
        self.title("Run - EPScript IDLE")

        width = max(360, int(ox))
        screen_width = self.winfo_screenwidth()
        position_x = x + ox if x + ox + width <= screen_width else max(0, x - width)
        self.geometry(f"{width}x{WINDOW_HEIGHT}+{position_x}+{y}")

        self.yscroll_bar = tk.Scrollbar(self, orient=tk.VERTICAL)
        self.content_bar = tk.Text(
            self,
            wrap="word",
            yscrollcommand=self.yscroll_bar.set,
            font=(father.font_name, size),
            padx=6,
            pady=4,
        )
        self.yscroll_bar.configure(command=self.content_bar.yview)
        self.yscroll_bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.content_bar.pack(fill=tk.BOTH, expand=True)

        self.content_bar.tag_config("output", foreground="#1A1AA6")
        self.content_bar.tag_config("error", foreground="#C62828")
        self.content_bar.tag_config("header", foreground="#808080")

        self.input_row = tk.Frame(self)
        tk.Label(self.input_row, text=">>>", font=(father.font_name, size)).pack(
            side=tk.LEFT, padx=(6, 2)
        )
        self.input_entry = tk.Entry(self.input_row, font=(father.font_name, size))
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), pady=3)
        self.input_entry.bind("<Return>", self._submit_input)
        self.input_entry.configure(state="disabled")

        self._write(
            f"EPScript Interpreter on {platform.system()} "
            f"at {time.strftime('%H:%M:%S')} running\n"
            f"= {father.filename}\n\n",
            "header",
        )

        source = self._source()
        threading.Thread(target=self._run, args=(source,), daemon=True).start()
        self.after(30, self._drain)

    def _source(self: Self) -> Any:
        if self.is_selection:
            try:
                return self.father.content_bar.get(tk.SEL_FIRST, tk.SEL_LAST)
            except tk.TclError:
                pass
        return self.father.content_bar.get("1.0", "end-1c")

    def _write(self: Self, text: Any, tag: Any) -> None:
        self.content_bar.configure(state=tk.NORMAL)
        self.content_bar.insert(tk.END, text, tag)
        self.content_bar.configure(state=tk.DISABLED)
        self.content_bar.yview_moveto(1.0)

    def _run(self: Self, source: Any) -> None:
        try:
            error, out = runner(source, self.father.filename, RunSink(self))
        except BaseException as exception_:
            error, out = f"{type(exception_).__name__}: {exception_}", None
        self.output_queue.put(("done", (error, out)))

    def _drain(self: Self) -> None:
        output_parts: list[str] = []
        output_size = 0
        processed_items = 0
        started_at = time.perf_counter()

        while (
            processed_items < MAX_DRAIN_ITEMS
            and output_size < MAX_DRAIN_CHARS
            and time.perf_counter() - started_at < MAX_DRAIN_SECONDS
        ):
            if self.pending_output:
                available = MAX_DRAIN_CHARS - output_size
                end = self.pending_output_offset + available
                chunk = self.pending_output[self.pending_output_offset : end]
                self.pending_output_offset = end
                output_parts.append(chunk)
                output_size += len(chunk)
                if self.pending_output_offset < len(self.pending_output):
                    break
                self.pending_output = ""
                self.pending_output_offset = 0
                continue

            try:
                kind, payload = self.output_queue.get_nowait()
            except queue.Empty:
                break

            processed_items += 1
            if kind == "output":
                text = str(payload)
                available = MAX_DRAIN_CHARS - output_size
                chunk = text[:available]
                output_parts.append(chunk)
                output_size += len(chunk)
                if len(chunk) < len(text):
                    self.pending_output = text
                    self.pending_output_offset = len(chunk)
                    break
            elif kind == "input":
                if output_parts:
                    self._write("".join(output_parts), "output")
                    output_parts.clear()
                    output_size = 0
                self._begin_input()
            elif kind == "done":
                if output_parts:
                    self._write("".join(output_parts), "output")
                self._finish(payload)
                return

        if output_parts:
            self._write("".join(output_parts), "output")

        if self.running:
            delay = 1 if self.pending_output or not self.output_queue.empty() else 30
            self.after(delay, self._drain)

    def _finish(self: Self, payload: Any) -> None:
        error, out = payload
        self.running = False

        if error is not None:
            self._write("\n" + error, "error")
            code = -1
            match = re.search(r"line (\d+)", error)
            if match:
                try:
                    self.father.mark_error_line(int(match.group(1)))
                except (AttributeError, tk.TclError):
                    pass
        else:
            if out:
                self._write(out + "\n", "output")
            code = 0

        self._write(f"\n\nRun finished with exit code {code}\n", "header")

    def ask(self: Self, prompt: Any) -> Any:
        if prompt:
            self.output_queue.put(("output", str(prompt)))
        self.input_payload = None
        self.input_event.clear()
        self.output_queue.put(("input", None))
        self.input_event.wait()
        return self.input_payload if self.input_payload is not None else ""

    def _begin_input(self: Self) -> None:
        self.input_row.pack(side=tk.BOTTOM, fill=tk.X)
        self.input_entry.configure(state="normal")
        self.input_entry.delete(0, tk.END)
        self.input_entry.focus_set()

    def _submit_input(self: Self, event: Any = None) -> str:
        value = self.input_entry.get()
        self.input_entry.delete(0, tk.END)
        self.input_entry.configure(state="disabled")
        self.input_row.pack_forget()

        self._write(value + "\n", "output")
        self.input_payload = value
        self.input_event.set()
        return "break"
