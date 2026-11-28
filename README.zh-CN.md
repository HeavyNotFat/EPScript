# EPScript

[English](README.md) · **简体中文**

EPScript 是用纯 Python 实现的小型脚本语言，分为三段：手写的词法分析、递归下降的语法分析，以及遍历 AST 的求值器。整条流水线都在 `core/` 下，只用到标准库，所以不用安装，也没有依赖要管。

<<<<<<< HEAD
语法刻意保持在基础范围内：值、算术、`if`、`for`、`while`、函数、类、数组、字符串，再加六个内置函数。比较特别的一点是，每个关键字和每种括号除了 ASCII 写法之外还有一个中文写法，两种写法共用同一套语法分析。用中文方言写的文件以 `.epsc` 结尾，用 ASCII 方言的以 `.eps` 结尾。
=======
语法刻意保持在基础范围内：值、算术、`if`、`for`、`while`、函数、数组、字符串，再加六个内置函数。比较特别的一点是，每个关键字和每种括号除了 ASCII 写法之外还有一个中文写法，两种写法共用同一套语法分析。用中文方言写的文件以 `.epsc` 结尾，用 ASCII 方言的以 `.eps` 结尾。
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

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

数字以 `decimal.Decimal` 存储，所以 `0.1 + 0.2` 打印出来是 `0.3`，`7 / 2` 是 `3.5`。

## 环境要求

- Python 3.12 或更高。词法分析器里用了带嵌套引号的 f-string（PEP 701），更早的版本解析不了。
- 不依赖第三方包。
- 还没有做打包，仓库本身就是名为 `EPScript` 的包。

## 快速开始

在仓库根目录启动交互环境：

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

交互环境一次只读一行，所以多行程序要写进文件。两种关键字在这个环境里同时可用。

跑示例程序用内置的 `run`：

```
>>> run("examples/01_hello.eps")
Hello, world!
```

`run` 按后缀选择分词模式：`.epsc` 打开中文关键字，其它后缀保持 ASCII。它也能在程序内部调用，所以文件可以加载别的文件。

从 Python 里调用：

```python
import EPScript

path = "examples/01_hello.eps"
source = open(path, encoding="utf-8").read()
result = EPScript.core.interpret(source, False, path, "<module>")
```

四个参数依次是源码文本、是否启用中文关键字、报错里显示的文件名和模块名。程序以表达式结尾或者中途失败时，`interpret` 返回一个字符串；没有可报告的内容时返回 `None`；运行期间打印什么由 `output()` 自己负责。`EPScript.run(source)` 是打开中文关键字的简写，交互环境内部调的就是它。

程序就是一个 UTF-8 文本文件，没有构建步骤，也没有字节码缓存。

### 示例程序

`examples/` 下的文件都可以用 `run("examples/<文件名>")` 加载。

| 文件 | 内容 |
|:--|:--|
| [`01_hello.eps`](examples/01_hello.eps) | 最短的程序，一次 `output` 调用 |
| [`02_numbers.eps`](examples/02_numbers.eps) | 算术、乘方、小数除法 |
<<<<<<< HEAD
| [`03_branch.eps`](examples/03_branch.eps) | `if` / `else if` / `else`，带括号和不带括号的条件 |
| [`04_loops.eps`](examples/04_loops.eps) | 带步长的 `for`、倒着数、`while`、`break` 和 `continue` |
| [`05_fib.eps`](examples/05_fib.eps) | 函数里的递归 |
| [`06_arrays.eps`](examples/06_arrays.eps) | 用两种方式建数组，再按下标和切片取出来 |
| [`07_input.eps`](examples/07_input.eps) | `readline` 配合 `Integer` 和 `String` 转换 |
| [`08_convert.eps`](examples/08_convert.eps) | 数字转文本、字符串重复 |
| [`09_factorial.epsc`](examples/09_factorial.epsc) | 走完整套中文方言 |
| [`10_text.eps`](examples/10_text.eps) | 字符串的下标、切片和重复 |
| [`11_class.eps`](examples/11_class.eps) | 带构造方法、读写字段的方法的类 |
| [`12_class.epsc`](examples/12_class.epsc) | 中文方言下的同一个例子 |
=======
| [`03_branch.eps`](examples/03_branch.eps) | `if` / `else`，带括号和不带括号的条件 |
| [`04_loops.eps`](examples/04_loops.eps) | 带步长的 `for`、倒着数、`while` |
| [`05_fib.eps`](examples/05_fib.eps) | 函数里的递归 |
| [`06_arrays.eps`](examples/06_arrays.eps) | 用 `+` 往数组里加元素，以及 `+` 的追加语义 |
| [`07_input.eps`](examples/07_input.eps) | `readline` 配合 `Integer` 和 `String` 转换 |
| [`08_convert.eps`](examples/08_convert.eps) | 数字转文本、字符串重复 |
| [`09_factorial.epsc`](examples/09_factorial.epsc) | 走完整套中文方言 |
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

## 注释与书写格式

`#` 开始一段注释，到行尾结束；同一行里再遇到一个 `#` 也会提前结束。

```eps
# 整行注释
var a = 1    # 行尾注释
```

换行结束一条语句，分号也可以，用来把两条语句写在同一行：

```eps
var a = 1; var b = 2; output(a + b)
```

缩进不影响语义，块由花括号划定；只含一条语句的块可以和块头写在同一行。

## 类型

| 类型 | 字面量 | 说明 |
|:--|:--|:--|
| Integer | `0`、`42`、`-7` | 任意精度，底层是 `Decimal` |
| Float | `3.14`、`0.5` | 必须带小数点 |
| String | `"text"`、`'text'` | 转义支持 `\n`、`\t`、`\\`、`\"`、`\'` |
<<<<<<< HEAD
| Boolean | `true`、`false` | 打印成 `true` 和 `false` |
=======
| Boolean | `true`、`false` | `output` 打印成 `1` 和 `0` |
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df
| Null | `null` | 一条不产生值的语句也会得到它 |
| Array | `[1, "two", [3]]`、`[]` | 元素类型可以混在一起 |

## 变量

```eps
var total = 0
total = total + 10
output(total)
```

`var` 负责声明。不带 `var` 的赋值只更新已有名称，名字不存在就抛 `NameError`，`toatl` 这类拼写错误就是这样被拦下来的。

每次函数调用都会开一个新的作用域，它的父作用域是发起调用的那一层。参数和函数体里的 `var` 留在本地。普通赋值写进当前作用域，所以在函数里改外层变量只是遮蔽它，不会真的改到外层。

## 运算符

| 结合力 | 运算符 | 说明 |
|:--|:--|:--|
| 1（最紧） | `**` `%` | `2 ** 10` 得 `1024` |
| 2 | `*` `/` | `/` 是精确的小数除法：`7 / 2` 得 `3.5` |
| 3 | `+` `-` | `+` 同时用于拼字符串和往数组追加 |
| 4（最松） | `==` `!=` `<` `<=` `>` `>=` | 比较 |

同级左结合，`( )` 可以改变顺序。

几条容易踩的规则：

- `+` 要求两边都是字符串。`"a" + 1` 是 `TypeError`，要写成 `"a" + String(1)`。
- `"ab" * 3` 重复字符串。
- `array + value` 只追加一个元素。`array + [value]` 追加的是那个数组本身，不是拼接。
- `<`、`<=`、`>`、`>=` 只对数字有效；`==` 和 `!=` 对任意两个同类值都有效。
- `!` 取反一个加了括号的条件：`!(a == b)`。没有 `and` / `or`，需要并联条件时只能嵌套。

## 条件

```eps
var score = 72

if (score >= 60) {
    output("pass")
} else {
    output("fail")
}
```

条件外面的括号可以省略，`if score < 60 { ... }` 也是合法的。`else` 必须和右花括号在同一行。只有一条语句的块可以留在块头那一行：

```eps
function sign(n) {
    if (n < 0) { return "negative" }
    return "other"
}
```

<<<<<<< HEAD
条件可以用 `else if` 串联，单行块在两个分支上都能用：

```eps
var points = 72

if (points >= 90) {
    output("excellent")
} else if (points >= 60) {
    output("pass")
} else {
    output("fail")
}

if (points >= 60) { output("passed") } else { output("failed") }
```
=======
没有 `else if`，要串联条件就在 `else` 块里再嵌一层 `if`。
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

## 循环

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

`for` 从第一个边界数到第二个边界，两端都包含，两个边界都必须是整数。`step` 可以省略，默认 `1`，写负数就倒着数。`while` 的条件外面的括号是必需的。

<<<<<<< HEAD
`break` 跳出最内层循环，`continue` 直接进入下一轮：

```eps
var total = 0

for i from 1 to 10 {
    if (i == 6) {
        break
    }
    if (i % 2 == 0) {
        continue
    }
    total = total + i
}

output(total)
```
=======
`break` 和 `continue` 是保留字，也能解析，但目前会结束整个程序而不是结束循环，详见下面的「现状」。
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

## 函数

```eps
function add(a, b) {
    return a + b
}

output(add(2, 3))
```

实参个数必须和声明完全一致。函数走完花括号还没执行到 `return`，返回 `null`。递归可以用，上限是 Python 自己的递归深度，因为求值器是沿着 AST 递归下去的。函数一定有名字，没有匿名函数，也没有默认参数。

<<<<<<< HEAD
## 类

类就是一个装方法的块。`类` 后面跟类名和一个只放 `函数` 的块；拿类名调用就造出实例，名为 `init` 或 `初始化` 的方法会当构造方法执行：

```epsc
类 计数器 「
    函数 初始化（起点） 「
        自身。值 = 起点
    」

    函数 加一（） 「
        自身。值 = 自身。值 + 1
        返回 自身。值
    」

    函数 显示（） 「
        输出（“计数器：” + 文本（自身。值））
    」
」

设置 甲 = 计数器（10）
甲。显示（）
甲。加一（）
甲。显示（）
```

```
计数器：10
计数器：11
```

`self` / `自身` 在每个方法里都指向当前实例。字段靠赋值产生，没有单独的声明块；读一个从没赋过值的字段会报 `NameError`。返回实例的方法可以接着往下点，`袋。放（1）。放（2）` 是合法的；从数组下标或函数返回值拿到实例也一样，`列表【0】。显示（）`、`造一个（）。显示（）`。

几条规则：

- 字段跟着实例走，同一个类的两个实例除了方法表之外不共享东西
- 没有构造方法却给类传了参数，报 `TypeError`
- 两个实例用 `==` 比的是不是同一个对象，分别构造的两个点永远不相等
- 方法名就是普通标识符，所以 `step` 这种关键字不能当方法名
- 打印实例得到 `<Point instance>`

构造方法按名字找，`init` 和 `初始化` 两种写法在两种方言下都认。

=======
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df
## 数组

```eps
var squares = []

for i from 1 to 5 {
    squares = squares + i * i
}

output(squares)
<<<<<<< HEAD
output(squares[0])
output(squares[1:3])
output(squares[-1])
output(squares + 36)
output(squares)
=======
output(squares + 36)
output(squares + [36])
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df
```

```
[1, 4, 9, 16, 25]
<<<<<<< HEAD
1
[4, 9]
25
[1, 4, 9, 16, 25, 36]
[1, 4, 9, 16, 25]
```

`+` 返回新数组，不动左边那个，所以最后一行还是五个元素。`a.append(x)` 和 `a.添加(x)` 才是原地追加。`array + [value]` 追加的是那个数组本身，不是它的元素。

一个下标取元素，两个或三个下标取切片，负索引从末尾数起。越界会报 `ValueError`。打印时元素之间用逗号隔开，字符串不带引号，所以 `[1, 2, "x"]` 显示成 `[1, 2, x]`。

## 字符串

字符串是不可变的，可以用 `+` 拼接、用 `*` 重复、用 `==` / `!=` 比较，下标规则和数组一样：

```eps
var word = "EPScript"

output(word[0])
output(word[0:2])
output(word[0:8:2])
output("ab" * 3)
output("total: " + String(123))
```

```
E
EP
ESrp
ababab
total: 123
```

单下标返回一个字符，双下标返回子串。别的类型要先转换，一般用 `String`。
=======
[1, 4, 9, 16, 25, 36]
[1, 4, 9, 16, 25, 36, [36]]
```

数组可以用 `+` 扩容（返回新数组），也可以用 `a.append(x)` 或 `a.添加(x)` 原地追加。方法形式只在它是一条块的末尾时可靠，[example.eps](TestUnits/example.eps) 就是在 `for` 体末尾这么用的；放在别处，语法分析会跟丢下一行。

目前还不能按下标取值。打印时元素之间用逗号隔开，字符串不带引号，所以 `[1, 2, "x"]` 显示成 `[1, 2, x]`。

## 字符串

字符串是不可变值，能做的只有三件事：用 `+` 拼接、用 `*` 重复、用 `==` / `!=` 比较。别的类型要先转换，一般用 `String`。

```eps
output("ab" * 3)
output("total: " + String([1, 2, 3]))
```

空的字符串字面量会被词法分析器拒掉，下标取值也还不能用。
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

## 内置函数

| 名称 | 中文 | 调用 | 说明 |
|:--|:--|:--|:--|
| `output` | `输出` | `output(value)` | 打印值，后接换行 |
| `readline` | `输入` | `readline(prompt)` | 先打印提示，再读一行，返回 String |
| `Integer` | `整数` | `Integer(value)` | 按整数解析，`Integer(3.9)` 会失败 |
| `Float` | `小数` | `Float(value)` | 按小数解析 |
| `String` | `文本` | `String(value)` | 把任意值格式化成文本 |
| `run` | `运行` | `run("file.eps")` | 运行另一个文件，`.epsc` 会启用中文关键字 |

用 `run` 加载的文件能读到调用方已有的变量，但它自己声明的变量留在文件内部。

## 中文关键字与标点

中文模式同时接受英文关键字，所以两种写法可以出现在同一个文件里。ASCII 模式是严格的，那里出现全角括号会报“未注册的符号”。标识符在两种模式下都可以是中文。

| ASCII | 中文 | 用途 |
|:--|:--|:--|
| `var` | `设置` | 声明或赋值 |
| `true` | `真` | 布尔字面量 |
| `false` | `假` | 布尔字面量 |
| `null` | `空` | 空值字面量 |
| `if` | `如果` | 条件 |
| `else` | `否则` | 否则分支 |
| `function` | `函数` | 声明函数 |
| `for` | `循环` | 计数循环 |
| `from` | `从` | 循环起点 |
| `to` | `到` | 循环终点 |
| `step` | `每次` | 循环步长 |
| `while` | `重复当` | 条件循环 |
<<<<<<< HEAD
| `break` | `停止` | 跳出最内层循环 |
| `continue` | `跳过` | 进入下一轮 |
| `return` | `返回` | 带返回值离开函数 |
| `class` | `类` | 声明类 |
| `self` | `自身` | 方法里的当前实例 |
=======
| `break` | `停止` | 循环控制，还没接上 |
| `continue` | `跳过` | 循环控制，还没接上 |
| `return` | `返回` | 带返回值离开函数 |
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df

标点是一一对应的：

| ASCII | 中文 | ASCII | 中文 |
|:--|:--|:--|:--|
| `(` `)` | `（` `）` | `[` `]` | `【` `】` |
| `{` `}` | `「` `」` | `,` | `，` |
| `.` | `。` | `:` | `：` |
| `;` | `；` | `<` `>` | `《` `》` |
| `"` | `“` `”` | `'` | `‘` `’` |
| `!` | `！` |  |  |

`=`、`+`、`-`、`*`、`/`、`%`、`&`、`|` 这类运算符两种模式下都保持 ASCII。`。` 就是成员访问的点，`甲。添加（1）` 是 `a.append(1)` 的中文写法。

下面的例子是 `examples/09_factorial.epsc`，输出 `1! = 1` 到 `5! = 120`。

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

## 错误

报错的形状照着 Python 的 traceback 来，会给出出错的那一行，并在出问题的那段记号下面打一串 `^`：

```
TrackingException/s (the most recent call raised)
  File 'demo.eps', line 2, in '<module>'
        output(toatl)
                ^^^^^
NameError: 'toatl' is not defined
```

输出带 ANSI 颜色，并且按东亚字符宽度计算偏移，所以中文源码下面的 `^` 也能对齐。交互环境启动时会先把 Windows 控制台切到 VT 模式。

| 类 | 什么时候抛 |
|:--|:--|
| `SyntaxError` | 语法分析匹配不上 |
| `RegistrationError` | 词法分析遇到不认识的字符 |
| `TypeError` | 运算符或实参类型不对 |
<<<<<<< HEAD
| `ValueError` | 除以零、对零取模，或下标越界 |
=======
| `ValueError` | 除以零或对零取模 |
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df
| `NameError` | 读写没有声明过的名称 |
| `OverflowError` | 数字超出 `Decimal` 的范围 |
| `FileNotFoundError` | `run` 找不到文件 |
| `RuntimeError` | `run` 加载的文件运行失败 |
| `ProgramInternalBugError` | 求值器自己抛了异常，属于 EPScript 的 bug，不是被运行程序的错 |

## 目录结构

```
EPScript/
├── __init__.py            交互环境入口和 run() 简写
├── core/
│   ├── __init__.py        interpret()：词法、语法、求值
│   ├── token/             词法分析器、记号类型、关键字表
│   ├── parser/            递归下降语法分析与 AST 节点
│   ├── interpreter/       求值器、值类型、内置函数
│   └── exception/         错误类和报错渲染
├── examples/              本文用到的示例程序
└── TestUnits/             更早的草稿程序
```

## 现状

<<<<<<< HEAD
上面写到的内容都按当前源码跑过。还没做的是设计上就没写的部分，不是缺陷：

| 缺什么 | 说明 |
|:--|:--|
| `and` / `or` | `&` 和 `|` 能识别，但没有语法规则用到它们；条件只能嵌套 |
| 元素赋值 | 没有 `a[0] = 1` 这种写法；数组靠 `+` 和 `append` 增长 |
| 继承、类级字段 | 类只是平铺的方法表，没有 `extends`，类本身也不存共享状态 |
| 省略起点 | `a[:3]` 不行，得写成 `a[0:3]` |
| 命令行入口 | `.eps` 文件要通过 `run()` 或 `core.interpret` 跑 |
| 测试套件 | [TestUnits/](TestUnits/) 里是两个示例程序，不是测试 |
| 打包 | 没有 `pyproject.toml`，仓库本身就是包 |
=======
上面写到的内容都按当前源码跑过。下面的写法能被词法或语法识别，但行为还不对；每一条都是局部缺陷，不是设计上的缺失。

| 写法 | 现在的表现 |
|:--|:--|
| `else if` | 语法报错：`Token cannot appear after previous tokens` |
| `a[0]`、`s[1:3]` | 能解析，但切片直接返回 Python 的 list / str，打印时会触发内部错误 |
| `a.append(x)`、`a.添加(x)` | 只有作为块内最后一条语句才可靠；放在别处，点调用会多吃一个记号，把下一条语句一起吞掉 |
| `break`、`continue` | 循环标志会跑出循环，直接结束整个程序 |
| `""` | 词法分析器把结尾的引号当成新字符串的开头：`String is not closed` |
| `&`、`\|` | 能识别，但没有语法规则用到它们 |
| 单行的 `} else { ... }` | 右花括号没被消费掉，语法报错 |
| 单行的 `for ... { ... }` | `ForNode` 构造参数对不上，报 Python 的 `TypeError` |
| `output(true)` | 打印 `1` / `0`；布尔值内部存的就是这两个文本，只有 `repr` 会显示 `true` / `false` |
| `1 == 1.0` | 结果是 `false`，相等比较比的是字面量文本 |

另外还缺：`.eps` 文件的命令行入口、测试套件、打包。[TestUnits/](TestUnits/) 里是两个更早的示例程序，读一个数字并打印斐波那契数列；它们现在仍然能跑，但依赖上面提到的 `.append` 那个毛病。
>>>>>>> 73b03bba49ffa7595bcfc6c7544305f4ecc1d9df
