class ExecutableNode:
    __slots__ = ("element_nodes", "pos_start", "pos_end")

    def __init__(self, element_nodes: list, pos_start, pos_end):
        self.element_nodes = element_nodes

        self.pos_start = pos_start
        self.pos_end = pos_end


# 语法
class ImportNode:
    __slots__ = ("package_token", "module_names", "pos_start", "pos_end")

    def __init__(self, package_token, module_names, pos_start, pos_end):
        # module_names 是 (名字记号, 别名记号或 None) 的列表
        self.package_token = package_token
        self.module_names = module_names

        self.pos_start = pos_start
        self.pos_end = pos_end


class VarAssignNode:
    __slots__ = ("var_name_token", "var_value_node", "is_reassignment", "pos_start", "pos_end")

    def __init__(self, var_name_token, var_value_node, is_reassignment: bool = False):
        self.var_name_token = var_name_token
        self.var_value_node = var_value_node
        self.is_reassignment = is_reassignment

        self.pos_start = self.var_name_token.pos_start
        self.pos_end = self.var_value_node.pos_end

    def __repr__(self):
        return f'{self.var_name_token} = {self.var_value_node}'


class VarAccessNode:
    __slots__ = ("var_name_token", "pos_start", "pos_end")

    def __init__(self, var_name_token):
        self.var_name_token = var_name_token

        self.pos_start = self.var_name_token.pos_start
        self.pos_end = self.var_name_token.pos_end

    def __repr__(self):
        return f'{self.var_name_token} = <???>'


class AddressNode:
    __slots__ = ("var_access_node", "pos_start", "pos_end")

    def __init__(self, var_access_node, pos_start, pos_end):
        self.var_access_node = var_access_node
        self.pos_start = pos_start
        self.pos_end = pos_end


class DerefNode:
    __slots__ = ("pointer_node", "pos_start", "pos_end")

    def __init__(self, pointer_node, pos_start, pos_end):
        self.pointer_node = pointer_node
        self.pos_start = pos_start
        self.pos_end = pos_end


class PointerAssignNode:
    __slots__ = ("pointer_node", "value_node", "pos_start", "pos_end")

    def __init__(self, pointer_node, value_node):
        self.pointer_node = pointer_node
        self.value_node = value_node

        self.pos_start = self.pointer_node.pos_start
        self.pos_end = self.value_node.pos_end


class DictNode:
    __slots__ = ("pairs", "pos_start", "pos_end")

    def __init__(self, pairs, pos_start, pos_end):
        self.pairs = pairs
        self.pos_start = pos_start
        self.pos_end = pos_end


class IndexNode:
    __slots__ = ("index_nodes", "pos_start", "pos_end")

    def __init__(self, index_nodes, pos_start, pos_end):
        self.index_nodes = index_nodes
        self.pos_start = pos_start
        self.pos_end = pos_end


class SubscriptAssignNode:
    __slots__ = ("target_node", "index_nodes", "value_node", "pos_start", "pos_end")

    def __init__(self, target_node, index_nodes, value_node):
        self.target_node = target_node
        self.index_nodes = index_nodes
        self.value_node = value_node

        self.pos_start = self.target_node.pos_start
        self.pos_end = self.value_node.pos_end


class PolitenessNode:
    __slots__ = ("level", "statement", "pos_start", "pos_end")

    def __init__(self, level, statement, pos_start, pos_end):
        self.level = level
        self.statement = statement
        self.pos_start = pos_start
        self.pos_end = pos_end


class SuperpositionNode:
    __slots__ = ("values", "pos_start", "pos_end")

    def __init__(self, values, pos_start, pos_end):
        self.values = values
        self.pos_start = pos_start
        self.pos_end = pos_end


class IfNode:
    __slots__ = ("cases", "else_case", "pos_start", "pos_end")

    def __init__(self, cases, else_case):
        self.cases = cases
        self.else_case = else_case

        self.pos_start = self.cases[0][0].pos_start
        self.pos_end = (self.else_case or self.cases[len(self.cases) - 1])[0].pos_end


class FunctionDefineNode:
    __slots__ = ("var_name_token", "arg_name_tokens", "body_node", "pos_start", "pos_end")

    def __init__(self, var_name_token, arg_name_tokens, body_node):
        self.var_name_token = var_name_token
        self.arg_name_tokens = arg_name_tokens
        self.body_node = body_node

        self.pos_start = self.var_name_token.pos_start
        self.pos_end = self.body_node.pos_end


class FunctionCallNode:
    __slots__ = ("node_to_call", "arg_nodes", "pos_start", "pos_end")

    def __init__(self, node_to_call, arg_nodes):
        self.node_to_call = node_to_call
        self.arg_nodes = arg_nodes

        self.pos_start = self.node_to_call.pos_start
        if self.arg_nodes:
            self.pos_end = (self.arg_nodes[len(self.arg_nodes) - 1] or self.node_to_call).pos_end
        else:
            self.pos_end = self.node_to_call.pos_end


class ClassDefineNode:
    __slots__ = ("class_name_token", "method_nodes", "parent_node", "pos_start", "pos_end")

    def __init__(self, class_name_token, method_nodes, parent_node=None):
        self.class_name_token = class_name_token
        self.method_nodes = method_nodes
        self.parent_node = parent_node

        self.pos_start = self.class_name_token.pos_start
        if self.method_nodes:
            self.pos_end = self.method_nodes[len(self.method_nodes) - 1][1].pos_end
        else:
            self.pos_end = self.class_name_token.pos_end


class AttributeAssignNode:
    __slots__ = ("object_node", "attribute_name_token", "value_node", "pos_start", "pos_end")

    def __init__(self, object_node, attribute_name_token, value_node):
        self.object_node = object_node
        self.attribute_name_token = attribute_name_token
        self.value_node = value_node

        self.pos_start = self.object_node.pos_start
        self.pos_end = self.value_node.pos_end


class ClassCallNode:
    __slots__ = ("father_token_call", "child_nodes", "pos_start", "pos_end")

    def __init__(self, father_token_call, child_nodes):
        self.father_token_call = father_token_call
        self.child_nodes = child_nodes

        self.pos_start = self.father_token_call.pos_start
        self.pos_end = self.child_nodes[-1].pos_end


class ForNode:
    __slots__ = ("var_name_token", "start_value_node", "end_value_node", "step_value_node", "body_node",
                 "pos_start", "pos_end", "fold_cache", "state_cache_info")

    def __init__(self, var_name_token, start_value_node, end_value_node, body_node, step_value_node=None):
        self.var_name_token = var_name_token
        self.start_value_node = start_value_node
        self.end_value_node = end_value_node
        self.step_value_node = step_value_node
        self.body_node = body_node

        self.pos_start = self.var_name_token.pos_start
        self.pos_end = self.body_node.pos_end

        # 缓存“这个循环在同样的参数下算出的结果”，复用同一个 AST 时生效
        self.fold_cache = {}
        self.state_cache_info = None


class WhileNode:
    __slots__ = ("condition_node", "body_node", "pos_start", "pos_end", "state_cache_info")

    def __init__(self, condition_node, body_node):
        self.condition_node = condition_node
        self.body_node = body_node

        self.pos_start = self.condition_node.pos_start
        self.pos_end = self.body_node.pos_end
        self.state_cache_info = None


class BreakNode:
    __slots__ = ("pos_start", "pos_end")

    def __init__(self, pos_start, pos_end):
        self.pos_start = pos_start
        self.pos_end = pos_end


class ContinueNode:
    __slots__ = ("pos_start", "pos_end")

    def __init__(self, pos_start, pos_end):
        self.pos_start = pos_start
        self.pos_end = pos_end


class ReturnNode:
    __slots__ = ("node_to_return", "pos_start", "pos_end")

    def __init__(self, node_to_return, pos_start, pos_end):
        self.node_to_return = node_to_return

        self.pos_start = pos_start
        self.pos_end = pos_end


class BooleanNode:
    __slots__ = ("token", "boolean", "pos_start", "pos_end")

    def __init__(self, token, boolean):
        self.token = token
        self.boolean = boolean

        self.pos_start = self.token.pos_start
        self.pos_end = self.token.pos_end

    def __repr__(self):
        return f'{self.token}'


class StringNode:
    __slots__ = ("token", "pos_start", "pos_end")

    def __init__(self, token):
        self.token = token

        self.pos_start = self.token.pos_start
        self.pos_end = self.token.pos_end

    def __repr__(self):
        return f'{self.token}'


class IntegerNode:
    __slots__ = ("token", "pos_start", "pos_end")

    def __init__(self, token):
        self.token = token

        self.pos_start = self.token.pos_start
        self.pos_end = self.token.pos_end

    def __repr__(self):
        return f'{self.token}'


class SubBlockNode:
    __slots__ = ("element_nodes", "from_index_token", "to_index_token", "step_token_token", "pos_start", "pos_end")

    def __init__(self, element_nodes, from_index_token, to_index_token=None, step_token_token=None):
        self.element_nodes = element_nodes
        self.from_index_token = from_index_token
        self.to_index_token = to_index_token
        self.step_token_token = step_token_token

        self.pos_start = self.from_index_token.pos_start
        if self.to_index_token:
            self.pos_end = self.to_index_token.pos_end
        elif self.step_token_token:
            self.pos_end = self.step_token_token.pos_end
        else:
            self.pos_end = self.from_index_token.pos_end


class ArrayNode:
    __slots__ = ("element_nodes", "pos_start", "pos_end")

    def __init__(self, element_nodes, pos_start=None, pos_end=None):
        self.element_nodes = element_nodes

        if len(self.element_nodes) > 0:
            self.pos_start = self.element_nodes[0].pos_start
            self.pos_end = self.element_nodes[len(self.element_nodes) - 1].pos_end
        else:
            # 空数组没有元素可取位置，由调用方把方括号的位置传进来
            self.pos_start = pos_start
            self.pos_end = pos_end


class FloatNode:
    __slots__ = ("token", "prec", "pos_start", "pos_end")

    def __init__(self, token, prec):
        self.token = token
        self.prec = prec

        self.pos_start = self.token.pos_start
        self.pos_end = self.token.pos_end

    def __repr__(self):
        return f'{self.token}'


class BinaryOperationNode:
    __slots__ = ("left_node", "operator_token", "right_node", "pos_start", "pos_end")

    def __init__(self, left_node, operator_token, right_node):
        self.left_node = left_node
        self.operator_token = operator_token
        self.right_node = right_node

        self.pos_start = self.left_node.pos_start
        self.pos_end = self.right_node.pos_end

    def __repr__(self):
        return f'({self.left_node}, {self.operator_token}, {self.right_node})'


class UnaryOperationNode:
    __slots__ = ("operator_token", "node", "pos_start", "pos_end")

    def __init__(self, operator_token, node):
        self.operator_token = operator_token
        self.node = node

        self.pos_start = self.operator_token.pos_start
        self.pos_end = node.pos_end

    def __repr__(self):
        return f'({self.operator_token}, {self.node})'
