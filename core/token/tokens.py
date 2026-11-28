# -*- coding: utf-8 -*-

# 关键
KWLIST_EN = [
    "var",  # 0
    "true",   # 1
    "false",   # 2
    "null",   # 3
    "if",   # 4
    "else",   # 5
    "function",   # 6
    "for",   # 7
    "from",   # 8
    "to",   # 9
    "step",   # 10
    "while",   # 11
    "break",  # 12
    "continue",  # 13
    "return",   # 14
    "class",  # 15
    "self",   # 16
    "super",  # 17
    "abstract",  # 18
    "static",  # 19
    "extends",  # 20
    "import",  # 21
    "as",  # 22
    "and",  # 23
    "or",  # 24
    "not",  # 25
    "could",  # 26
    "you",  # 27
    "please",  # 28
    "kindly",  # 29
]
KWLIST_ZH = [
    "设置",
    "真",
    "假",
    "空",
    "如果",
    "否则",
    "函数",
    "循环",
    "从",
    "到",
    "每次",
    "重复当",
    "停止",
    "跳过",
    "返回",
    "类",
    "自身",
    "父类",
    "抽象",
    "静态",
    "继承",
    "导入",
    "作为",
    "并且",
    "或者",
    "非",
    "能否",
    "您",
    "请",
    "恳请",
]

# 数据结构
STRING = "STRING"
INT = "INTEGER"
FLOAT = "FLOAT"
LIST = "LIST"
# 特殊数据结构
LAZY = "LAZY"    # 懒加载
VARIABLE = "VARIABLE"
KEYWORD = "KEYWORD"
# 标志
LEFT_PARENT = "LEFT_PARENT"  # (
RIGHT_PARENT = "RIGHT_PARENT"  # )
LEFT_BRACKET = "LEFT_BRACKET"  # [
RIGHT_BRACKET = "RIGHT_BRACKET"   # ]
LEFT_FLAG = "LEFT_FLAG"    # {
RIGHT_FLAG = "RIGHT_FLAG"   # }
# 符号
COMMA = "COMMA"  # ,
PLUS = "PLUS"  # +
MINUS = "MINUS"  # -
MULTIPLY = "MULTIPLY"  # *
DIVIDE = "DIVIDE"  # /
MOD = "MOD"  # %
POW = "POW"  # **
COPY = "COPY_VALUE"   # =
EQUAL = "EQUAL_TO"   # ==
GREATER = "GREETER"   # >
GREATER_EQUAL = "GREETER_EQUAL"  # >=
LESSER = "LESSER"  # <
LESSER_EQUAL = "LESSER_EQUAL"  # <=
NOT_EQUAL = "NOT_EQUAL"  # !=
AND = "AND"  # &
OR = "OR"  # |
NOT = "NOT"   # !
ONION = "ONION"  # :
DOT = "DOT"  # .
AT = "AT"  # @
DOLLAR = "DOLLAR"  # $
MAYBE = "MAYBE"  # ?

# 逻辑词和 & | ! 共用一个记号，语法分析里就不用再分关键字
KEYWORD_OPERATORS = {
    "and": AND,
    "or": OR,
    "not": NOT,
    "并且": AND,
    "或者": OR,
    "非": NOT,
}

EOF = "EOF"
NEWLINE = "NEWLINE"
