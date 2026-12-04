===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Chain of Responsibility** pattern to `evaluate_call` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 34, cognitive complexity 43, 87 lines).
Why this target was chosen: It resolves callable expressions through ordered AST-shape and name lookup cases, where the first match determines how the call is evaluated.

## How to apply Chain of Responsibility here
- Turn each branch of the if/elif (or each fallback) into one small handler class with one method, for example
  `handle(request)` or `parse(text)`, that either returns a result or returns a "not mine" signal.
- If `None` can be a real result, use a dedicated sentinel object (`NOT_HANDLED = object()`) as the "not mine" signal.
- A chain object (or a module-level tuple of handler instances) holds the handlers in the ORIGINAL order and walks
  them. The order is part of the behavior: keep it exactly.
- What happens when no branch matched (an exception, a default value) happens at the end of the chain, with the same
  exception type and the same message.
- The target function keeps its name and signature and just calls the chain.

## The function to refactor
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

    func, func_name = None, None

    if isinstance(call.func, ast.Call):
        func = evaluate_ast(call.func, state, static_tools, custom_tools, authorized_imports)
    elif isinstance(call.func, ast.Lambda):
        func = evaluate_ast(call.func, state, static_tools, custom_tools, authorized_imports)
    elif isinstance(call.func, ast.Attribute):
        obj = evaluate_ast(call.func.value, state, static_tools, custom_tools, authorized_imports)
        func_name = call.func.attr
        if not hasattr(obj, func_name):
            raise InterpreterError(f"Object {obj} has no attribute {func_name}")
        func = getattr(obj, func_name)
    elif isinstance(call.func, ast.Name):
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
    elif isinstance(call.func, ast.Subscript):
        func = evaluate_ast(call.func, state, static_tools, custom_tools, authorized_imports)
        if not callable(func):
            raise InterpreterError(f"This is not a correct function: {call.func}).")
        func_name = None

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

## Context
Imports at the top of the file:
```python
import ast
import builtins
import difflib
import inspect
import logging
import math
import re
from abc import ABC, abstractmethod
from collections.abc import Callable, Generator, Mapping
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from functools import wraps
from importlib import import_module
from importlib.util import find_spec
from types import BuiltinFunctionType, FunctionType, ModuleType
from typing import Any
from .tools import Tool
from .utils import BASE_BUILTIN_MODULES, truncate_content
```

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `evaluate_call` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_call` must be clearly simpler (fewer branches).
4. New classes, functions and constants go in the "NEW MODULE CODE" block; they are inserted at module level in the
   same file, just before the code that uses them. Do not use names that are not defined or imported.
5. No new third-party dependencies. Do not change any other function and do not touch the tests.

## Output format
Reply with exactly these two sections and nothing else before them:

### NEW MODULE CODE
```python
# new classes / functions / constants / imports needed by the new version (or just "# none")
```

### NEW FUNCTION
```python
# the complete new version of evaluate_call, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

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