### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _ASTHandler(ABC):
    @abstractmethod
    def handle(self, expression, common_params, state, authorized_imports):
        """Return a result or _NOT_HANDLED when this handler does not match."""


class _EvaluatorHandler(_ASTHandler):
    def __init__(self, node_type, evaluator):
        self.node_type = node_type
        self.evaluator = evaluator

    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, self.node_type):
            return self.evaluator(expression, common_params, state, authorized_imports)
        return _NOT_HANDLED


def _evaluate_with_params(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression, *common_params)


def _evaluate_constant(expression, common_params, state, authorized_imports):
    return expression.value


def _evaluate_tuple(expression, common_params, state, authorized_imports):
    return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _raise_break(expression, common_params, state, authorized_imports):
    raise BreakException()


def _raise_continue(expression, common_params, state, authorized_imports):
    raise ContinueException()


def _evaluate_dict(expression, common_params, state, authorized_imports):
    keys = (evaluate_ast(key, *common_params) for key in expression.keys)
    values = (evaluate_ast(value, *common_params) for value in expression.values)
    return dict(zip(keys, values))


def _evaluate_formatted_value(expression, common_params, state, authorized_imports):
    value = evaluate_ast(expression.value, *common_params)
    if not expression.format_spec:
        return value
    format_spec = evaluate_ast(expression.format_spec, *common_params)
    return format(value, format_spec)


def _evaluate_joined_str(expression, common_params, state, authorized_imports):
    return "".join([str(evaluate_ast(value, *common_params)) for value in expression.values])


def _evaluate_list(expression, common_params, state, authorized_imports):
    return [evaluate_ast(elt, *common_params) for elt in expression.elts]


def _evaluate_if_exp(expression, common_params, state, authorized_imports):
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


def _evaluate_import(expression, common_params, state, authorized_imports):
    return evaluate_import(expression, state, authorized_imports)


def _evaluate_set(expression, common_params, state, authorized_imports):
    return set(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _raise_return(expression, common_params, state, authorized_imports):
    raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)


def _evaluate_pass(expression, common_params, state, authorized_imports):
    return None


def _evaluate_index(expression, common_params, state, authorized_imports):
    if hasattr(ast, "Index") and isinstance(expression, ast.Index):
        return evaluate_ast(expression.value, *common_params)
    return _NOT_HANDLED


_AST_EVALUATION_HANDLERS = (
    _EvaluatorHandler(ast.Assign, lambda expression, params, state, imports: evaluate_assign(expression, *params)),
    _EvaluatorHandler(ast.AnnAssign, lambda expression, params, state, imports: evaluate_annassign(expression, *params)),
    _EvaluatorHandler(ast.AugAssign, lambda expression, params, state, imports: evaluate_augassign(expression, *params)),
    _EvaluatorHandler(ast.Call, lambda expression, params, state, imports: evaluate_call(expression, *params)),
    _EvaluatorHandler(ast.Constant, _evaluate_constant),
    _EvaluatorHandler(ast.Tuple, _evaluate_tuple),
    _EvaluatorHandler(ast.GeneratorExp, lambda expression, params, state, imports: evaluate_generatorexp(expression, *params)),
    _EvaluatorHandler(ast.ListComp, lambda expression, params, state, imports: evaluate_listcomp(expression, *params)),
    _EvaluatorHandler(ast.DictComp, lambda expression, params, state, imports: evaluate_dictcomp(expression, *params)),
    _EvaluatorHandler(ast.SetComp, lambda expression, params, state, imports: evaluate_setcomp(expression, *params)),
    _EvaluatorHandler(ast.UnaryOp, lambda expression, params, state, imports: evaluate_unaryop(expression, *params)),
    _EvaluatorHandler(ast.Starred, _evaluate_with_params),
    _EvaluatorHandler(ast.BoolOp, lambda expression, params, state, imports: evaluate_boolop(expression, *params)),
    _EvaluatorHandler(ast.Break, _raise_break),
    _EvaluatorHandler(ast.Continue, _raise_continue),
    _EvaluatorHandler(ast.BinOp, lambda expression, params, state, imports: evaluate_binop(expression, *params)),
    _EvaluatorHandler(ast.Compare, lambda expression, params, state, imports: evaluate_condition(expression, *params)),
    _EvaluatorHandler(ast.Lambda, lambda expression, params, state, imports: evaluate_lambda(expression, *params)),
    _EvaluatorHandler(ast.FunctionDef, lambda expression, params, state, imports: evaluate_function_def(expression, *params)),
    _EvaluatorHandler(ast.Dict, _evaluate_dict),
    _EvaluatorHandler(ast.Expr, lambda expression, params, state, imports: evaluate_ast(expression.value, *params)),
    _EvaluatorHandler(ast.For, lambda expression, params, state, imports: evaluate_for(expression, *params)),
    _EvaluatorHandler(ast.FormattedValue, _evaluate_formatted_value),
    _EvaluatorHandler(ast.If, lambda expression, params, state, imports: evaluate_if(expression, *params)),
    _ASTHandler.__subclasshook__ if False else _EvaluatorHandler(ast.Index, _evaluate_index) if hasattr(ast, "Index") else _EvaluatorHandler(type(None), lambda *args: _NOT_HANDLED),
    _EvaluatorHandler(ast.JoinedStr, _evaluate_joined_str),
    _EvaluatorHandler(ast.List, _evaluate_list),
    _EvaluatorHandler(ast.Name, lambda expression, params, state, imports: evaluate_name(expression, *params)),
    _EvaluatorHandler(ast.Subscript, lambda expression, params, state, imports: evaluate_subscript(expression, *params)),
    _EvaluatorHandler(ast.IfExp, _evaluate_if_exp),
    _EvaluatorHandler(ast.Attribute, lambda expression, params, state, imports: evaluate_attribute(expression, *params)),
    _EvaluatorHandler(ast.Slice, _evaluate_slice),
    _EvaluatorHandler(ast.While, lambda expression, params, state, imports: evaluate_while(expression, *params)),
    _EvaluatorHandler((ast.Import, ast.ImportFrom), _evaluate_import),
    _EvaluatorHandler(ast.ClassDef, lambda expression, params, state, imports: evaluate_class_def(expression, *params)),
    _EvaluatorHandler(ast.Try, lambda expression, params, state, imports: evaluate_try(expression, *params)),
    _EvaluatorHandler(ast.Raise, lambda expression, params, state, imports: evaluate_raise(expression, *params)),
    _EvaluatorHandler(ast.Assert, lambda expression, params, state, imports: evaluate_assert(expression, *params)),
    _EvaluatorHandler(ast.With, lambda expression, params, state, imports: evaluate_with(expression, *params)),
    _EvaluatorHandler(ast.Set, _evaluate_set),
    _EvaluatorHandler(ast.Return, _raise_return),
    _EvaluatorHandler(ast.Pass, _evaluate_pass),
    _EvaluatorHandler(ast.Delete, lambda expression, params, state, imports: evaluate_delete(expression, *params)),
)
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
    for handler in _AST_EVALUATION_HANDLERS:
        result = handler.handle(expression, common_params, state, authorized_imports)
        if result is not _NOT_HANDLED:
            return result
    raise InterpreterError(f"{expression.__class__.__name__} is not supported.")
```

- Preserved the original handler order, operation counter, and unsupported-node error.
- Used a sentinel so handlers can return `None` as a legitimate result.