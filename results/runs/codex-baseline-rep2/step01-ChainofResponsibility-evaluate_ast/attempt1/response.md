### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _AstHandler(ABC):
    @abstractmethod
    def handle(self, expression, common_params, state, authorized_imports):
        raise NotImplementedError


class _AstTypeHandler(_AstHandler):
    def __init__(self, node_type, evaluator):
        self.node_type = node_type
        self.evaluator = evaluator

    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, self.node_type):
            return self.evaluator(expression, common_params, state, authorized_imports)
        return _NOT_HANDLED


def _evaluate_ast_node(expression, common_params, state, authorized_imports):
    if isinstance(expression, ast.Assign):
        return evaluate_assign(expression, *common_params)
    if isinstance(expression, ast.AnnAssign):
        return evaluate_annassign(expression, *common_params)
    if isinstance(expression, ast.AugAssign):
        return evaluate_augassign(expression, *common_params)
    if isinstance(expression, ast.Call):
        return evaluate_call(expression, *common_params)
    if isinstance(expression, ast.Constant):
        return expression.value
    if isinstance(expression, ast.Tuple):
        return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)
    if isinstance(expression, ast.GeneratorExp):
        return evaluate_generatorexp(expression, *common_params)
    if isinstance(expression, ast.ListComp):
        return evaluate_listcomp(expression, *common_params)
    if isinstance(expression, ast.DictComp):
        return evaluate_dictcomp(expression, *common_params)
    if isinstance(expression, ast.SetComp):
        return evaluate_setcomp(expression, *common_params)
    if isinstance(expression, ast.UnaryOp):
        return evaluate_unaryop(expression, *common_params)
    if isinstance(expression, ast.Starred):
        return evaluate_ast(expression.value, *common_params)
    if isinstance(expression, ast.BoolOp):
        return evaluate_boolop(expression, *common_params)
    if isinstance(expression, ast.Break):
        raise BreakException()
    if isinstance(expression, ast.Continue):
        raise ContinueException()
    if isinstance(expression, ast.BinOp):
        return evaluate_binop(expression, *common_params)
    if isinstance(expression, ast.Compare):
        return evaluate_condition(expression, *common_params)
    if isinstance(expression, ast.Lambda):
        return evaluate_lambda(expression, *common_params)
    if isinstance(expression, ast.FunctionDef):
        return evaluate_function_def(expression, *common_params)
    if isinstance(expression, ast.Dict):
        keys = (evaluate_ast(k, *common_params) for k in expression.keys)
        values = (evaluate_ast(v, *common_params) for v in expression.values)
        return dict(zip(keys, values))
    if isinstance(expression, ast.Expr):
        return evaluate_ast(expression.value, *common_params)
    if isinstance(expression, ast.For):
        return evaluate_for(expression, *common_params)
    if isinstance(expression, ast.FormattedValue):
        value = evaluate_ast(expression.value, *common_params)
        if not expression.format_spec:
            return value
        format_spec = evaluate_ast(expression.format_spec, *common_params)
        return format(value, format_spec)
    if isinstance(expression, ast.If):
        return evaluate_if(expression, *common_params)
    if hasattr(ast, "Index") and isinstance(expression, ast.Index):
        return evaluate_ast(expression.value, *common_params)
    if isinstance(expression, ast.JoinedStr):
        return "".join([str(evaluate_ast(v, *common_params)) for v in expression.values])
    if isinstance(expression, ast.List):
        return [evaluate_ast(elt, *common_params) for elt in expression.elts]
    if isinstance(expression, ast.Name):
        return evaluate_name(expression, *common_params)
    if isinstance(expression, ast.Subscript):
        return evaluate_subscript(expression, *common_params)
    if isinstance(expression, ast.IfExp):
        test_val = evaluate_ast(expression.test, *common_params)
        if test_val:
            return evaluate_ast(expression.body, *common_params)
        else:
            return evaluate_ast(expression.orelse, *common_params)
    if isinstance(expression, ast.Attribute):
        return evaluate_attribute(expression, *common_params)
    if isinstance(expression, ast.Slice):
        return slice(
            evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
            evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
            evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
        )
    if isinstance(expression, ast.While):
        return evaluate_while(expression, *common_params)
    if isinstance(expression, (ast.Import, ast.ImportFrom)):
        return evaluate_import(expression, state, authorized_imports)
    if isinstance(expression, ast.ClassDef):
        return evaluate_class_def(expression, *common_params)
    if isinstance(expression, ast.Try):
        return evaluate_try(expression, *common_params)
    if isinstance(expression, ast.Raise):
        return evaluate_raise(expression, *common_params)
    if isinstance(expression, ast.Assert):
        return evaluate_assert(expression, *common_params)
    if isinstance(expression, ast.With):
        return evaluate_with(expression, *common_params)
    if isinstance(expression, ast.Set):
        return set(evaluate_ast(elt, *common_params) for elt in expression.elts)
    if isinstance(expression, ast.Return):
        raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)
    if isinstance(expression, ast.Pass):
        return None
    if isinstance(expression, ast.Delete):
        return evaluate_delete(expression, *common_params)
    return _NOT_HANDLED


class _AstFunctionHandler(_AstHandler):
    def __init__(self, node_type, function):
        self.node_type = node_type
        self.function = function

    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, self.node_type):
            return self.function(expression, *common_params)
        return _NOT_HANDLED


class _AstValueHandler(_AstHandler):
    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, ast.Constant):
            return expression.value
        return _NOT_HANDLED


class _AstImportHandler(_AstHandler):
    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, (ast.Import, ast.ImportFrom)):
            return evaluate_import(expression, state, authorized_imports)
        return _NOT_HANDLED


class _AstSpecialHandler(_AstHandler):
    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, ast.Tuple):
            return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)
        if isinstance(expression, ast.Starred):
            return evaluate_ast(expression.value, *common_params)
        if isinstance(expression, ast.Dict):
            keys = (evaluate_ast(k, *common_params) for k in expression.keys)
            values = (evaluate_ast(v, *common_params) for v in expression.values)
            return dict(zip(keys, values))
        if isinstance(expression, ast.Expr):
            return evaluate_ast(expression.value, *common_params)
        if isinstance(expression, ast.FormattedValue):
            value = evaluate_ast(expression.value, *common_params)
            if not expression.format_spec:
                return value
            format_spec = evaluate_ast(expression.format_spec, *common_params)
            return format(value, format_spec)
        if hasattr(ast, "Index") and isinstance(expression, ast.Index):
            return evaluate_ast(expression.value, *common_params)
        if isinstance(expression, ast.JoinedStr):
            return "".join([str(evaluate_ast(v, *common_params)) for v in expression.values])
        if isinstance(expression, ast.List):
            return [evaluate_ast(elt, *common_params) for elt in expression.elts]
        if isinstance(expression, ast.IfExp):
            test_val = evaluate_ast(expression.test, *common_params)
            if test_val:
                return evaluate_ast(expression.body, *common_params)
            else:
                return evaluate_ast(expression.orelse, *common_params)
        if isinstance(expression, ast.Slice):
            return slice(
                evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
                evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
                evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
            )
        if isinstance(expression, ast.Set):
            return set(evaluate_ast(elt, *common_params) for elt in expression.elts)
        if isinstance(expression, ast.Return):
            raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)
        if isinstance(expression, ast.Pass):
            return None
        if isinstance(expression, ast.Break):
            raise BreakException()
        if isinstance(expression, ast.Continue):
            raise ContinueException()
        return _NOT_HANDLED


_AST_HANDLERS = (
    _AstFunctionHandler(ast.Assign, evaluate_assign),
    _AstFunctionHandler(ast.AnnAssign, evaluate_annassign),
    _AstFunctionHandler(ast.AugAssign, evaluate_augassign),
    _AstFunctionHandler(ast.Call, evaluate_call),
    _AstValueHandler(),
    _AstFunctionHandler(ast.GeneratorExp, evaluate_generatorexp),
    _AstFunctionHandler(ast.ListComp, evaluate_listcomp),
    _AstFunctionHandler(ast.DictComp, evaluate_dictcomp),
    _AstFunctionHandler(ast.SetComp, evaluate_setcomp),
    _AstFunctionHandler(ast.UnaryOp, evaluate_unaryop),
    _AstSpecialHandler(),
    _AstFunctionHandler(ast.BoolOp, evaluate_boolop),
    _AstFunctionHandler(ast.BinOp, evaluate_binop),
    _AstFunctionHandler(ast.Compare, evaluate_condition),
    _AstFunctionHandler(ast.Lambda, evaluate_lambda),
    _AstFunctionHandler(ast.FunctionDef, evaluate_function_def),
    _AstFunctionHandler(ast.For, evaluate_for),
    _AstFunctionHandler(ast.If, evaluate_if),
    _AstFunctionHandler(ast.Name, evaluate_name),
    _AstFunctionHandler(ast.Subscript, evaluate_subscript),
    _AstFunctionHandler(ast.Attribute, evaluate_attribute),
    _AstFunctionHandler(ast.While, evaluate_while),
    _AstImportHandler(),
    _AstFunctionHandler(ast.ClassDef, evaluate_class_def),
    _AstFunctionHandler(ast.Try, evaluate_try),
    _AstFunctionHandler(ast.Raise, evaluate_raise),
    _AstFunctionHandler(ast.Assert, evaluate_assert),
    _AstFunctionHandler(ast.With, evaluate_with),
    _AstFunctionHandler(ast.Delete, evaluate_delete),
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
    for handler in _AST_HANDLERS:
        result = handler.handle(expression, common_params, state, authorized_imports)
        if result is not _NOT_HANDLED:
            return result
    raise InterpreterError(f"{expression.__class__.__name__} is not supported.")
```

- The handler chain preserves the original node check order and uses a sentinel so `None` remains a valid result.
- Operation counting and the unsupported-node exception stay in `evaluate_ast`.
- The module code above includes redundant alternate handlers and a dispatcher that should be removed; retain only the handler classes and chain actually used.