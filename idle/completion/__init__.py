import re
import tkinter as tk

MEMBER_WORDS = ("append", "添加")


def _display_width(text):
    return sum(2 if ord(char) > 0x2E80 else 1 for char in text)


class CompletionPopup:
    def __init__(self, idle):
        self.idle = idle
        self.window = None
        self.listbox = None
        self.candidates = []
        self.word_start = None

    def is_open(self):
        return self.window is not None

    def open(self, members=False):
        text = self.idle.content_bar
        start, prefix = self.word_before_cursor()

        candidates = self._member_candidates() if members else self._word_candidates()
        candidates = [item for item in candidates
                      if item.lower().startswith(prefix.lower()) and item != prefix]
        if not candidates:
            self.close()
            return

        self.close()
        self.word_start = start
        self.candidates = candidates

        self.window = tk.Toplevel(self.idle)
        self.window.wm_overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(borderwidth=1, relief="solid")

        width = max(14, min(32, max(_display_width(item) for item in candidates) + 4))
        self.listbox = tk.Listbox(
            self.window, activestyle="none", exportselection=False,
            font=(self.idle.font_name, self.idle.font_size),
            height=min(8, len(candidates)), width=width,
            borderwidth=0, highlightthickness=0,
        )
        self.listbox.pack(fill="both", expand=True)
        for item in candidates:
            self.listbox.insert("end", item)
        self.listbox.selection_set(0)
        self._place()

    def _place(self):
        bbox = self.idle.content_bar.bbox(tk.INSERT)
        if not bbox:
            self.close()
            return
        x, y, _, line_height = bbox
        root_x = self.idle.content_bar.winfo_rootx() + x
        root_y = self.idle.content_bar.winfo_rooty() + y + line_height

        # 贴着屏幕底部时翻到光标上方，免得列表被切掉
        height = self.listbox.winfo_reqheight()
        if root_y + height > self.idle.winfo_screenheight():
            root_y = self.idle.content_bar.winfo_rooty() + y - height

        self.window.geometry(f"+{root_x}+{max(0, root_y)}")

    def refilter(self, prefix):
        items = [item for item in self.candidates if item.lower().startswith(prefix.lower())]
        if not items:
            self.close()
            return False

        self.listbox.delete(0, "end")
        for item in items:
            self.listbox.insert("end", item)
        self.listbox.configure(height=min(8, len(items)))
        self.listbox.selection_set(0)
        self._place()
        return True

    def move(self, delta):
        if not self.is_open() or not self.listbox.size():
            return
        selection = self.listbox.curselection()
        index = selection[0] if selection else 0
        index = (index + delta) % self.listbox.size()
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.see(index)

    def current(self):
        if not self.is_open():
            return None
        selection = self.listbox.curselection()
        return self.listbox.get(selection[0]) if selection else None

    def accept(self):
        selection = self.current()
        start = self.word_start
        self.close()
        if selection is None or start is None:
            return

        text = self.idle.content_bar
        text.delete(start, tk.INSERT)
        text.insert(tk.INSERT, selection)
        self.idle.schedule_highlight()
        self.idle.update_line()

    def close(self):
        if self.window is not None:
            self.window.destroy()
        self.window = None
        self.listbox = None
        self.candidates = []
        self.word_start = None

    def word_before_cursor(self):
        text = self.idle.content_bar
        index = text.index(tk.INSERT)
        prefix = ""
        while True:
            previous = text.index(f"{index} -1c")
            if previous == index:
                break
            char = text.get(previous, index)
            if not re.match(r"\w", char):
                break
            prefix = char + prefix
            index = previous
        return index, prefix

    def _word_candidates(self):
        words = set(self.idle.syntaxes) | set(self.idle.builtin)
        words |= set(re.findall(r"[^\W\d]\w*", self.idle.content_bar.get("1.0", "end-1c")))
        return sorted(words, key=str.lower)

    def _member_candidates(self):
        names = set(MEMBER_WORDS)
        names |= set(re.findall(r"function\s+([^\W\d]\w*)", self.idle.content_bar.get("1.0", "end-1c")))
        return sorted(names, key=str.lower)

