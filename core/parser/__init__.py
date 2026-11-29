from collections.abc import Callable
from typing import Any, Self

from .. import exception, token
from . import nodes
from .nodes import ExecutableNode


class ParserResult:
    def __init__(self: Self, error: Any = None, node: Any = None) -> None:
        self.error = error
        self.node = node
        self.advance_count = 0
        self.to_reverse_count = 0

    def try_register(self: Self, res: Any) -> Any:
        if res.error:
            self.to_reverse_count = res.advance_count
            return None
        return self.register(res)

    def register(self: Self, res: Any) -> Any:
        if isinstance(res, ParserResult):
            self.advance_count += res.advance_count
            if res.error:
                self.error = res.error
            return res.node
        elif isinstance(res, token.Token):
            self.advance_count += 1
        return res

    def success(self: Self, node: Any) -> Self:
        self.node = node
        return self

    def failure(self: Self, error: Any) -> Self:
        self.error = error
        return self


class Parser:
    def __init__(self: Self, tokens_: list[token.Token]) -> None:
        self.tokens = tokens_

        self.token_index = -1
        self.current_token: token.Token | None = None

        self.advance()

    def parse(self: Self) -> ParserResult:
        res = self.statements()

        if not res.error and self.current_token.type != token.tokens.EOF:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Token cannot appear after previous tokens",
                )
            )
        return res

    def advance(self: Self) -> Any:
        self.token_index += 1
        self._update_current_tok()
        return self.current_token

    def reverse(self: Self, amount: Any = 1) -> Any:
        self.token_index -= amount
        self._update_current_tok()
        return self.token_index

    def _update_current_tok(self: Self) -> None:
        if 0 <= self.token_index < len(self.tokens):
            self.current_token = self.tokens[self.token_index]

    def peek(self: Self, offset: Any = 1) -> Any:
        index = self.token_index + offset
        if 0 <= index < len(self.tokens):
            return self.tokens[index]
        return self.tokens[len(self.tokens) - 1]

    @staticmethod
    def is_politeness_keyword(current: Any) -> bool:
        if current.type != token.tokens.KEYWORD:
            return False
        for index in (26, 27, 28, 29):
            if current.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[index]
            ) or current.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[index]):
                return True
        return False

    def at_rude_suffix(self: Self) -> Any:
        if self.current_token.type != token.tokens.OR:
            return False
        second = self.peek(1)
        third = self.peek(2)
        is_else = second.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[5]
        ) or second.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[5])
        return is_else and third.type == token.tokens.NOT

    def while_expression(self: Self) -> Any:
        res = ParserResult()

        if self.current_token.type != token.tokens.LEFT_PARENT:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '('",
                )
            )

        res.register(self.advance())

        condition = res.register(self.condition())
        if res.error:
            return res

        if self.current_token.type != token.tokens.RIGHT_PARENT:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Parentheses are not closed, did you forget ')'?",
                )
            )

        res.register(self.advance())

        if self.current_token.type != token.tokens.LEFT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '{'",
                )
            )

        res.register(self.advance())

        if self.current_token.type == token.tokens.NEWLINE:
            res.register(self.advance())

            body = res.register(self.statements())
            if res.error:
                return res

            if self.current_token.type != token.tokens.RIGHT_FLAG:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Codes are not closed, did you forget '}'?",
                    )
                )
            res.register(self.advance())

            return res.success(nodes.WhileNode(condition, body))

        body = res.register(self.statement())
        if res.error:
            return res
        if self.current_token.type != token.tokens.RIGHT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Codes are not closed, did you forget '}'?",
                )
            )
        res.register(self.advance())

        return res.success(nodes.WhileNode(condition, body))

    def for_expression(self: Self) -> Any:
        res = ParserResult()

        if self.current_token.type != token.tokens.VARIABLE:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected identifier",
                )
            )

        var_name = self.current_token
        res.register(self.advance())

        if not self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[8]
        ) and not self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[8]
        ):
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected 'from'",
                )
            )

        res.register(self.advance())

        from_value = res.register(self.condition())
        if res.error:
            return res

        if not self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[9]
        ) and not self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[9]
        ):
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected 'to'",
                )
            )

        res.register(self.advance())

        to_value = res.register(self.condition())
        if res.error:
            return res

        step_value = None
        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[10]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[10]
        ):
            res.register(self.advance())
            step_value = res.register(self.condition())
            if res.error:
                return res

        if self.current_token.type != token.tokens.LEFT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '{'",
                )
            )

        res.register(self.advance())

        if self.current_token.type == token.tokens.NEWLINE:
            res.register(self.advance())

            body = res.register(self.statements())
            if res.error:
                return res

            if self.current_token.type != token.tokens.RIGHT_FLAG:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Codes are not closed, did you forget '}'?",
                    )
                )

            res.register(self.advance())

            return res.success(
                nodes.ForNode(var_name, from_value, to_value, body, step_value)
            )

        body_nodes = res.register(self.statement())
        if res.error:
            return res
        if self.current_token.type != token.tokens.RIGHT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Codes are not closed, did you forget '}'?",
                )
            )

        res.register(self.advance())

        return res.success(
            nodes.ForNode(var_name, from_value, to_value, body_nodes, step_value)
        )

    def function_expression(self: Self) -> Any:
        res = ParserResult()

        if self.current_token.type != token.tokens.VARIABLE:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected identifier or function name",
                )
            )
        var_name = self.current_token

        res.register(self.advance())
        if self.current_token.type != token.tokens.LEFT_PARENT:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '('",
                )
            )

        res.register(self.advance())
        arg_name_tokens = []

        if self.current_token.type == token.tokens.VARIABLE:
            arg_name_tokens.append(self.current_token)
            res.register(self.advance())

            while self.current_token.type == token.tokens.COMMA:
                res.register(self.advance())

                if self.current_token.type != token.tokens.VARIABLE:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Expected identifier",
                        )
                    )

                arg_name_tokens.append(self.current_token)
                res.register(self.advance())

            if self.current_token.type != token.tokens.RIGHT_PARENT:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected ',' or ')'",
                    )
                )
        else:
            if self.current_token.type != token.tokens.RIGHT_PARENT:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected identifier or ')'",
                    )
                )

        res.register(self.advance())

        if self.current_token.type != token.tokens.LEFT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '{'",
                )
            )

        res.register(self.advance())

        while self.current_token.type == token.tokens.NEWLINE:
            res.register(self.advance())

        if self.current_token.type == token.tokens.RIGHT_FLAG:
            body_node = nodes.ExecutableNode(
                [], self.current_token.pos_start, self.current_token.pos_end
            )
        else:
            body_node = res.register(self.statements())
            if res.error:
                return res

        if self.current_token.type != token.tokens.RIGHT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Codes are not closed, did you forget '}'",
                )
            )
        res.register(self.advance())
        if res.error:
            return res
        return res.success(
            nodes.FunctionDefineNode(var_name, arg_name_tokens, body_node)
        )

    def class_expression(self: Self) -> Any:
        res = ParserResult()

        if self.current_token.type != token.tokens.VARIABLE:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected class name",
                )
            )
        class_name = self.current_token
        res.register(self.advance())

        parent_node = None
        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[20]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[20]
        ):
            res.register(self.advance())
            parent_node = res.register(self.atom())
            if res.error:
                return res

        if self.current_token.type != token.tokens.LEFT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '{'",
                )
            )
        res.register(self.advance())

        method_nodes = []
        while True:
            while self.current_token.type == token.tokens.NEWLINE:
                res.register(self.advance())

            if self.current_token.type == token.tokens.RIGHT_FLAG:
                res.register(self.advance())
                break

            modifier = None
            if self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[18]
            ) or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[18]
            ):
                modifier = "abstract"
                res.register(self.advance())
            elif self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[19]
            ) or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[19]
            ):
                modifier = "static"
                res.register(self.advance())

            if not (
                self.current_token.matches(
                    token.tokens.KEYWORD, token.tokens.KWLIST_EN[6]
                )
                or self.current_token.matches(
                    token.tokens.KEYWORD, token.tokens.KWLIST_ZH[6]
                )
            ):
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected 'function' or '}'",
                    )
                )

            res.register(self.advance())
            method_node = res.register(self.function_expression())
            if res.error:
                return res
            method_nodes.append((modifier, method_node))

        return res.success(nodes.ClassDefineNode(class_name, method_nodes, parent_node))

    def if_expression(self: Self) -> Any:
        res = ParserResult()
        all_cases = res.register(self.if_expression_cases((4,)))
        if res.error:
            return res
        cases, else_case = all_cases
        return res.success(nodes.IfNode(cases, else_case))

    def if_expression_b(self: Self) -> Any:
        return self.if_expression_cases((5, 4))

    def if_expression_c(self: Self) -> Any:
        res = ParserResult()
        else_case = None

        if self.current_token.type == token.tokens.LEFT_FLAG:
            res.register(self.advance())

            if self.current_token.type == token.tokens.NEWLINE:
                res.register(self.advance())

                statements = res.register(self.statements())
                if res.error:
                    return res
                else_case = (statements, True)

                if self.current_token.type == token.tokens.RIGHT_FLAG:
                    res.register(self.advance())
                else:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Codes are not closed, did you forget '}'?",
                        )
                    )
            else:
                expr = res.register(self.statement())
                if res.error:
                    return res
                else_case = (expr, False)

                if self.current_token.type == token.tokens.RIGHT_FLAG:
                    res.register(self.advance())
                else:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Codes are not closed, did you forget '}'?",
                        )
                    )

        return res.success(else_case)

    def if_expression_b_or_c(self: Self) -> Any:
        res = ParserResult()
        cases, else_case = [], None

        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[5]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[5]
        ):
            res.register(self.advance())
            if self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[4]
            ) or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[4]
            ):
                self.reverse()
                all_cases = res.register(self.if_expression_b())
                if res.error:
                    return res
                cases, else_case = all_cases
            else:
                else_case = res.register(self.if_expression_c())
                if res.error:
                    return res
        else:
            else_case = res.register(self.if_expression_c())
            if res.error:
                return res

        return res.success((cases, else_case))

    def if_expression_cases(self: Self, keyword_indexes: tuple[int, ...]) -> Any:
        res = ParserResult()
        cases = []

        for index in keyword_indexes:
            if not self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[index]
            ) and not self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[index]
            ):
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        f"Expected '{token.tokens.KWLIST_EN[index]}'",
                    )
                )
            res.register(self.advance())

        condition = res.register(self.condition())
        if res.error:
            return res
        if self.current_token.type != token.tokens.LEFT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected '{'",
                )
            )

        res.register(self.advance())

        if self.current_token.type == token.tokens.NEWLINE:
            res.register(self.advance())

            statements = res.register(self.statements())
            if res.error:
                return res
            cases.append((condition, statements, True))

            if self.current_token.type == token.tokens.RIGHT_FLAG:
                res.register(self.advance())
            else:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Codes are not closed, did you forget '}'?",
                    )
                )
            all_cases = res.register(self.if_expression_b_or_c())
            if res.error:
                return res
            new_cases, else_case = all_cases
            cases.extend(new_cases)
        else:
            expr = res.register(self.statement())
            if res.error:
                return res
            cases.append((condition, expr, False))

            if self.current_token.type == token.tokens.RIGHT_FLAG:
                res.register(self.advance())
            else:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Codes are not closed, did you forget '}'?",
                    )
                )

            all_cases = res.register(self.if_expression_b_or_c())
            if res.error:
                return res
            new_cases, else_case = all_cases
            cases.extend(new_cases)

        return res.success((cases, else_case))

    def list_expression(self: Self) -> Any:
        res = ParserResult()
        elements = []
        pos_start = self.current_token.pos_start.copy()

        while self.current_token.type not in (
            token.tokens.COMMA,
            token.tokens.RIGHT_BRACKET,
        ):
            element = res.register(self.statements())
            if res.error:
                return res
            elements.append(element)
            if self.current_token.type == token.tokens.RIGHT_BRACKET:
                break
            elif self.current_token.type == token.tokens.EOF:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "List expression is not closed, did you forget ']'?",
                    )
                )
            res.register(self.advance())

        res.register(self.advance())
        pos_end = self.current_token.pos_start.copy()
        if self.current_token.type == token.tokens.LEFT_BRACKET:
            res.register(self.advance())
            index = []
            while self.current_token.type != token.tokens.ONION:
                current_index = res.register(self.condition())
                if res.error:
                    return res
                index.append(current_index)
                if self.current_token.type == token.tokens.RIGHT_BRACKET:
                    res.register(self.advance())
                    break
                elif self.current_token.type == token.tokens.EOF:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "List expression is not closed, did you forget ']'?",
                        )
                    )

                res.register(self.advance())
            if not index:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected any index, but other",
                    )
                )
            return res.success(
                nodes.SubBlockNode(
                    nodes.ArrayNode(elements, pos_start, pos_end), *index
                )
            )

        return res.success(nodes.ArrayNode(elements, pos_start, pos_end))

    def parse_indices(self: Self) -> Any:
        res = ParserResult()
        pos_start = self.current_token.pos_start.copy()
        res.register(self.advance())

        index = []
        while self.current_token.type != token.tokens.RIGHT_BRACKET:
            current_index = res.register(self.condition())
            if res.error:
                return res
            index.append(current_index)
            if self.current_token.type == token.tokens.RIGHT_BRACKET:
                break
            elif self.current_token.type == token.tokens.EOF:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "List expression is not closed, did you forget ']'?",
                    )
                )

            res.register(self.advance())

        if not index:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected any index, but other",
                )
            )

        pos_end = self.current_token.pos_start.copy()
        res.register(self.advance())
        return res.success((index, pos_start, pos_end))

    def subscript(self: Self, node: Any) -> Any:
        res = ParserResult()

        while self.current_token.type == token.tokens.LEFT_BRACKET:
            parsed = res.register(self.parse_indices())
            if res.error:
                return res
            index, _, _ = parsed
            node = nodes.SubBlockNode(node, *index)

        return res.success(node)

    def member_access(self: Self, node: Any) -> Any:
        res = ParserResult()
        res.register(self.advance())

        children = []
        while self.current_token.type == token.tokens.VARIABLE:
            children.append(res.register(self.atom(False)))
            if res.error:
                return res

            while self.current_token.type == token.tokens.LEFT_BRACKET:
                parsed = res.register(self.parse_indices())
                if res.error:
                    return res
                index, pos_start, pos_end = parsed
                children.append(nodes.IndexNode(index, pos_start, pos_end))

            if self.current_token.type != token.tokens.DOT:
                break
            res.register(self.advance())

        if not children:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected attribute name",
                )
            )

        if self.current_token.type == token.tokens.COPY:
            last = children[len(children) - 1]
            subscript_assignable = (
                isinstance(last, nodes.IndexNode) and len(last.index_nodes) == 1
            )
            if not subscript_assignable:
                if len(children) != 1 or not isinstance(
                    children[0], nodes.VarAccessNode
                ):
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Expected a single attribute before '='",
                        )
                    )
                res.register(self.advance())
                expr = res.register(self.condition())
                if res.error:
                    return res
                return res.success(
                    nodes.AttributeAssignNode(node, children[0].var_name_token, expr)
                )

        return res.success(nodes.ClassCallNode(node, children))

    def dict_expression(self: Self) -> Any:
        res = ParserResult()
        pos_start = self.current_token.pos_start.copy()
        res.register(self.advance())

        pairs = []
        while True:
            while self.current_token.type == token.tokens.NEWLINE:
                res.register(self.advance())

            if self.current_token.type == token.tokens.RIGHT_FLAG:
                break

            key = res.register(self.condition())
            if res.error:
                return res

            if self.current_token.type != token.tokens.ONION:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected ':'",
                    )
                )
            res.register(self.advance())

            value = res.register(self.condition())
            if res.error:
                return res
            pairs.append((key, value))

            if self.current_token.type == token.tokens.COMMA:
                res.register(self.advance())
                continue
            if self.current_token.type == token.tokens.NEWLINE:
                continue
            if self.current_token.type != token.tokens.RIGHT_FLAG:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected ',' or '}'",
                    )
                )
            break

        if self.current_token.type != token.tokens.RIGHT_FLAG:
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Dictionary is not closed, did you forget '}'?",
                )
            )

        pos_end = self.current_token.pos_start.copy()
        res.register(self.advance())
        return res.success(nodes.DictNode(pairs, pos_start, pos_end))

    def postfix(self: Self, node: Any) -> Any:
        res = ParserResult()

        while self.current_token.type in (token.tokens.DOT, token.tokens.LEFT_BRACKET):
            if self.current_token.type == token.tokens.DOT:
                node = res.register(self.member_access(node))
            else:
                node = res.register(self.subscript(node))
            if res.error:
                return res

        return res.success(node)

    def identifier(self: Self, tok: Any, linking_call: bool = True) -> Any:
        res = ParserResult()
        res.register(self.advance())

        if self.current_token.type == token.tokens.COPY and linking_call:
            res.register(self.advance())
            expr = res.register(self.condition())
            if res.error:
                return res
            return res.success(nodes.VarAssignNode(tok, expr, True))
        elif self.current_token.type == token.tokens.LEFT_PARENT:
            res.register(self.advance())
            arg_values = []

            while self.current_token.type not in (
                token.tokens.RIGHT_PARENT,
                token.tokens.RIGHT_FLAG,
            ):
                condition = res.register(self.condition())
                if res.error:
                    return res
                arg_values.append(condition)
                if self.current_token.type == token.tokens.COMMA:
                    res.register(self.advance())

            if self.current_token.type != token.tokens.RIGHT_PARENT:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        tok.pos_start,
                        self.current_token.pos_end,
                        "Parenthesis is not closed, did you forget ')'?",
                    )
                )
            res.register(self.advance())

            node = nodes.FunctionCallNode(nodes.VarAccessNode(tok), arg_values)
            if self.current_token.type == token.tokens.LEFT_BRACKET and linking_call:
                node = res.register(self.subscript(node))
                if res.error:
                    return res
            if self.current_token.type == token.tokens.DOT and linking_call:
                return self.member_access(node)
            return res.success(node)
        elif self.current_token.type == token.tokens.LEFT_BRACKET and linking_call:
            node = res.register(self.subscript(nodes.VarAccessNode(tok)))
            if res.error:
                return res
            if self.current_token.type == token.tokens.DOT and linking_call:
                return self.member_access(node)
            return res.success(node)
        elif self.current_token.type == token.tokens.DOT and linking_call:
            return self.member_access(nodes.VarAccessNode(tok))
        return res.success(nodes.VarAccessNode(tok))

    def atom(self: Self, linking_call: bool = True) -> Any:
        res = ParserResult()
        tok = self.current_token

        if tok.type in (token.tokens.PLUS, token.tokens.MINUS):
            res.register(self.advance())
            atom = res.register(self.atom())
            if res.error:
                return res
            return res.success(nodes.UnaryOperationNode(tok, atom))

        elif tok.type == token.tokens.AT:
            res.register(self.advance())
            operand = res.register(self.atom(False))
            if res.error:
                return res
            operand = res.register(self.postfix(operand))
            if res.error:
                return res
            if not isinstance(operand, nodes.VarAccessNode):
                return res.failure(
                    exception.SyntaxErrorForFC(
                        tok.pos_start,
                        operand.pos_end,
                        "Can only take the address of a variable",
                    )
                )
            return res.success(
                nodes.AddressNode(operand, tok.pos_start, operand.pos_end)
            )

        elif tok.type == token.tokens.DOLLAR:
            res.register(self.advance())
            operand = res.register(self.atom(False))
            if res.error:
                return res

            operand = res.register(self.postfix(operand))
            if res.error:
                return res
            return res.success(nodes.DerefNode(operand, tok.pos_start, operand.pos_end))

        elif tok.type == token.tokens.MAYBE:
            res.register(self.advance())
            if self.current_token.type != token.tokens.LEFT_PARENT:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        tok.pos_start,
                        self.current_token.pos_end,
                        "Expected '(' after '?'",
                    )
                )
            res.register(self.advance())

            values = []
            while self.current_token.type != token.tokens.RIGHT_PARENT:
                values.append(res.register(self.condition()))
                if res.error:
                    return res
                if self.current_token.type == token.tokens.COMMA:
                    res.register(self.advance())
                    continue
                if self.current_token.type != token.tokens.RIGHT_PARENT:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Expected ',' or ')'",
                        )
                    )

            if not values:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        tok.pos_start,
                        self.current_token.pos_end,
                        "Superposition needs at least one value",
                    )
                )

            pos_end = self.current_token.pos_start.copy()
            res.register(self.advance())
            return res.success(nodes.SuperpositionNode(values, tok.pos_start, pos_end))

        elif tok.type == token.tokens.VARIABLE:
            return self.identifier(tok, linking_call)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[16]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[16]):
            return self.identifier(tok, linking_call)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[17]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[17]):
            return self.identifier(tok, linking_call)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[0]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[0]):
            res.register(self.advance())
            if self.current_token.type == token.tokens.VARIABLE:
                var_name = self.current_token
                res.register(self.advance())
                if self.current_token.type == token.tokens.COPY:
                    res.register(self.advance())
                    expr = res.register(self.condition())
                    if res.error:
                        return res
                    return res.success(nodes.VarAssignNode(var_name, expr))
                else:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            tok.pos_start, self.current_token.pos_end, "Expected '='"
                        )
                    )
            else:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        tok.pos_start,
                        self.current_token.pos_end,
                        "Expected any identifier, but other",
                    )
                )

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[1]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[1]):
            res.register(self.advance())
            return res.success(nodes.BooleanNode(tok, True))

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[2]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[2]):
            res.register(self.advance())
            return res.success(nodes.BooleanNode(tok, False))

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[3]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[3]):
            res.register(self.advance())
            return res.success(nodes.BooleanNode(tok, None))

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[4]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[4]):
            if_expression = res.register(self.if_expression())
            if res.error:
                return res
            return res.success(if_expression)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[6]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[6]):
            res.register(self.advance())
            function_expression = res.register(self.function_expression())
            if res.error:
                return res
            return res.success(function_expression)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[15]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[15]):
            res.register(self.advance())
            class_expression = res.register(self.class_expression())
            if res.error:
                return res
            return res.success(class_expression)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[7]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[7]):
            res.register(self.advance())
            for_expression = res.register(self.for_expression())
            if res.error:
                return res
            return res.success(for_expression)

        elif tok.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[11]
        ) or tok.matches(token.tokens.KEYWORD, token.tokens.KWLIST_ZH[11]):
            res.register(self.advance())
            while_expression = res.register(self.while_expression())
            if res.error:
                return res
            return res.success(while_expression)

        elif tok.type == token.tokens.INT:
            res.register(self.advance())
            return res.success(nodes.IntegerNode(tok))

        elif tok.type == token.tokens.FLOAT:
            res.register(self.advance())
            return res.success(nodes.FloatNode(tok, tok.addition))

        elif tok.type == token.tokens.STRING:
            res.register(self.advance())
            return self.subscript(nodes.StringNode(tok))

        elif tok.type == token.tokens.LEFT_FLAG:
            dict_expression = res.register(self.dict_expression())
            if res.error:
                return res
            return res.success(dict_expression)

        elif tok.type == token.tokens.LEFT_PARENT:
            res.register(self.advance())
            expr = res.register(self.condition())
            if res.error:
                return res
            if self.current_token.type == token.tokens.RIGHT_PARENT:
                res.register(self.advance())
                return res.success(expr)
            else:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Parenthesis is not closed, did you forget ')'?",
                    )
                )

        elif tok.type == token.tokens.LEFT_BRACKET:
            res.register(self.advance())
            list_expr = res.register(self.list_expression())
            if res.error:
                return res
            return res.success(list_expr)

        return res.failure(
            exception.SyntaxErrorForFC(
                self.current_token.pos_start,
                self.current_token.pos_end,
                "Expected type 'Integer' or 'Float'",
            )
        )

    def factor(self: Self) -> Any:
        return self.binary_operation(self.atom, [token.tokens.POW, token.tokens.MOD])

    def term(self: Self) -> Any:
        return self.binary_operation(
            self.factor, [token.tokens.MULTIPLY, token.tokens.DIVIDE]
        )

    def expression(self: Self) -> Any:
        return self.binary_operation(self.term, [token.tokens.PLUS, token.tokens.MINUS])

    def comparison(self: Self) -> Any:
        return self.binary_operation(
            self.expression,
            [
                token.tokens.EQUAL,
                token.tokens.NOT_EQUAL,
                token.tokens.GREATER,
                token.tokens.GREATER_EQUAL,
                token.tokens.LESSER,
                token.tokens.LESSER_EQUAL,
            ],
        )

    def not_expression(self: Self) -> Any:
        res = ParserResult()

        if self.current_token.type == token.tokens.NOT:
            operator_token = self.current_token
            res.register(self.advance())
            operand = res.register(self.not_expression())
            if res.error:
                return res
            return res.success(nodes.UnaryOperationNode(operator_token, operand))

        return self.comparison()

    def and_expression(self: Self) -> Any:
        res = ParserResult()
        left = res.register(self.not_expression())
        if res.error:
            return res

        while self.current_token.type == token.tokens.AND:
            operator_token = self.current_token
            res.register(self.advance())
            right = res.register(self.not_expression())
            if res.error:
                return res
            left = nodes.BinaryOperationNode(left, operator_token, right)

        return res.success(left)

    def or_expression(self: Self) -> Any:
        res = ParserResult()
        left = res.register(self.and_expression())
        if res.error:
            return res

        while self.current_token.type == token.tokens.OR:
            if self.at_rude_suffix():
                break

            operator_token = self.current_token
            res.register(self.advance())
            right = res.register(self.and_expression())
            if res.error:
                return res
            left = nodes.BinaryOperationNode(left, operator_token, right)

        return res.success(left)

    def condition(self: Self) -> Any:
        return self.or_expression()

    def statements(self: Self) -> Any:
        res = ParserResult()
        statements = []
        pos_start = self.current_token.pos_start.copy()

        while self.current_token.type == token.tokens.NEWLINE:
            res.register(self.advance())

        statement = res.register(self.statement())
        if res.error:
            return res
        statements.append(statement)

        more_statements = True

        while True:
            newline_count = 0
            while self.current_token.type == token.tokens.NEWLINE:
                res.register(self.advance())
                newline_count += 1
            if newline_count == 0:
                more_statements = False

            if not more_statements:
                break
            statement_result = self.statement()
            statement = res.try_register(statement_result)
            if not statement:
                self.reverse(res.to_reverse_count)

                if self.current_token.type not in (
                    token.tokens.RIGHT_FLAG,
                    token.tokens.EOF,
                ):
                    return res.failure(statement_result.error)
                more_statements = False
                continue
            statements.append(statement)
        return res.success(
            ExecutableNode(statements, pos_start, self.current_token.pos_end.copy())
        )

    def import_statement(self: Self) -> Any:
        res = ParserResult()
        pos_start = self.current_token.pos_start.copy()

        if not (
            self.current_token.matches(token.tokens.KEYWORD, token.tokens.KWLIST_EN[8])
            or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[8]
            )
        ):
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected 'from'",
                )
            )
        res.register(self.advance())

        if self.current_token.type not in (token.tokens.VARIABLE, token.tokens.STRING):
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected module name or path",
                )
            )
        package_token = self.current_token
        res.register(self.advance())

        if not (
            self.current_token.matches(token.tokens.KEYWORD, token.tokens.KWLIST_EN[21])
            or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[21]
            )
        ):
            return res.failure(
                exception.SyntaxErrorForFC(
                    self.current_token.pos_start,
                    self.current_token.pos_end,
                    "Expected 'import'",
                )
            )
        res.register(self.advance())

        module_names = []
        while True:
            if self.current_token.type != token.tokens.VARIABLE:
                return res.failure(
                    exception.SyntaxErrorForFC(
                        self.current_token.pos_start,
                        self.current_token.pos_end,
                        "Expected a name to import",
                    )
                )
            name_token = self.current_token
            res.register(self.advance())

            alias_token = None
            if self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_EN[22]
            ) or self.current_token.matches(
                token.tokens.KEYWORD, token.tokens.KWLIST_ZH[22]
            ):
                res.register(self.advance())
                if self.current_token.type != token.tokens.VARIABLE:
                    return res.failure(
                        exception.SyntaxErrorForFC(
                            self.current_token.pos_start,
                            self.current_token.pos_end,
                            "Expected alias name",
                        )
                    )
                alias_token = self.current_token
                res.register(self.advance())

            module_names.append((name_token, alias_token))
            if self.current_token.type != token.tokens.COMMA:
                break
            res.register(self.advance())

        return res.success(
            nodes.ImportNode(
                package_token,
                module_names,
                pos_start,
                self.current_token.pos_start.copy(),
            )
        )

    def statement(self: Self) -> Any:
        res = ParserResult()
        pos_start = self.current_token.pos_start.copy()

        politeness = 0
        while self.is_politeness_keyword(self.current_token):
            politeness += 1
            res.register(self.advance())

        if politeness:
            inner = res.register(self.statement())
            if res.error:
                return res
            return res.success(
                nodes.PolitenessNode(politeness, inner, pos_start, inner.pos_end)
            )

        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[14]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[14]
        ):
            res.register(self.advance())

            expr = res.try_register(self.condition())
            if not expr:
                self.reverse(res.to_reverse_count)
            return res.success(
                nodes.ReturnNode(expr, pos_start, self.current_token.pos_start.copy())
            )

        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[13]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[13]
        ):
            res.register(self.advance())
            return res.success(
                nodes.ContinueNode(pos_start, self.current_token.pos_start.copy())
            )

        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[12]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[12]
        ):
            res.register(self.advance())
            return res.success(
                nodes.BreakNode(pos_start, self.current_token.pos_start.copy())
            )

        if self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_EN[8]
        ) or self.current_token.matches(
            token.tokens.KEYWORD, token.tokens.KWLIST_ZH[8]
        ):
            return self.import_statement()

        expr = res.register(self.condition())
        if res.error:
            return res

        if self.current_token.type == token.tokens.COPY and isinstance(
            expr, nodes.DerefNode
        ):
            res.register(self.advance())
            value_node = res.register(self.condition())
            if res.error:
                return res
            return res.success(nodes.PointerAssignNode(expr.pointer_node, value_node))

        if self.current_token.type == token.tokens.COPY:
            if (
                isinstance(expr, nodes.SubBlockNode)
                and expr.to_index_token is None
                and expr.step_token_token is None
            ):
                res.register(self.advance())
                value_node = res.register(self.condition())
                if res.error:
                    return res
                return res.success(
                    nodes.SubscriptAssignNode(
                        expr.element_nodes, [expr.from_index_token], value_node
                    )
                )

            if isinstance(expr, nodes.ClassCallNode) and len(expr.child_nodes) >= 2:
                last = expr.child_nodes[len(expr.child_nodes) - 1]
                if isinstance(last, nodes.IndexNode) and len(last.index_nodes) == 1:
                    target_node = nodes.ClassCallNode(
                        expr.father_token_call, expr.child_nodes[:-1]
                    )
                    res.register(self.advance())
                    value_node = res.register(self.condition())
                    if res.error:
                        return res
                    return res.success(
                        nodes.SubscriptAssignNode(
                            target_node, last.index_nodes, value_node
                        )
                    )

        if self.at_rude_suffix():
            res.register(self.advance())
            res.register(self.advance())
            res.register(self.advance())
            return res.success(
                nodes.PolitenessNode(
                    -1, expr, pos_start, self.current_token.pos_start.copy()
                )
            )

        return res.success(expr)

    def binary_operation(
        self: Self, function: Callable[[], ParserResult], operators: list[str]
    ) -> ParserResult:
        res = ParserResult()
        left = res.register(function())
        if res.error:
            return res

        while self.current_token.type in operators:
            operator_token = self.current_token
            res.register(self.advance())
            right = res.register(function())
            if res.error:
                return res
            left = nodes.BinaryOperationNode(left, operator_token, right)

        return res.success(left)
