### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _CallFunctionHandler:
    def handle(self, func_node, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(func_node, ast.Call):
            return _NOT_HANDLED
        return evaluate_ast(func_node, state, static_tools, custom_tools, authorized_imports)


class _LambdaFunctionHandler:
    def handle(self, func_node, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(func_node, ast.Lambda):
            return _NOT_HANDLED
        return evaluate_ast(func_node, state, static_tools, custom_tools, authorized_imports)


class _AttributeFunctionHandler:
    def handle(self, func_node, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(func_node, ast.Attribute):
            return _NOT_HANDLED
        obj = evaluate_ast(func_node.value, state, static_tools, custom_tools, authorized_imports)
        func_name = func_node.attr
        if not hasattr(obj, func_name):
            raise InterpreterError(f"Object {obj} has no attribute {func_name}")
        return getattr(obj, func_name), func_name


class _NameFunctionHandler:
    def handle(self, func_node, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(func_node, ast.Name):
            return _NOT_HANDLED
        func_name = func_node.id
        if func_name in state:
            func = state[func_name]
        elif func_name in static_tools:
            func = static_tools[func_name]
        elif func_name in custom_tools:
            func = custom_tools[func_name]
        elif func_name in ERRORS:
            func = ERRORS[func_name]
        else:
            raise InterpreterError(
                f"Forbidden function evaluation: '{func_node.id}' is not among the explicitly allowed tools or defined/imported in the preceding code"
            )
        return func, func_name


class _SubscriptFunctionHandler:
    def handle(self, func_node, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(func_node, ast.Subscript):
            return _NOT_HANDLED
        func = evaluate_ast(func_node, state, static_tools, custom_tools, authorized_imports)
        if not callable(func):
            raise InterpreterError(f"This is not a correct function: {func_node}).")
        return func, None


_CALL_FUNCTION_HANDLERS = (
    _CallFunctionHandler(),
    _LambdaFunctionHandler(),
    _AttributeFunctionHandler(),
    _NameFunctionHandler(),
    _SubscriptFunctionHandler(),
)
```

### NEW FUNCTION
```python
def evaluate_call(
    call: ast.Call,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> Any:
    if not isinstance(call.func, (ast.Call, ast.Lambda, ast.Attribute, ast.Name, ast.Subscript)):
        raise InterpreterError(f"This is not a correct function: {call.func}).")

    resolved = _NOT_HANDLED
    for handler in _CALL_FUNCTION_HANDLERS:
        resolved = handler.handle(call.func, call, state, static_tools, custom_tools, authorized_imports)
        if resolved is not _NOT_HANDLED:
            break
    func, func_name = resolved if isinstance(resolved, tuple) else (resolved, None)

    args = []
    for arg in call.args:
        if isinstance(arg, ast.Starred):
            args.extend(evaluate_ast(arg.value, state, static_tools, custom_tools, authorized_imports))
        else:
            args.append(evaluate_ast(arg, state, static_tools, custom_tools, authorized_imports))

    kwargs = {}
    for keyword in call.keywords:
        if keyword.arg is None:
            # **kwargs unpacking
            starred_dict = evaluate_ast(keyword.value, state, static_tools, custom_tools, authorized_imports)
            if not isinstance(starred_dict, dict):
                raise InterpreterError(f"Cannot unpack non-dict value in **kwargs: {type(starred_dict).__name__}")
            kwargs.update(starred_dict)
        else:
            # Normal keyword argument
            kwargs[keyword.arg] = evaluate_ast(keyword.value, state, static_tools, custom_tools, authorized_imports)

    if func_name == "super":
        if not args:
            if "__class__" in state and "self" in state:
                return super(state["__class__"], state["self"])
            else:
                raise InterpreterError("super() needs at least one argument")
        cls = args[0]
        if not isinstance(cls, type):
            raise InterpreterError("super() argument 1 must be type")
        if len(args) == 1:
            return super(cls)
        elif len(args) == 2:
            instance = args[1]
            return super(cls, instance)
        else:
            raise InterpreterError("super() takes at most 2 arguments")
    elif func_name == "print":
        state["_print_outputs"] += " ".join(map(str, args)) + "\n"
        return None
    else:  # Assume it's a callable object
        if (inspect.getmodule(func) == builtins) and inspect.isbuiltin(func) and (func not in static_tools.values()):
            raise InterpreterError(
                f"Invoking a builtin function that has not been explicitly added as a tool is not allowed ({func_name})."
            )
        if (
            hasattr(func, "__name__")
            and func.__name__.startswith("__")
            and func.__name__.endswith("__")
            and (func.__name__ not in static_tools)
            and (func.__name__ not in ALLOWED_DUNDER_METHODS)
        ):
            raise InterpreterError(f"Forbidden call to dunder function: {func.__name__}")
        return func(*args, **kwargs)
```

- Added ordered handlers for each callable AST form; their resolution order is unchanged.
- Kept argument evaluation and call validation in the same order.