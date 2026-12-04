### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _CallHandler:
    def handle(
        self,
        call: ast.Call,
        state: dict[str, Any],
        static_tools: dict[str, Callable],
        custom_tools: dict[str, Callable],
        authorized_imports: list[str],
    ) -> Any:
        return _NOT_HANDLED


class _InvalidCallFunctionHandler(_CallHandler):
    def handle(self, call, state, static_tools, custom_tools, authorized_imports):
        if not isinstance(call.func, (ast.Call, ast.Lambda, ast.Attribute, ast.Name, ast.Subscript)):
            raise InterpreterError(f"This is not a correct function: {call.func}).")
        return _NOT_HANDLED


class _CallExpressionHandler(_CallHandler):
    def handle(self, call, state, static_tools, custom_tools, authorized_imports):
        if isinstance(call.func, (ast.Call, ast.Lambda)):
            return evaluate_ast(call.func, state, static_tools, custom_tools, authorized_imports)
        return _NOT_HANDLED


class _AttributeCallHandler(_CallHandler):
    def handle(self, call, state, static_tools, custom_tools, authorized_imports):
        if isinstance(call.func, ast.Attribute):
            obj = evaluate_ast(call.func.value, state, static_tools, custom_tools, authorized_imports)
            func_name = call.func.attr
            if not hasattr(obj, func_name):
                raise InterpreterError(f"Object {obj} has no attribute {func_name}")
            return getattr(obj, func_name), func_name
        return _NOT_HANDLED


class _NameCallHandler(_CallHandler):
    def handle(self, call, state, static_tools, custom_tools, authorized_imports):
        if isinstance(call.func, ast.Name):
            func_name = call.func.id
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
                    f"Forbidden function evaluation: '{call.func.id}' is not among the explicitly allowed tools or defined/imported in the preceding code"
                )
            return func, func_name
        return _NOT_HANDLED


class _SubscriptCallHandler(_CallHandler):
    def handle(self, call, state, static_tools, custom_tools, authorized_imports):
        if isinstance(call.func, ast.Subscript):
            func = evaluate_ast(call.func, state, static_tools, custom_tools, authorized_imports)
            if not callable(func):
                raise InterpreterError(f"This is not a correct function: {call.func}).")
            return func, None
        return _NOT_HANDLED


_CALL_HANDLERS = (
    _InvalidCallFunctionHandler(),
    _CallExpressionHandler(),
    _AttributeCallHandler(),
    _NameCallHandler(),
    _SubscriptCallHandler(),
)


def _resolve_call_function(call, state, static_tools, custom_tools, authorized_imports):
    for handler in _CALL_HANDLERS:
        result = handler.handle(call, state, static_tools, custom_tools, authorized_imports)
        if result is not _NOT_HANDLED:
            if isinstance(call.func, (ast.Call, ast.Lambda)):
                return result, None
            return result
    raise InterpreterError(f"This is not a correct function: {call.func}).")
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
    resolved = _resolve_call_function(call, state, static_tools, custom_tools, authorized_imports)
    if isinstance(resolved, tuple):
        func, func_name = resolved
    else:
        func, func_name = resolved, None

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

- Split callable resolution into ordered handlers; argument evaluation and call execution retain their original order.
- Preserved the existing errors and lookup precedence.