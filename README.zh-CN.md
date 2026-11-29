# EPScript

[English](README.md) · **简体中文**

EPScript 是用纯 Python 实现的小型脚本语言，分为三段：手写的词法分析、递归下降的语法分析，以及遍历 AST 的求值器。整条流水线都在 `core/` 下，只用到标准库，所以不用安装，也没有依赖要管。

语法刻意保持在基础范围内：值、算术、逻辑运算、`if`、`for`、`while`、函数、类、数组、字典、字符串、跨文件导入与内置库、指针与内存、礼貌标记（默认关闭）与薛定谔值，再加十个内置函数。比较特别的一点是，每个关键字和每种括号除了 ASCII 写法之外还有一个中文写法，两种写法共用同一套语法分析。用中文方言写的文件以 `.epsc` 结尾，用 ASCII 方言的以 `.eps` 结尾。`core/libs` 里放着随解释器发布的库，Python 写的库通过 `core/bridge` 兼容层接进来。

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
| [`13_oop.eps`](examples/13_oop.eps) | 继承、`super`、抽象方法、静态方法、私有字段和 `toString` |
| [`14_oop.epsc`](examples/14_oop.epsc) | 中文方言下的同一套 OOP 写法 |
| [`15_import.eps`](examples/15_import.eps) | 用 `from ... import ...` 取两个名字，其中一个起了别名 |
| [`16_import.epsc`](examples/16_import.epsc) | 中文方言下的同一份导入 |
| [`17_library.eps`](examples/17_library.eps) | 从内置库 `math` 和 Python 写的 `text` 里取名字 |
| [`18_bridge.eps`](examples/18_bridge.eps) | 给 Python 端的 `EPScript.load` 调的脚本，只有函数定义 |
| [`19_logic.eps`](examples/19_logic.eps) | `and` / `or` / `not` 组合条件，包括函数里的短路判断 |
| [`20_pointer.eps`](examples/20_pointer.eps) | `@` / `$` 和 `memory()`，读写变量和内存格 |
| [`21_linked_list.eps`](examples/21_linked_list.eps) | 用 `memory(2)` 做节点、指针做 next 的链表 |
| [`22_dict.eps`](examples/22_dict.eps) | 字典的字面量、读写、方法和类字段里的字典 |
| [`23_polite.eps`](examples/23_polite.eps) | 礼貌标记控制计数循环的折叠档位（默认关闭，需开启） |
| [`24_schrodinger.eps`](examples/24_schrodinger.eps) | `?(...)` 的叠加、坍缩和返回 |
| [`25_cache.eps`](examples/25_cache.eps) | `set_cache` 开关、纯循环状态缓存和不同代码复用 |
| [`26_lru.eps`](examples/26_lru.eps) | 纯函数自动缓存、LRU 上限和递归 fib |
| [`mathlib.eps`](examples/mathlib.eps) | 上面两个例子导入的模块 |

## IDLE

图形界面在 `idle/` 下，从仓库根目录启动：

```
python -m idle
```

布局照着 toylang 的 IDLE：左边行号栏，`Edit` / `View` / `Run` 三个菜单，运行结果另开一个窗口收。

![编辑器、补全弹窗和运行窗口](docs/idle.png)

- `F5` 跑整个文件，`Alt+F5` 跑选中部分。运行窗口里输出是蓝色、报错是红色，最后一行是 `Run finished with exit code 0` 或 `-1`；跑挂了还会在编辑器里标出报错行并把光标移过去
- 边打字边补全（两个字就够），输入 `.` 或 `。` 弹成员列表，`Ctrl+Space` 手动唤出。候选包括关键字、内置函数、文件里已有的名字和文件里定义的方法
- 括号和引号自动成对。再打一次收尾符号是跳过而不是重复插入，`Backspace` 删掉空的一对，选中一段再打开符号会把它包起来
- 光标在一对括号中间按 `Enter`，直接把块撑开并把光标停在缩进行；空行上打收尾括号会先退一级缩进
- `Tab` 展开代码片段：`if`、`while`、`for`、`function`、`class`、`var`、`from`，以及中文的 `如果`、`重复当`、`循环`、`函数`、`类`、`设置`、`导入`
- `Ctrl+/` 给选中行加/去 `#` 注释；光标旁边的括号会和它的配对括号一起高亮
- `readline` 走运行窗口底部的输入行，程序在等待期间自己的状态不丢
- `Ctrl+Shift+P` 打开偏好设置：字体、字号，预览用的是真正的高亮器
- 颜色和默认字体来自 [idle/settings.json](idle/settings.json)，偏好设置写入 [idle/config.json](idle/config.json)，下次启动读的是它
- 默认字体 JetBrains Mono 10，窗口默认竖版 560x700；机器上没有这个字体时依次退回 Consolas、Menlo、Tk 固定字体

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
| Boolean | `true`、`false` | 打印成 `true` 和 `false` |
| Null | `null` | 一条不产生值的语句也会得到它 |
| Array | `[1, "two", [3]]`、`[]` | 元素类型可以混在一起 |
| Dict | `{"a": 1}`、`{}` | 键必须是 String，保留插入顺序 |
| Superposition | `?(1, 2)`、`？(1，2)` | 未观测时保持多个候选，观测时坍缩成一个 |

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
| 4 | `==` `!=` `<` `<=` `>` `>=` | 比较 |
| 5 | `not` `!` | 取反，`not a == b` 按 `not (a == b)` 算 |
| 6 | `and` `&` | 两边都真才为真，短路 |
| 7（最松） | `or` `\|` | 有一边真就为真，短路 |

同级左结合，`( )` 可以改变顺序。

几条容易踩的规则：

- `+` 要求两边都是字符串。`"a" + 1` 是 `TypeError`，要写成 `"a" + String(1)`。
- `"ab" * 3` 重复字符串。
- `array + value` 只追加一个元素。`array + [value]` 追加的是那个数组本身，不是拼接。
- `<`、`<=`、`>`、`>=` 只对数字有效；`==` 和 `!=` 对任意两个同类值都有效。
- `and` / `or` 把两边当条件看，结果一定是 `true` 或 `false`，并且短路：`a and b` 在 `a` 为假时不算 `b`，`a or b` 在 `a` 为真时不算 `b`。
- `not` 是前缀，比比较松、比 `and` 紧；`&`、`|`、`!` 和 `and`、`or`、`not` 完全等价。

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

条件里可以写 `and` / `or` / `not`（中文 `并且` / `或者` / `非`），结果是布尔值，短路求值：

```eps
var score = 72

if (score >= 60 and score < 90) {
    output("pass")
}

if (score < 60 or score >= 90) {
    output("need review")
}

if (not (score == 0)) {
    output("has score")
}
```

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

## 函数

```eps
function add(a, b) {
    return a + b
}

output(add(2, 3))
```

实参个数必须和声明完全一致。函数走完花括号还没执行到 `return`，返回 `null`。递归可以用，上限是 Python 自己的递归深度，因为求值器是沿着 AST 递归下去的。函数一定有名字，没有匿名函数，也没有默认参数。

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

### 构造方法

类里名叫 `init`（中文 `初始化`）的方法就是构造方法，`类名(...)` 时执行。它也跟着继承走：子类没写自己的 `init` 就用父类的，写了就可以用 `super.init(...)` 调父类那份。一个类完全没有构造方法时，调用它不能传参数。

### 继承

```eps
class Animal {
    function init(name) {
        self._name = name
    }

    function speak() {
        return "..."
    }

    function describe() {
        return self._name + " says " + self.speak()
    }
}

class Dog extends Animal {
    function init(name) {
        super.init(name)
    }

    function speak() {
        return "woof"
    }
}

var d = Dog("Rex")
output(d.describe())
```

```
Rex says woof
```

`extends`（中文 `继承`）后面写父类，中文方言就是 `类 狗 继承 动物`。`super`（中文 `父类`）从**定义这个方法的类**的父类开始找，所以三层继承也能一层一层往上调。

### 多态

`describe` 写在 `Animal` 里，但 `self.speak()` 会走到 `Dog.speak`：方法先在实例自己的类上找，没有再往上找。`isinstance(值, 类)`（中文 `属于`）用来判断一个值是不是某个类或它的某个父类的实例：

```eps
class Animal {
    function speak() {
        return "..."
    }

    function describe() {
        return "it says " + self.speak()
    }
}

class Dog extends Animal {
    function speak() {
        return "woof"
    }
}

output(Animal().describe())
output(Dog().describe())
output(isinstance(Dog(), Animal))
```

```
it says ...
it says woof
true
```

### 抽象

`abstract function`（中文 `抽象 函数`）声明一个只有签名、没有实现的方法。只要类里还有没被实现的抽象方法，它就不能被创建：

```eps
class Shape {
    abstract function area() {
    }
}

class Square extends Shape {
    function init(side) {
        self._side = side
    }

    function area() {
        return self._side * self._side
    }
}

output(Square(3).area())
```

```
9
```

写 `var s = Shape()` 会报 `'Shape' is abstract, 'area' has no implementation`。

### 静态方法

`static function`（中文 `静态 函数`）属于类而不是实例，用 `类名.方法名()` 调用，方法里没有 `self`：

```eps
class Unit {
    static function name() {
        return "cm2"
    }
}

output(Unit.name())
```

```
cm2
```

在实例上调用静态方法、或者在类上调用实例方法，都是报错。

### 封装

名字以 `_` 开头的成员是私有的：只有同一个类或者子类的方法能读写，外面碰它就是 `NameError`。

```eps
class Counter {
    function init() {
        self._count = 0
    }

    function bump() {
        self._count = self._count + 1
        return self._count
    }
}

var c = Counter()
output(c.bump())
```

这段打印 `1`；从外面直接写 `c._count` 会报 `'_count' is private to 'Counter'`。方法也一样，`_helper()` 只能从类内部调。

### 打印

实例定义了 `toString`（中文 `转文本`）之后，`output` 和 `String` 都用它来决定实例长什么样：

```eps
class Point {
    function init(x, y) {
        self.x = x
        self.y = y
    }

    function toString() {
        return "(" + String(self.x) + ", " + String(self.y) + ")"
    }
}

output(Point(1, 2))
output(String(Point(3, 4)))
```

```
(1, 2)
(3, 4)
```

没有 `toString` 时，打印实例得到 `<Point instance>`。

几条规则：

- 字段跟着实例走，同一个类的两个实例除了方法表之外不共享东西
- 没有构造方法却给类传了参数，报 `TypeError`
- 两个实例用 `==` 比的是不是同一个对象，分别构造的两个点永远不相等
- 方法名就是普通标识符，所以 `step`、`super`、`static` 这些关键字不能当方法名

## 数组

```eps
var squares = []

for i from 1 to 5 {
    squares = squares + i * i
}

output(squares)
output(squares[0])
output(squares[1:3])
output(squares[-1])
output(squares + 36)
output(squares)
```

```
[1, 4, 9, 16, 25]
1
[4, 9]
25
[1, 4, 9, 16, 25, 36]
[1, 4, 9, 16, 25]
```

`+` 返回新数组，不动左边那个，所以最后一行还是五个元素。`a.append(x)` 和 `a.添加(x)` 才是原地追加。`array + [value]` 追加的是那个数组本身，不是它的元素。

一个下标取元素，两个或三个下标取切片，负索引从末尾数起。越界会报 `ValueError`。打印时元素之间用逗号隔开，字符串不带引号，所以 `[1, 2, "x"]` 显示成 `[1, 2, x]`。

## 字典

字典用花括号写，键必须是字符串，插入顺序会保留：

```eps
var user = {
    "name": "Ada",
    "age": 36
}

output(user["name"])      # Ada
user["age"] = 37
user["lang"] = "EPScript"
output(user)              # {"name": Ada, "age": 37, "lang": EPScript}
```

- `{}` 是空字典，`d[key]` 读，`d[key] = value` 写；键不存在就新增
- 读不存在的键报 `NameError`，键不是 String 报 `TypeError`
- 字典不能切片，`d["a":"b"]` 报 `TypeError`
- `==` / `!=` 会逐键比较值
- 打印成 `{"a": 1, "b": 2}`，键带引号，值按 `output` 的规则

方法（英文 / 中文）：

| 调用 | 作用 |
|:--|:--|
| `d.set(key, value)` / `d.设置(key, value)` | 写入，等价于 `d[key] = value` |
| `d.get(key)` / `d.get(key, default)` / `d.取(...)` | 取，缺失返回 `null` 或默认值 |
| `d.has(key)` / `d.有(key)` | 是否存在，返回 Boolean |
| `d.remove(key)` / `d.删除(key)` | 删除并返回旧值，缺失返回 `null` |
| `d.keys()` / `d.键()` | 键的数组，按插入顺序 |
| `d.values()` / `d.值()` | 值的数组 |
| `d.length()` / `d.长度()` | 键的个数 |
| `d.clear()` / `d.清空()` | 清空 |

示例是 [`22_dict.eps`](examples/22_dict.eps)。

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

## 指针与内存

`@` 取变量的地址，`$` 读指针指向的值，`$p = 值` 写给指针指向的位置。两个符号在两种方言里都保持 ASCII：

```eps
var value = 10
var pointer = @value

output($pointer)
$pointer = 42
output(value)
```

`memory(n)` 分配 n 格内存，返回指向第一格的指针；`p + k` / `p - k` 在块内移动，越界报 `ValueError`：

```eps
var block = memory(3)
$block = "a"
$(block + 1) = "b"
output($block)
output($(block + 1))
```

几条规则：

- `@` 只能取变量的地址；表达式、函数返回值、数组元素、类字段都不行
- 变量指针不能偏移，`p + 1` 报 `TypeError`
- 内存指针只能落在 `[0, size)` 里，读写都走 `$`
- 指针打印成 `<pointer 0>` 或 `<pointer to 'value'>`
- `@`、`$` 是前缀，但后缀 `.` / `[]` 先结合：`$self.pointer` 等于 `$(self.pointer)`；`$p + 1` 仍是“先取值再加一”，要偏移后再取值就写 `$(p + 1)`
- `@参数` 取的是参数这一格；要让函数持有调用方的变量，直接传 `@x` 进来并保存这个指针，不要再 `@` 一次

示例是 [`20_pointer.eps`](examples/20_pointer.eps)，输出 `10`、`42`、`a`、`b`。用这套东西写的链表在 [`21_linked_list.eps`](examples/21_linked_list.eps)：每个节点占两格内存，`$(node + 1)` 存下一个节点。

## 礼貌优化

礼貌优化默认关闭。先打开开关：

```python
import core
core.set_politeness(True)   # True 开启，False 关闭
```

也可以按次传：`core.interpret(..., politeness_enabled=True)`、`interpreter.run(..., politeness_enabled=True)`、`EPScript.run(code, politeness_enabled=True)`。开关本身是 `core.interpreter.POLITENESS_ENABLED`，默认 `False`，`set_politeness` 改的就是它。

打开后，语句前面可以堆敬语词，解释器会把这段代码的优化档位调高：

```eps
please var note = "普通"

could you please kindly function count(n) {
    var total = 0
    for i from 1 to n {
        total = total + 1
    }
    return total
}
```

语句后面写 `or else!` 会把这段代码打回调试档：

```eps
var total = 0
for i from 1 to 100 {
    total = total + 1
} or else!
```

敬语词是 `could`、`you`、`please`、`kindly`，中文对应 `能否`、`您`、`请`、`恳请`。连续写几个就算几级：

| 写法 | 档位 | 效果 |
|:--|:--|:--|
| `please` / `请` | 1 | 普通代码 |
| 两个及以上敬语词 | >=2 | 优化档，简单计数循环直接折叠 |
| `or else!` / `或者 否则！` | -1 | 调试档，不折叠也不缓存 |

函数定义前的敬语会存进函数里，之后调用这个函数时函数体沿用同一档位。`or else!` 会跟着这次调用走进被调函数，函数里的计数循环也不优化。具体折叠规则见下一节。

开关关闭时，`please`、`could you please kindly` 和 `or else!` 仍然能解析，但全部按普通档位执行；上面的档位效果只在开启后生效。关闭礼貌优化不影响普通计数循环自己的缓存。

## 薛定谔值

`?(...)` 生成一个同时装着多个候选的值：

```eps
var x = ?(1, 2, 3)

output(x)        # 1、2、3 里的一个
output(x)        # 和上一行相同，已经坍缩了

var y = x + 100  # 算术运算也是观测
output(y)

function pick() {
    return ?("red", "green", "blue")
}

output(pick())   # return 时坍缩
```

- 赋值、传参不观测，值保持叠加态；打印、`String()`、算术、比较、`if` / `while` 条件、`return` 才会触发坍缩
- 坍缩后固定成选中的值，之后多次观测结果一致
- 候选值是随机选的，没有概率权重；嵌套的叠加值会递归坍缩
- 中文模式写 `？（1，2）`
- 语言用 `var` 声明，没有 `let`

## 速率优化

解释器会识别一种很窄的计数循环：循环体只有 `x = x + 常量` 或 `x = x - 常量`，边界和步长最终都是整数。满足条件时直接算最终值，不再一轮轮跑：

```eps
var x = 0
for i from 0 to 10000 {
    x = x + 1
}
output(x)   # 10001
```

普通代码第一次遇到这种循环仍会正常跑一遍，然后把 `(起点, 终点, 步长, 初值)` 对应的结果记在循环节点上；之后同一个循环用同样参数再执行时直接套用缓存。函数被反复调用时最明显。

更一般地，如果循环体只由标量变量、字面量、算术/逻辑运算、赋值、`if`、`while`、嵌套 `for` 组成，解释器会缓存**整段循环的最终状态**：所有被写变量和循环变量的最后值，加上进入循环前所有被读变量的值。循环结构、边界和输入值都相同时，直接把最终状态恢复回去，所有迭代一起跳过：

```eps
function sum(n) {
    var total = 0
    for i from 1 to n {
        total = total + i
    }
    return total
}

output(sum(1000))   # 500500
output(sum(1000))   # 直接读缓存
```

这种状态缓存按结构归一化变量名，所以不同文件里变量名不同、但循环形状相同的代码也能共用。`for` 和独立的 `while` 都走这套缓存；`while` 的条件也必须满足同样的纯表达式限制。

开关打开后，`could you please kindly` 这类优化档不等第一遍，直接按公式折叠；`or else!` 调试档不折叠也不缓存。

限制：

- 累加折叠只认 `x = x + 常量` / `x = x - 常量`，且 `x` 不能是循环变量本身
- 状态缓存只收标量读写，循环体里不能出现函数调用、`output`、字段、下标、数组/字典、指针、导入、`break`、`continue`、`return`
- 循环体里的 `while`、`if` 和嵌套 `for` 可以，只要条件和分支本身也满足上面的限制
- 初值必须是整数；边界和步长算完也必须是整数
- 循环变量在循环后的值会按最后一次迭代补上

注意 `for i from 1 to 10000` 在当前语义下是 10000 次，`x` 从 0 开始得到 10000；上面的例子从 0 到 10000 才是 10001。

## 函数缓存

纯函数会自动按参数缓存返回值，效果类似 `lru_cache`：

```eps
function fib(n) {
    if (n < 2) {
        return n
    }
    return fib(n - 1) + fib(n - 2)
}

output(fib(30))   # 832040
output(fib(30))   # 直接取缓存
```

- 自动识别：只读参数和局部变量，不读外部变量；不调用其他函数，只允许递归自己
- 函数体里不能有 `output`、`readline`、`run`、字段、下标、数组/字典、指针、导入、类定义
- 参数和返回值必须是标量（整数/小数/字符串/布尔/null），否则这次调用跳过缓存
- 函数键是 `(函数名, 参数名, 函数体结构, 参数值)`，所以同样的纯函数跨文件、跨进程也能命中
- 函数缓存和循环状态缓存共用同一个 LRU 缓存文件，跨进程有效
- 默认最多 4096 条，`set_cache_size(n)` 改上限；`set_cache(false)` 整体关闭

## 离线缓存

离线缓存默认开启；需要关闭时在脚本里写 `set_cache(false)`，`set_cache(true)` 可以重新打开：

```eps
var total = 0
for i from 1 to 1000 {
    total = total + i
}
output(total)   # 500500

set_cache(false)
```

- 缓存文件默认是运行目录下的 `.epscript_cache.json`，可用环境变量 `EPSCRIPT_CACHE_PATH` 改路径
- JSON 内容超过 4 KiB 时会用 GZIP 压缩写入；旧 JSON 可直接读取，首次加载时会自动迁移压缩
- 默认启用时，第一次用到缓存会把文件读进内存，之后命中的循环直接套结果
- 缓存是 LRU：默认最多 4096 条，命中会刷新顺序，超限淘汰最久没用的；`set_cache_size(n)` 可改
- 累加折叠的键是 `(增量, 起点, 终点, 步长, 初值)`
- 纯循环状态缓存中，`for` 的键是 `(循环体结构, 起点, 终点, 步长, 读变量初值)`，`while` 的键是 `(条件和循环体结构, 读变量初值)`；变量名会归一化
- 两种键都不包含变量名和文件名，所以不同代码、不同变量名只要计算相同就能复用
- 服务速率优化认得的累加折叠和纯循环状态缓存
- `set_cache(false)` 只停止读写，不删除已有文件；开关是进程级的，脚本结束不会自动关，需要时自己再关一次
- 写入用临时文件替换；版本不对或内容坏掉会被忽略，不会弄挂脚本
- 目录不可写等错误不会中断脚本，缓存只是不生效

## 内置函数

| 名称 | 中文 | 调用 | 说明 |
|:--|:--|:--|:--|
| `output` | `输出` | `output(value)` | 打印值，后接换行 |
| `readline` | `输入` | `readline(prompt)` | 先打印提示，再读一行，返回 String |
| `Integer` | `整数` | `Integer(value)` | 按整数解析，`Integer(3.9)` 会失败 |
| `Float` | `小数` | `Float(value)` | 按小数解析 |
| `String` | `文本` | `String(value)` | 把任意值格式化成文本 |
| `isinstance` | `属于` | `isinstance(value, Class)` | 值是那个类或其子类的实例时为真 |
| `run` | `运行` | `run("file.eps")` | 运行另一个文件，`.epsc` 会启用中文关键字 |
| `memory` | `内存` | `memory(size)` | 分配 size 格内存，返回指向第一格的指针 |
| `set_cache` | `设置缓存` | `set_cache(true/false)` | 开关硬盘缓存，默认开启 |
| `set_cache_size` | `设置缓存大小` | `set_cache_size(size)` | 设置 LRU 最多保留条数，默认 4096 |

用 `run` 加载的文件能读到调用方已有的变量，但它自己声明的变量留在文件内部。

## 导入

`from` 从一个模块文件里把名字取出来，`import` 后面可以写一个名字，也可以写一串，`as` 用来起别名：

```eps
from mathlib import square, cube as volume
```

模块名按文件名解析，先找当前文件所在目录，再找运行目录；没写后缀时依次试 `.eps` 和 `.epsc`，落在 `.epsc` 上的模块内部用中文关键字。本地都没有时再落到 `core/libs` 里的内置库（见下一节）。要带目录就把路径写成字符串：

```eps
from "lib/deep.eps" import shout
```

导入会执行整个文件，顶层的 `output` 也会打印；模块自己声明的名字留在模块里，只有点名的那些会绑到当前作用域。模块能读到导入方已有的名字（和 `run` 一样）。模块里声明的函数按定义它的那张表找名字，所以同一个模块内的函数互相调用不受影响。

同一条 `from` 每执行一次就重新加载一次模块，不做缓存。模块运行失败会包成 `RuntimeError` 并附上它自己的 traceback，循环导入会被拦下来。

## 内置库

随解释器发布的库放在 `core/libs`，导入时先找本地文件，本地没有才落到内置库，所以同名文件可以盖掉内置库：

```eps
from math import max, min
```

| 文件 | 内容 |
|:--|:--|
| [`math.eps`](core/libs/math.eps) | 用 EPScript 写的 `abs`、`max`、`min` |
| [`text.py`](core/libs/text.py) | 用 Python 写的 `join`、`upper`、`lower`、`strip` |
| [`cdll.py`](core/libs/cdll.py) | `load_dll(path)`，返回的 DLL 可以点出函数 |

`.eps` / `.epsc` 的内置库按普通模块执行；`.py` 的内置库通过下面的兼容层接进来。

## 与 Python 对接

`core/bridge` 是兼容层：两边值的转换、Python 函数的包装、异常的翻译都在这里。Python 函数包成 `PythonFunction` 之后 EPScript 就能直接调用：

| EPScript | Python |
|:--|:--|
| Integer | int，值是小数时给 float |
| Float | float |
| String | str |
| Boolean | bool，`null` 是 `None` |
| Array | list |

`.py` 内置库里不以 `_` 开头的名字会导出给 EPScript，写了 `__all__` 就只导出它列出的那些；函数按 `库名.函数名` 包好，常量直接转换：

```eps
from text import join

output(join(["a", "b", "c"], "-"))
```

```python
# core/libs/text.py
def join(items, separator):
    return separator.join(items)
```

换不成上表类型的 Python 值会包成 `PythonObject`，裸对象不会漏进求值器。它的属性可以接着读、方法可以接着调，参数和返回值照样转换：

```eps
from cdll import load_dll

var dll = load_dll("path/to/SimpleFunction.dll")
output(dll.add(1, 2))
```

属性不存在报 `NameError`，Python 自己抛的异常还是包成 `RuntimeError`。

反方向用 `EPScript.load`，脚本里定义的名字可以按 Python 值调用：

```python
import EPScript

script = EPScript.load("examples/18_bridge.eps")
print(script.call("double", 21))              # 42
print(script.call("describe", "EPScript"))    # hello, EPScript
```

`load` 会先把整个文件跑一遍再返回 `Script`；`call` 转换参数和返回值，`get` 按 Python 值取顶层名字（函数本身还是 EPScript 的 `Function`，用 `call` 调）。宿主要自己转换值时，直接用兼容层的 `to_python` 和 `to_epscript`。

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
| `from` | `从` | 循环起点、导入的来源 |
| `to` | `到` | 循环终点 |
| `step` | `每次` | 循环步长 |
| `while` | `重复当` | 条件循环 |
| `break` | `停止` | 跳出最内层循环 |
| `continue` | `跳过` | 进入下一轮 |
| `return` | `返回` | 带返回值离开函数 |
| `class` | `类` | 声明类 |
| `self` | `自身` | 方法里的当前实例 |
| `super` | `父类` | 定义该方法的类的父类 |
| `abstract` | `抽象` | 声明一个没有实现的方法 |
| `static` | `静态` | 声明挂在类上的方法 |
| `extends` | `继承` | 指定父类 |
| `import` | `导入` | 从模块里取名字 |
| `as` | `作为` | 给导入的名字起别名 |
| `and` | `并且` | 逻辑与，也可写 `&` |
| `or` | `或者` | 逻辑或，也可写 `\|` |
| `not` | `非` | 逻辑非，也可写 `!` |
| `could` | `能否` | 敬语词，见“礼貌优化” |
| `you` | `您` | 敬语词，见“礼貌优化” |
| `please` | `请` | 敬语词，见“礼貌优化” |
| `kindly` | `恳请` | 敬语词，见“礼貌优化” |

标点是一一对应的：

| ASCII | 中文 | ASCII | 中文 |
|:--|:--|:--|:--|
| `(` `)` | `（` `）` | `[` `]` | `【` `】` |
| `{` `}` | `「` `」` | `,` | `，` |
| `.` | `。` | `:` | `：` |
| `;` | `；` | `<` `>` | `《` `》` |
| `"` | `“` `”` | `'` | `‘` `’` |
| `!` | `！` |  |  |

`=`、`+`、`-`、`*`、`/`、`%`、`&`、`|` 这类运算符两种模式下都保持 ASCII。`。` 就是成员访问的点，`甲。添加（1）` 是 `a.append(1)` 的中文写法。`?` 在两种模式下都写作 `?`，中文模式也接受全角 `？`，例如 `？（1，2）`。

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
| `ValueError` | 除以零、对零取模，或下标越界 |
| `NameError` | 读写没有声明过的名称 |
| `OverflowError` | 数字超出 `Decimal` 的范围 |
| `FileNotFoundError` | `run` 或 `from` 找不到文件 |
| `RuntimeError` | `run` 或 `from` 加载的文件运行失败，或 Python 函数抛了异常 |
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
│   ├── cache.py           速率优化的硬盘缓存
│   ├── bridge/            Python 兼容层
│   ├── libs/              内置库（EPScript 与 Python）
│   └── exception/         错误类和报错渲染
├── idle/
│   ├── __init__.py        编辑窗口、菜单、文件操作
│   ├── editing/           自动配对、代码片段、注释切换、括号匹配
│   ├── highlight/         记号着色和括号配色
│   ├── completion/        Ctrl+Space 补全弹窗
│   ├── preference/        字体与颜色设置
│   ├── run/               运行窗口、独立作用域、readline
│   ├── settings.json      默认颜色、字体、缩进
│   └── config.json        偏好设置写入的文件
├── examples/              本文用到的示例程序
├── bench/                 基准脚本（fib、循环、调用、导入）
└── TestUnits/             更早的草稿程序
```

## 现状

上面写到的内容都按当前源码跑过。还没做的是设计上就没写的部分，不是缺陷：

| 缺什么 | 说明 |
|:--|:--|
| 元素赋值 | 只有字典有 `d[key] = value`；数组元素赋值还没有，数组靠 `+` 和 `append` 增长 |
| 多继承、类级字段 | 每个类只能有一个父类；`static` 只覆盖方法，没有类级字段 |
| 包与模块对象 | `from` 只从单个文件里取名字，没有包目录，也没有能点成员的模块对象 |
| Python 容器与自定义对象 | Python 的 dict 会包成 `PythonObject`，只能点属性/方法，不能下标；语言自己的字典是另一套 |
| 指针 | 只能取变量地址和 `memory()` 的格子；数组元素、字段、函数返回值的地址还不行 |
| 礼貌优化开关 | 默认关闭；用 `core.set_politeness(True)` 或 `politeness_enabled=True` 开启 |
| 离线缓存 | 默认开启；用 `set_cache(false)` 关闭，缓存文件默认是运行目录下的 `.epscript_cache.json` |
| 函数缓存 | 只自动缓存识别出的纯函数；带副作用、外部变量或非标量参数/返回值的调用不缓存 |
| cache LRU | 默认 4096 条；用 `set_cache_size(n)` 调整上限 |
| 速率优化 | 累加循环按公式折叠；纯标量循环缓存最终状态；普通代码首跑后缓存，敬语档立即折叠，`or else!` 不优化 |
| 薛定谔值 | 坍缩是随机的，没有概率权重、种子或“保留叠加态”的开关 |
| 省略起点 | `a[:3]` 不行，得写成 `a[0:3]` |
| 命令行入口 | `.eps` 文件要通过 `run()` 或 `core.interpret` 跑 |
| 测试套件 | [TestUnits/](TestUnits/) 里是两个示例程序，不是测试 |
| 打包 | 没有 `pyproject.toml`，仓库本身就是包 |
