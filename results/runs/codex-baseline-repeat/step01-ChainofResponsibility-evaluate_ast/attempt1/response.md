### NEW MODULE CODE
```python
class _NotHandled:
    pass


_NOT_HANDLED = _NotHandled()


class _EvaluateAstHandler:
    def __init__(self, node_type, evaluator):
        self.node_type = node_type
        self.evaluator = evaluator

    def handle(self, expression, common_params, state, authorized_imports):
        if not isinstance(expression, self.node_type):
            return _NOT_HANDLED
        return self.evaluator(expression, common_params, state, authorized_imports)


def _evaluate_ast_node(expression, common_params, state, authorized_imports):
    handlers = (
        _EvaluateAstHandler(ast.Assign, lambda node, params, state, imports: evaluate_assign(node, *params)),
        _EvaluateAstHandler(ast.AnnAssign, lambda node, params, state, imports: evaluate_annassign(node, *params)),
        _EvaluateAstHandler(ast.AugAssign, lambda node, params, state, imports: evaluate_augassign(node, *params)),
        _EvaluateAstHandler(ast.Call, lambda node, params, state, imports: evaluate_call(node, *params)),
        _EvaluateAstHandler(ast.Constant, lambda node, params, state, imports: node.value),
        _EvaluateAstHandler(ast.Tuple, lambda node, params, state, imports: tuple(evaluate_ast(elt, *params) for elt in node.elts)),
        _EvaluateAstHandler(ast.GeneratorExp, lambda node, params, state, imports: evaluate_generatorexp(node, *params)),
        _EvaluateAstHandler(ast.ListComp, lambda node, params, state, imports: evaluate_listcomp(node, *params)),
        _EvaluateAstHandler(ast.DictComp, lambda node, params, state, imports: evaluate_dictcomp(node, *params)),
        _EvaluateAstHandler(ast.SetComp, lambda node, params, state, imports: evaluate_setcomp(node, *params)),
        _EvaluateAstHandler(ast.UnaryOp, lambda node, params, state, imports: evaluate_unaryop(node, *params)),
        _EvaluateAstHandler(ast.Starred, lambda node, params, state, imports: evaluate_ast(node.value, *params)),
        _EvaluateAstHandler(ast.BoolOp, lambda node, params, state, imports: evaluate_boolop(node, *params)),
        _EvaluateAstHandler(ast.Break, lambda node, params, state, imports: (_ for _ in ()).throw(BreakException())),
        _EvaluateAstHandler(ast.Continue, lambda node, params, state, imports: (_ for _ in ()).throw(ContinueException())),
        _EvaluateAstHandler(ast.BinOp, lambda node, params, state, imports: evaluate_binop(node, *params)),
        _EvaluateAstHandler(ast.Compare, lambda node, params, state, imports: evaluate_condition(node, *params)),
        _EvaluateAstHandler(ast.Lambda, lambda node, params, state, imports: evaluate_lambda(node, *params)),
        _EvaluateAstHandler(ast.FunctionDef, lambda node, params, state, imports: evaluate_function_def(node, *params)),
        _EvaluateAstHandler(ast.Dict, lambda node, params, state, imports: dict(zip((evaluate_ast(k, *params) for k in node.keys), (evaluate_ast(v, *params) for v in node.values)))),
        _EvaluateAstHandler(ast.Expr, lambda node, params, state, imports: evaluate_ast(node.value, *params)),
        _EvaluateAstHandler(ast.For, lambda node, params, state, imports: evaluate_for(node, *params)),
        _EvaluateAstHandler(ast.FormattedValue, lambda node, params, state, imports: _evaluate_formatted_value(node, params)),
        _EvaluateAstHandler(ast.If, lambda node, params, state, imports: evaluate_if(node, *params)),
        _EvaluateAstHandler(ast.Index, lambda node, params, state, imports: evaluate_ast(node.value, *params)) if hasattr(ast, "Index") else _EvaluateAstHandler(type(None), lambda node, params, state, imports: _NOT_HANDLED),
        _EvaluateAstHandler(ast.JoinedStr, lambda node, params, state, imports: "".join([str(evaluate_ast(v, *params)) for v in node.values])),
        _EvaluateAstHandler(ast.List, lambda node, params, state, imports: [evaluate_ast(elt, *params) for elt in node.elts]),
        _EvaluateAstHandler(ast.Name, lambda node, params, state, imports: evaluate_name(node, *params)),
        _EvaluateAstHandler(ast.Subscript, lambda node, params, state, imports: evaluate_subscript(node, *params)),
        _EvaluateAstHandler(ast.IfExp, lambda node, params, state, imports: evaluate_ast(node.body if evaluate_ast(node.test, *params) else node.orelse, *params)),
        _EvaluateAstHandler(ast.Attribute, lambda node, params, state, imports: evaluate_attribute(node, *params)),
        _EvaluateAstHandler(ast.Slice, lambda node, params, state, imports: slice(evaluate_ast(node.lower, *params) if node.lower is not None else None, evaluate_ast(node.upper, *params) if node.upper is not None else None, evaluate_ast(node.step, *params) if node.step is not None else None)),
        _EvaluateAstHandler(ast.While, lambda node, params, state, imports: evaluate_while(node, *params)),
        _EvaluateAstHandler((ast.Import, ast.ImportFrom), lambda node, params, state, imports: evaluate_import(node, state, imports)),
        _EvaluateAstHandler(ast.ClassDef, lambda node, params, state, imports: evaluate_class_def(node, *params)),
        _EvaluateAstHandler(ast.Try, lambda node, params, state, imports: evaluate_try(node, *params)),
        _EvaluateAstHandler(ast.Raise, lambda node, params, state, imports: evaluate_raise(node, *params)),
        _EvaluateAstHandler(ast.Assert, lambda node, params, state, imports: evaluate_assert(node, *params)),
        _EvaluateAstHandler(ast.With, lambda node, params, state, imports: evaluate_with(node, *params)),
        _EvaluateAstHandler(ast.Set, lambda node, params, state, imports: set(evaluate_ast(elt, *params) for elt in node.elts)),
        _EvaluateAstHandler(ast.Return, lambda node, params, state, imports: (_ for _ in ()).throw(ReturnException(evaluate_ast(node.value, *params) if node.value else None))),
        _EvaluateAstHandler(ast.Pass, lambda node, params, state, imports: None),
        _EvaluateAstHandler(ast.Delete, lambda node, params, state, imports: evaluate_delete(node, *params)),
    )
    for handler in handlers:
        result = handler.handle(expression, common_params, state, authorized_imports)
        if result is not _NOT_HANDLED:
            return result
    raise InterpreterError(f"{expression.__class__.__name__} is not supported.")


def _evaluate_formatted_value(expression, common_params):
    value = evaluate_ast(expression.value, *common_params)
    if not expression.format_spec:
        return value
    format_spec = evaluate_ast(expression.format_spec, *common_params)
    return format(value, format_spec)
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
    return _evaluate_ast_node(expression, common_params, state, authorized_imports)
```

- Dispatch now walks handlers in the original branch order and preserves the existing unsupported-node error.
- Recursive cases continue calling `evaluate_ast`, retaining operation counting.