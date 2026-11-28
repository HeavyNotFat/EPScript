import re

TOKEN_PATTERN = re.compile(
    r"#[^#\n]*#?"
    r'|"(?:\\.|[^"\\])*"'
    r"|'(?:\\.|[^'\\])*'"
    r"|“[^”]*”"
    r"|‘[^’]*’"
    r"|\d+(?:\.\d+)?"
    r"|\w+"
)

BRACKET_OPENERS = "([{（【「"
BRACKET_CLOSERS = ")]}）】」"
BRACKET_PAIRS = {")": "(", "]": "[", "}": "{", "）": "（", "】": "【", "」": "「"}

TAGS = ("keyword", "builtin", "number", "string", "comment")


def _tag_span(text_widget, tag, start, end):
    text_widget.tag_add(tag, f"1.0+{start}c", f"1.0+{end}c")


def _token_tag(word, keywords, builtins):
    if word.startswith("#"):
        return "comment"
    if word[0] in "\"'“‘":
        return "string"
    if word[0].isdigit():
        return "number"
    if word in keywords:
        return "keyword"
    if word in builtins:
        return "builtin"
    return None


def _is_protected(position, spans):
    for start, end in spans:
        if start <= position < end:
            return True
    return False


def _match_parentheses(text_widget, content, colors, protected):
    # 括号按嵌套深度循环上色，字符串和注释里的括号不参与
    for index in range(len(colors)):
        tag = f"bracket_{index}"
        text_widget.tag_remove(tag, "1.0", "end")
        text_widget.tag_configure(tag, foreground=colors[index])

    stack = []
    for position, char in enumerate(content):
        if char in BRACKET_OPENERS:
            if _is_protected(position, protected):
                continue
            stack.append(char)
            _tag_span(text_widget, f"bracket_{(len(stack) - 1) % len(colors)}", position, position + 1)
        elif char in BRACKET_CLOSERS:
            if _is_protected(position, protected):
                continue
            if stack and BRACKET_PAIRS[char] == stack[-1]:
                stack.pop()
                _tag_span(text_widget, f"bracket_{len(stack) % len(colors)}", position, position + 1)


def highlight(text_widget, syntaxes: list, function: list, settings: dict):
    keywords = set(syntaxes)
    builtins = set(function)

    for tag in TAGS:
        text_widget.tag_remove(tag, "1.0", "end")

    content = text_widget.get("1.0", "end-1c")
    protected = []

    for match in TOKEN_PATTERN.finditer(content):
        word = match.group()
        tag = _token_tag(word, keywords, builtins)
        if tag is None:
            continue
        _tag_span(text_widget, tag, match.start(), match.end())
        if tag in ("string", "comment"):
            protected.append((match.start(), match.end()))

    _match_parentheses(text_widget, content, settings["highlight"]["including"], protected)
