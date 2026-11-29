import json
import os
import tkinter as tk
import tkinter.font as font
import tkinter.messagebox as messagebox
import tkinter.ttk as ttk
from typing import Any, Self

from .. import highlight

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json"
)

PREVIEW_CODE = """# 预览 / preview
class Point {
    function init(x, y) {
        self.x = x
        self.y = y
    }

    function show() {
        output("(" + String(self.x) + ", " + String(self.y) + ")")
    }
}

var p = Point(3, 4)
p.show()
"""


def save_preference(window: Any, config: Any) -> None:
    config["view"]["font"]["name"] = window.font_choice.get()
    config["view"]["font"]["size"] = int(window.size_bar["text"])

    with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=4)

    messagebox.showinfo("Info", "Restart IDLE to apply this change.", parent=window)
    window.destroy()


class Configure(tk.Toplevel):
    def __init__(
        self: Self,
        x: Any,
        y: Any,
        config: Any,
        syntaxes: Any = None,
        function: Any = None,
    ) -> None:
        super().__init__()

        self.config = config
        self.syntaxes = syntaxes or []
        self.function = function or []

        self.title("Preference - EPScript IDLE")
        self.geometry(f"560x620+{x + 40}+{y + 15}")

        controls = tk.Frame(self)
        controls.pack(fill=tk.X, padx=12, pady=10)

        tk.Label(controls, text="Font").grid(row=0, column=0, sticky="w")
        self.font_choice = ttk.Combobox(
            controls, values=sorted(font.families(self)), state="readonly", width=34
        )
        self.font_choice.set(config["view"]["font"]["name"])
        self.font_choice.grid(
            row=0, column=1, columnspan=2, padx=8, pady=4, sticky="we"
        )

        tk.Label(controls, text="Size").grid(row=1, column=0, sticky="w")
        self.size_bar = tk.Label(
            controls, text=str(config["view"]["font"]["size"]), width=4
        )
        self.size_bar.grid(row=1, column=2, sticky="w")

        self.preview_bar = tk.Text(
            self,
            height=16,
            wrap=tk.NONE,
            font=(config["view"]["font"]["name"], config["view"]["font"]["size"]),
        )
        self.preview_bar.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 10))
        self.preview_bar.insert("1.0", PREVIEW_CODE)

        colors = config["highlight"]
        for tag in ("keyword", "builtin", "number", "string", "comment"):
            self.preview_bar.tag_config(tag, foreground=colors[tag])

        self.font_size = ttk.Scale(
            controls,
            from_=6,
            to=40,
            orient=tk.HORIZONTAL,
            length=300,
            command=self.preview_size,
        )
        self.font_size.set(config["view"]["font"]["size"])
        self.font_size.grid(row=1, column=1, padx=8, pady=4, sticky="we")

        controls.grid_columnconfigure(1, weight=1)

        ttk.Button(
            self,
            text="Save Preference",
            command=lambda: save_preference(self, config),
        ).pack(fill=tk.X, padx=12, pady=(0, 12))

        self.font_choice.bind(
            "<<ComboboxSelected>>",
            lambda event: self.preview_size(self.font_size.get()),
        )
        self.preview_size(self.font_size.get())

    def preview_size(self: Self, value: Any) -> None:
        size = int(round(float(value), 0))
        self.size_bar["text"] = size
        self.preview_bar.configure(font=(self.font_choice.get(), size))
        highlight.highlight(self.preview_bar, self.syntaxes, self.function, self.config)
