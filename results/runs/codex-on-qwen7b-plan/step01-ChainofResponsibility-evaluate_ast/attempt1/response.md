### NEW MODULE CODE
```python
NOT_HANDLED = object()


class _ASTHandler(ABC):
    @abstractmethod
    def handle(self, expression, common_params, state, authorized_imports):
        pass


class _TypeHandler(_ASTHandler):
    def __init__(self, node_type, evaluator):
        self.node_type = node_type
        self.evaluator = evaluator

    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, self.node_type):
            return self.evaluator(expression, common_params, state, authorized_imports)
        return NOT_HANDLED


def _evaluate_constant(expression, common_params, state, authorized_imports):
    return expression.value


def _evaluate_tuple(expression, common_params, state, authorized_imports):
    return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _evaluate_starred(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_break(expression, common_params, state, authorized_imports):
    raise BreakException()


def _evaluate_continue(expression, common_params, state, authorized_imports):
    raise ContinueException()


def _evaluate_dict(expression, common_params, state, authorized_imports):
    keys = (evaluate_ast(k, *common_params) for k in expression.keys)
    values = (evaluate_ast(v, *common_params) for v in expression.values)
    return dict(zip(keys, values))


def _evaluate_expr(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_formatted_value(expression, common_params, state, authorized_imports):
    value = evaluate_ast(expression.value, *common_params)
    if not expression.format_spec:
        return value
    format_spec = evaluate_ast(expression.format_spec, *common_params)
    return format(value, format_spec)


def _evaluate_index(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_joined_str(expression, common_params, state, authorized_imports):
    return "".join([str(evaluate_ast(v, *common_params)) for v in expression.values])


def _evaluate_list(expression, common_params, state, authorized_imports):
    return [evaluate_ast(elt, *common_params) for elt in expression.elts]


def _evaluate_ifexp(expression, common_params, state, authorized_imports):
    test_val = evaluate_ast(expression.test, *common_params)
    if test_val:
        return evaluate_ast(expression.body, *common_params)
    else:
        return evaluate_ast(expression.orelse, *common_params)


def _evaluate_slice(expression, common_params, state, authorized_imports):
    return slice(
        evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
        evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
        evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
    )


def _evaluate_import_node(expression, common_params, state, authorized_imports):
    return evaluate_import(expression, state, authorized_imports)


def _evaluate_set(expression, common_params, state, authorized_imports):
    return set(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _evaluate_return(expression, common_params, state, authorized_imports):
    raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)


def _evaluate_pass(expression, common_params, state, authorized_imports):
    return None


_AST_HANDLERS = (
    _TypeHandler(ast.Assign, lambda e, p, s, a: evaluate_assign(e, *p)),
    _TypeHandler(ast.AnnAssign, lambda e, p, s, a: evaluate_annassign(e, *p)),
    _TypeHandler(ast.AugAssign, lambda e, p, s, a: evaluate_augassign(e, *p)),
    _TypeHandler(ast.Call, lambda e, p, s, a: evaluate_call(e, *p)),
    _TypeHandler(ast.Constant, _evaluate_constant),
    _TypeHandler(ast.Tuple, _evaluate_tuple),
    _TypeHandler(ast.GeneratorExp, lambda e, p, s, a: evaluate_generatorexp(e, *p)),
    _TypeHandler(ast.ListComp, lambda e, p, s, a: evaluate_listcomp(e, *p)),
    _TypeHandler(ast.DictComp, lambda e, p, s, a: evaluate_dictcomp(e, *p)),
    _TypeHandler(ast.SetComp, lambda e, p, s, a: evaluate_setcomp(e, *p)),
    _TypeHandler(ast.UnaryOp, lambda e, p, s, a: evaluate_unaryop(e, *p)),
    _TypeHandler(ast.Starred, _evaluate_starred),
    _TypeHandler(ast.BoolOp, lambda e, p, s, a: evaluate_boolop(e, *p)),
    _TypeHandler(ast.Break, _evaluate_break),
    _TypeHandler(ast.Continue, _evaluate_continue),
    _TypeHandler(ast.BinOp, lambda e, p, s, a: evaluate_binop(e, *p)),
    _TypeHandler(ast.Compare, lambda e, p, s, a: evaluate_condition(e, *p)),
    _TypeHandler(ast.Lambda, lambda e, p, s, a: evaluate_lambda(e, *p)),
    _TypeHandler(ast.FunctionDef, lambda e, p, s, a: evaluate_function_def(e, *p)),
    _TypeHandler(ast.Dict, _evaluate_dict),
    _TypeHandler(ast.Expr, _evaluate_expr),
    _TypeHandler(ast.For, lambda e, p, s, a: evaluate_for(e, *p)),
    _TypeHandler(ast.FormattedValue, _evaluate_formatted_value),
    _TypeHandler(ast.If, lambda e, p, s, a: evaluate_if(e, *p)),
    _TypeHandler(ast.Index, _evaluate_index) if hasattr(ast, "Index") else None,
    _TypeHandler(ast.JoinedStr, _evaluate_joined_str),
    _TypeHandler(ast.List, _evaluate_list),
    _TypeHandler(ast.Name, lambda e, p, s, a: evaluate_name(e, *p)),
    _TypeHandler(ast.Subscript, lambda e, p, s, a: evaluate_subscript(e, *p)),
    _TypeHandler(ast.IfExp, _evaluate_ifexp),
    _TypeHandler(ast.Attribute, lambda e, p, s, a: evaluate_attribute(e, *p)),
    _TypeHandler(ast.Slice, _evaluate_slice),
    _TypeHandler(ast.While, lambda e, p, s, a: evaluate_while(e, *p)),
    _TypeHandler((ast.Import, ast.ImportFrom), _evaluate_import_node),
    _TypeHandler(ast.ClassDef, lambda e, p, s, a: evaluate_class_def(e, *p)),
    _TypeHandler(ast.Try, lambda e, p, s, a: evaluate_try(e, *p)),
    _TypeHandler(ast.Raise, lambda e, p, s, a: evaluate_raise(e, *p)),
    _TypeHandler(ast.Assert, lambda e, p, s, a: evaluate_assert(e, *p)),
    _TypeHandler(ast.With, lambda e, p, s, a: evaluate_with(e, *p)),
    _TypeHandler(ast.Set, _evaluate_set),
    _TypeHandler(ast.Return, _evaluate_return),
    _TypeHandler(ast.Pass, _evaluate_pass),
    _TypeHandler(ast.Delete, lambda e, p, s, a: evaluate_delete(e, *p)),
)


def _dispatch_ast(expression, common_params, state, authorized_imports):
    for handler in _AST_HANDLERS:
        if handler is not None:
            result = handler.handle(expression, common_params, state, authorized_imports)
            if result is not NOT_HANDLED:
                return result
    raise InterpreterError(f"{expression.__class__.__name__} is not supported.")
```

### NEW FUNCTION
```python
@safer_eval
def evaluate_ast(
    expression: ast.AST,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str] = BASE_BUILTIN_MODULES,
):
    """
    Evaluate an abstract syntax tree using the content of the variables stored in a state and only evaluating a given
    set of functions.

    This function will recurse through the nodes of the tree provided.

    Args:
        expression (`ast.AST`):
            The code to evaluate, as an abstract syntax tree.
        state (`Dict[str, Any]`):
            A dictionary mapping variable names to values. The `state` is updated if need be when the evaluation
            encounters assignments.
        static_tools (`Dict[str, Callable]`):
            Functions that may be called during the evaluation. Trying to change one of these static_tools will raise an error.
        custom_tools (`Dict[str, Callable]`):
            Functions that may be called during the evaluation. These custom_tools can be overwritten.
        authorized_imports (`List[str]`):
            The list of modules that can be imported by the code. By default, only a few safe modules are allowed.
            If it contains "*", it will authorize any import. Use this at your own risk!
    """
    if state.setdefault("_operations_count", {"counter": 0})["counter"] >= MAX_OPERATIONS:
        raise InterpreterError(
            f"Reached the max number of operations of {MAX_OPERATIONS}. Maybe there is an infinite loop somewhere in the code, or you're just asking too many calculations."
        )
    state["_operations_count"]["counter"] += 1
    common_params = (state, static_tools, custom_tools, authorized_imports)
    return _dispatch_ast(expression, common_params, state, authorized_imports)
```

- The ordered handler tuple preserves the original branch precedence.
- `NOT_HANDLED` distinguishes an unmatched node from valid `None` results.
- Each handler delegates to the prior evaluator or preserves the original inline behavior.