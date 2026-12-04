### NEW MODULE CODE
```python
class _NotHandled:
    pass


_NOT_HANDLED = _NotHandled()


class _EvaluateAstHandler:
    node_types = ()

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return _NOT_HANDLED


class _EvaluateAstAssignHandler(_EvaluateAstHandler):
    node_types = (ast.Assign,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_assign(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstAnnAssignHandler(_EvaluateAstHandler):
    node_types = (ast.AnnAssign,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_annassign(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstAugAssignHandler(_EvaluateAstHandler):
    node_types = (ast.AugAssign,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_augassign(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstCallHandler(_EvaluateAstHandler):
    node_types = (ast.Call,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_call(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstConstantHandler(_EvaluateAstHandler):
    node_types = (ast.Constant,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return expression.value


class _EvaluateAstTupleHandler(_EvaluateAstHandler):
    node_types = (ast.Tuple,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)


class _EvaluateAstGeneratorExpHandler(_EvaluateAstHandler):
    node_types = (ast.GeneratorExp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_generatorexp(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstListCompHandler(_EvaluateAstHandler):
    node_types = (ast.ListComp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_listcomp(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstDictCompHandler(_EvaluateAstHandler):
    node_types = (ast.DictComp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_dictcomp(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstSetCompHandler(_EvaluateAstHandler):
    node_types = (ast.SetComp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_setcomp(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstUnaryOpHandler(_EvaluateAstHandler):
    node_types = (ast.UnaryOp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_unaryop(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstStarredHandler(_EvaluateAstHandler):
    node_types = (ast.Starred,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstBoolOpHandler(_EvaluateAstHandler):
    node_types = (ast.BoolOp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_boolop(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstBreakHandler(_EvaluateAstHandler):
    node_types = (ast.Break,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        raise BreakException()


class _EvaluateAstContinueHandler(_EvaluateAstHandler):
    node_types = (ast.Continue,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        raise ContinueException()


class _EvaluateAstBinOpHandler(_EvaluateAstHandler):
    node_types = (ast.BinOp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_binop(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstCompareHandler(_EvaluateAstHandler):
    node_types = (ast.Compare,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_condition(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstLambdaHandler(_EvaluateAstHandler):
    node_types = (ast.Lambda,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_lambda(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstFunctionDefHandler(_EvaluateAstHandler):
    node_types = (ast.FunctionDef,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_function_def(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstDictHandler(_EvaluateAstHandler):
    node_types = (ast.Dict,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        keys = (evaluate_ast(key, *common_params) for key in expression.keys)
        values = (evaluate_ast(value, *common_params) for value in expression.values)
        return dict(zip(keys, values))


class _EvaluateAstExprHandler(_EvaluateAstHandler):
    node_types = (ast.Expr,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstForHandler(_EvaluateAstHandler):
    node_types = (ast.For,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_for(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstFormattedValueHandler(_EvaluateAstHandler):
    node_types = (ast.FormattedValue,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        value = evaluate_ast(expression.value, *common_params)
        if not expression.format_spec:
            return value
        format_spec = evaluate_ast(expression.format_spec, *common_params)
        return format(value, format_spec)


class _EvaluateAstIfHandler(_EvaluateAstHandler):
    node_types = (ast.If,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_if(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstIndexHandler(_EvaluateAstHandler):
    node_types = (ast.Index,) if hasattr(ast, "Index") else ()

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstJoinedStrHandler(_EvaluateAstHandler):
    node_types = (ast.JoinedStr,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        return "".join([str(evaluate_ast(value, *common_params)) for value in expression.values])


class _EvaluateAstListHandler(_EvaluateAstHandler):
    node_types = (ast.List,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        return [evaluate_ast(elt, *common_params) for elt in expression.elts]


class _EvaluateAstNameHandler(_EvaluateAstHandler):
    node_types = (ast.Name,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_name(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstSubscriptHandler(_EvaluateAstHandler):
    node_types = (ast.Subscript,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_subscript(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstIfExpHandler(_EvaluateAstHandler):
    node_types = (ast.IfExp,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        test_val = evaluate_ast(expression.test, *common_params)
        return evaluate_ast(expression.body if test_val else expression.orelse, *common_params)


class _EvaluateAstAttributeHandler(_EvaluateAstHandler):
    node_types = (ast.Attribute,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_attribute(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstSliceHandler(_EvaluateAstHandler):
    node_types = (ast.Slice,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        return slice(
            evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
            evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
            evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
        )


class _EvaluateAstWhileHandler(_EvaluateAstHandler):
    node_types = (ast.While,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_while(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstImportHandler(_EvaluateAstHandler):
    node_types = (ast.Import, ast.ImportFrom)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_import(expression, state, authorized_imports)


class _EvaluateAstClassDefHandler(_EvaluateAstHandler):
    node_types = (ast.ClassDef,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_class_def(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstTryHandler(_EvaluateAstHandler):
    node_types = (ast.Try,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_try(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstRaiseHandler(_EvaluateAstHandler):
    node_types = (ast.Raise,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_raise(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstAssertHandler(_EvaluateAstHandler):
    node_types = (ast.Assert,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_assert(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstWithHandler(_EvaluateAstHandler):
    node_types = (ast.With,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_with(expression, state, static_tools, custom_tools, authorized_imports)


class _EvaluateAstSetHandler(_EvaluateAstHandler):
    node_types = (ast.Set,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        common_params = (state, static_tools, custom_tools, authorized_imports)
        return set(evaluate_ast(elt, *common_params) for elt in expression.elts)


class _EvaluateAstReturnHandler(_EvaluateAstHandler):
    node_types = (ast.Return,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        value = evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports) if expression.value else None
        raise ReturnException(value)


class _EvaluateAstPassHandler(_EvaluateAstHandler):
    node_types = (ast.Pass,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return None


class _EvaluateAstDeleteHandler(_EvaluateAstHandler):
    node_types = (ast.Delete,)

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        return evaluate_delete(expression, state, static_tools, custom_tools, authorized_imports)


_EVALUATE_AST_HANDLERS = (
    _EvaluateAstAssignHandler(),
    _EvaluateAstAnnAssignHandler(),
    _EvaluateAstAugAssignHandler(),
    _EvaluateAstCallHandler(),
    _EvaluateAstConstantHandler(),
    _EvaluateAstTupleHandler(),
    _EvaluateAstGeneratorExpHandler(),
    _EvaluateAstListCompHandler(),
    _EvaluateAstDictCompHandler(),
    _EvaluateAstSetCompHandler(),
    _EvaluateAstUnaryOpHandler(),
    _EvaluateAstStarredHandler(),
    _EvaluateAstBoolOpHandler(),
    _EvaluateAstBreakHandler(),
    _EvaluateAstContinueHandler(),
    _EvaluateAstBinOpHandler(),
    _EvaluateAstCompareHandler(),
    _EvaluateAstLambdaHandler(),
    _EvaluateAstFunctionDefHandler(),
    _EvaluateAstDictHandler(),
    _EvaluateAstExprHandler(),
    _EvaluateAstForHandler(),
    _EvaluateAstFormattedValueHandler(),
    _EvaluateAstIfHandler(),
    _EvaluateAstIndexHandler(),
    _EvaluateAstJoinedStrHandler(),
    _EvaluateAstListHandler(),
    _EvaluateAstNameHandler(),
    _EvaluateAstSubscriptHandler(),
    _EvaluateAstIfExpHandler(),
    _EvaluateAstAttributeHandler(),
    _EvaluateAstSliceHandler(),
    _EvaluateAstWhileHandler(),
    _EvaluateAstImportHandler(),
    _EvaluateAstClassDefHandler(),
    _EvaluateAstTryHandler(),
    _EvaluateAstRaiseHandler(),
    _EvaluateAstAssertHandler(),
    _EvaluateAstWithHandler(),
    _EvaluateAstSetHandler(),
    _EvaluateAstReturnHandler(),
    _EvaluateAstPassHandler(),
    _EvaluateAstDeleteHandler(),
)


class _EvaluateAstChain:
    def __init__(self, handlers):
        self.handlers = handlers

    def handle(self, expression, state, static_tools, custom_tools, authorized_imports):
        for handler in self.handlers:
            if isinstance(expression, handler.node_types):
                return handler.handle(expression, state, static_tools, custom_tools, authorized_imports)
        raise InterpreterError(f"{expression.__class__.__name__} is not supported.")


_EVALUATE_AST_CHAIN = _EvaluateAstChain(_EVALUATE_AST_HANDLERS)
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
    return _EVALUATE_AST_CHAIN.handle(expression, state, static_tools, custom_tools, authorized_imports)
```

- The chain preserves the original handler order and unsupported node error.
- A dedicated sentinel represents “not handled,” while `None` remains a valid handler result.
- Operation counting and the public function signature remain unchanged.