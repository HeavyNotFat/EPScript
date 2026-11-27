# EPScript

**English** · [简体中文](README.zh-CN.md)

EPScript is a small scripting language implemented in pure Python: a hand-written lexer, a recursive-descent parser, and an evaluator that walks the resulting AST. The pipeline lives in `core/` and imports nothing outside the standard library, so there is no install step and no dependency to manage.

The feature set stays close to the basics: values, arithmetic, `if`, `for`, `while`, functions, arrays, strings, and six built-in functions. The one unusual trait is that every keyword and every bracket has a Chinese spelling next to the ASCII one, and both spellings go through the same parser. Files written the Chinese way use the `.epsc` extension, the ASCII dialect uses `.eps`.

```eps
function fib(n) {
    if (n < 2) {
        return n
    }
    return fib(n - 1) + fib(n - 2)
}

for i from 0 to 10 {
    output(fib(i))
}
```

Numbers are stored as `decimal.Decimal`, so `0.1 + 0.2` prints `0.3` and `7 / 2` prints `3.5`.

## Requirements

- Python 3.12 or newer. The lexer uses f-strings with nested quotes (PEP 701), which older versions reject.
- No third-party packages.
- No packaging yet; the repository itself is the `EPScript` package.

## Getting started

Start the REPL from the repository root:

```
python __init__.py
```

```
>>> output("hi")
hi
>>> var n = 3
>>> 2 ** 10
1024
>>> output(n * n)
9
```

The REPL reads one line at a time, so multi-line programs belong in a file. Both keyword sets are active inside it.

To run one of the sample programs, use the `run` built-in:

```
>>> run("examples/01_hello.eps")
Hello, world!
```

`run` picks the tokenizer mode from the suffix: `.epsc` turns on the Chinese keyword set, anything else stays ASCII. The same function works inside a running program, so files can load other files.

From Python:

```python
import EPScript

path = "examples/01_hello.eps"
source = open(path, encoding="utf-8").read()
result = EPScript.core.interpret(source, False, path, "<module>")
```

The four arguments are the source text, a flag for Chinese keywords, the file name and the module name used in error output. `interpret` returns a string when the program ends on an expression or fails, and `None` when there is nothing to report; printing is done by `output()` while the program runs. `EPScript.run(source)` is a thin wrapper that enables Chinese keywords and is what the REPL calls internally.

A program is a plain UTF-8 text file. There is no build step and no bytecode cache.

### Sample programs

Each file in `examples/` can be loaded with `run("examples/<file>")`.

| File | What it shows |
|:--|:--|
| [`01_hello.eps`](examples/01_hello.eps) | the smallest program, a single `output` call |
| [`02_numbers.eps`](examples/02_numbers.eps) | arithmetic, powers, decimal division |
| [`03_branch.eps`](examples/03_branch.eps) | `if` / `else`, with and without parentheses |
| [`04_loops.eps`](examples/04_loops.eps) | `for` with a step, counting down, `while` |
| [`05_fib.eps`](examples/05_fib.eps) | recursion inside a function |
| [`06_arrays.eps`](examples/06_arrays.eps) | building an array with `+`, and how `+` appends |
| [`07_input.eps`](examples/07_input.eps) | `readline` plus `Integer` and `String` conversion |
| [`08_convert.eps`](examples/08_convert.eps) | formatting numbers, repeating strings |
| [`09_factorial.epsc`](examples/09_factorial.epsc) | the Chinese dialect end to end |

## Comments and layout

`#` starts a comment. It runs to the end of the line, or to the next `#` if there is one on the same line.

```eps
# a whole line
var a = 1    # trailing note
```

A newline ends a statement. A semicolon works too, which is how you fit two statements on one line:

```eps
var a = 1; var b = 2; output(a + b)
```

Indentation does not matter. Braces define blocks, and a block may hold a single statement written on the same line as its header.

## Types

| Type | Literals | Notes |
|:--|:--|:--|
| Integer | `0`, `42`, `-7` | Arbitrary precision, backed by `Decimal`. |
| Float | `3.14`, `0.5` | Must contain a decimal point. |
| String | `"text"`, `'text'` | Escapes: `\n`, `\t`, `\\`, `\"`, `\'`. |
| Boolean | `true`, `false` | `output` prints them as `1` and `0`. |
| Null | `null` | Also the value of a statement that produces nothing. |
| Array | `[1, "two", [3]]`, `[]` | Elements may mix types. |

## Variables

```eps
var total = 0
total = total + 10
output(total)
```

`var` declares a name. Assigning without `var` updates an existing name and raises `NameError` when there is none, which is what catches typos like `toatl`.

Every function call gets a fresh scope whose parent is the scope that made the call. Parameters and `var` declarations in the body stay local. A bare assignment also writes into the current scope, so updating an outer variable from inside a function shadows it instead of changing it.

## Operators

| Binding | Operators | Notes |
|:--|:--|:--|
| 1, tightest | `**` `%` | `2 ** 10` is `1024` |
| 2 | `*` `/` | `/` is exact decimal division: `7 / 2` is `3.5` |
| 3 | `+` `-` | `+` also joins strings and appends to arrays |
| 4, loosest | `==` `!=` `<` `<=` `>` `>=` | comparisons |

Every group is left-associative; `( )` overrides the order.

A few rules are worth knowing up front:

- `+` needs two strings. `"a" + 1` is a `TypeError`; write `"a" + String(1)`.
- `"ab" * 3` repeats a string.
- `array + value` appends exactly one element. `array + [value]` appends the array, it does not concatenate.
- `<`, `<=`, `>`, `>=` work on numbers only. `==` and `!=` work on any two values of the same kind.
- `!` negates a parenthesised condition: `!(a == b)`. There are no `and` / `or` operators; nest the conditions instead.

## Conditionals

```eps
var score = 72

if (score >= 60) {
    output("pass")
} else {
    output("fail")
}
```

Parentheses around the condition are optional, so `if score < 60 { ... }` is valid as well. `else` has to sit on the same line as the closing brace. A body of one statement can stay on the header line:

```eps
function sign(n) {
    if (n < 0) { return "negative" }
    return "other"
}
```

There is no `else if`. Nesting an `if` inside the `else` block is the way to chain conditions.

## Loops

```eps
for i from 1 to 5 {
    output(i)
}

for i from 10 to 0 step -2 {
    output(i)
}

var n = 1
while (n <= 8) {
    output(n)
    n = n * 2
}
```

`for` counts from the first bound to the second, inclusive on both ends, and both bounds must be integers. `step` is optional and defaults to `1`; a negative step counts down. `while` requires the parentheses around its condition.

`break` and `continue` are reserved words and are parsed, but they currently end the whole program instead of the loop. See [Status](#status).

## Functions

```eps
function add(a, b) {
    return a + b
}

output(add(2, 3))
```

The argument count has to match the declaration exactly. A function that reaches its closing brace without `return` yields `null`. Recursion works, bounded by Python's own recursion limit because the evaluator recurses along the AST. Functions are always named: there are no anonymous functions and no default parameter values.

## Arrays

```eps
var squares = []

for i from 1 to 5 {
    squares = squares + i * i
}

output(squares)
output(squares + 36)
output(squares + [36])
```

```
[1, 4, 9, 16, 25]
[1, 4, 9, 16, 25, 36]
[1, 4, 9, 16, 25, 36, [36]]
```

Arrays grow either with `+`, which returns a new array, or in place with `a.append(x)` and `a.添加(x)`. The method form is only reliable as the last statement of a block, which is how [example.eps](TestUnits/example.eps) uses it inside its `for` body; anywhere else the parser loses track of the following line. See [Status](#status).

There is no indexing yet. When printed, elements are separated by commas and strings lose their quotes, so `[1, 2, "x"]` comes out as `[1, 2, x]`.

## Strings

Strings are immutable values with three operations: concatenation with `+`, repetition with `*` and comparison with `==` / `!=`. Anything else is converted first, usually with `String`.

```eps
output("ab" * 3)
output("total: " + String([1, 2, 3]))
```

Empty string literals are rejected by the lexer, and subscripts are not available yet.

## Built-in functions

| Name | Chinese | Call | Notes |
|:--|:--|:--|:--|
| `output` | `输出` | `output(value)` | Prints the value followed by a newline. |
| `readline` | `输入` | `readline(prompt)` | Prints the prompt, returns one line as a String. |
| `Integer` | `整数` | `Integer(value)` | Parses integer text. `Integer(3.9)` fails. |
| `Float` | `小数` | `Float(value)` | Parses a decimal number. |
| `String` | `文本` | `String(value)` | Formats any value as text. |
| `run` | `运行` | `run("file.eps")` | Runs another file; `.epsc` selects Chinese keywords. |

A file loaded with `run` can read the variables of the caller, but the variables it declares stay inside it.

## Chinese keywords and punctuation

Chinese mode accepts English keywords as well, so both can appear in one file. ASCII mode is strict: a full-width bracket there is reported as a non-registered symbol. Identifiers may be Chinese in either mode.

| ASCII | Chinese | Use |
|:--|:--|:--|
| `var` | `设置` | declare or assign |
| `true` | `真` | boolean literal |
| `false` | `假` | boolean literal |
| `null` | `空` | null literal |
| `if` | `如果` | conditional |
| `else` | `否则` | else branch |
| `function` | `函数` | declare a function |
| `for` | `循环` | counted loop |
| `from` | `从` | loop start |
| `to` | `到` | loop end |
| `step` | `每次` | loop step |
| `while` | `重复当` | conditional loop |
| `break` | `停止` | loop control, not wired up |
| `continue` | `跳过` | loop control, not wired up |
| `return` | `返回` | leave a function with a value |

Punctuation is mapped one to one:

| ASCII | Chinese | ASCII | Chinese |
|:--|:--|:--|:--|
| `(` `)` | `（` `）` | `[` `]` | `【` `】` |
| `{` `}` | `「` `」` | `,` | `，` |
| `.` | `。` | `:` | `：` |
| `;` | `；` | `<` `>` | `《` `》` |
| `"` | `“` `”` | `'` | `‘` `’` |
| `!` | `！` |  |  |

Operators such as `=`, `+`, `-`, `*`, `/`, `%` and `&`, `|` stay ASCII in both modes. `。` is the member-access dot, so `甲。添加（1）` is the Chinese spelling of `a.append(1)`.

The example below is `examples/09_factorial.epsc`; it prints `1! = 1` through `5! = 120`.

```epsc
函数 阶乘（甲） 「
    如果 （甲 《= 2） 「
        返回 甲
    」
    返回 甲 * 阶乘（甲 - 1）
」

循环 已 从 1 到 5 「
    输出（文本（已） + “! = ” + 文本（阶乘（已）））
」
```

## Errors

Failures are reported in the shape of a Python traceback, with the offending source line and a caret under the token that caused it:

```
TrackingException/s (the most recent call raised)
  File 'demo.eps', line 2, in '<module>'
        output(toatl)
                ^^^^^
NameError: 'toatl' is not defined
```

The output is coloured with ANSI escapes and follows East Asian character widths, so the caret stays aligned under Chinese source. The REPL switches the Windows console into VT mode before the first prompt.

| Class | Raised when |
|:--|:--|
| `SyntaxError` | The parser cannot match the grammar. |
| `RegistrationError` | The lexer meets a character it does not know. |
| `TypeError` | An operand or argument has the wrong type. |
| `ValueError` | Division or modulo by zero. |
| `NameError` | Reading or reassigning an undeclared name. |
| `OverflowError` | A number leaves the `Decimal` range. |
| `FileNotFoundError` | `run` cannot find the file. |
| `RuntimeError` | A file loaded by `run` failed. |
| `ProgramInternalBugError` | The evaluator itself raised; that is a bug in EPScript, not in the program being run. |

## Project layout

```
EPScript/
├── __init__.py            REPL entry point and run() helper
├── core/
│   ├── __init__.py        interpret(): lex, parse, evaluate
│   ├── token/             lexer, token types, keyword tables
│   ├── parser/            recursive-descent parser and AST nodes
│   ├── interpreter/       evaluator, value types, built-ins
│   └── exception/         error classes and the traceback renderer
├── examples/              the programs used in this README
└── TestUnits/             older scratch programs
```

## Status

Everything documented above was run against the current source. The parts below are recognised by the lexer or parser but do not behave correctly yet; each is a local defect rather than a missing design.

| Construct | What happens |
|:--|:--|
| `else if` | Parser error: `Token cannot appear after previous tokens` |
| `a[0]`, `s[1:3]` | Parsed, but the slice is a raw Python list or str, so printing it raises an internal error |
| `a.append(x)`, `a.添加(x)` | Works only as the last statement of a block; elsewhere the dot-call path skips a token and takes the next statement with it |
| `break`, `continue` | The loop flag escapes its loop and ends the program |
| `""` | The lexer reads the closing quote as a new string: `String is not closed` |
| `&`, `\|` | Lexed, but no parser rule uses them |
| `} else { ... }` on one line | The closing brace is left over: parser error |
| `for ... { ... }` on one line | Python `TypeError` from the `ForNode` constructor |
| `output(true)` | Prints `1` / `0`; the boolean keeps that text internally and only its `repr` says `true` / `false` |
| `1 == 1.0` | `false`; equality compares the values as written |

Also missing: a command-line runner for `.eps` files, a test suite, and packaging. The two programs in [TestUnits/](TestUnits/) are older samples that read a number and print a Fibonacci list; they still run, but they lean on the `.append` quirk above.
