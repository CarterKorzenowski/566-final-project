===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `evaluate_augassign` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 15, cognitive complexity 24, 50 lines).
Why this target was chosen: It selects an arithmetic algorithm based on the augmented assignment operator.

## How to apply Strategy here
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.

## The function to refactor
```python
def evaluate_augassign(
    expression: ast.AugAssign,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> Any:
    def get_current_value(target: ast.AST) -> Any:
        if isinstance(target, ast.Name):
            return state.get(target.id, 0)
        elif isinstance(target, ast.Subscript):
            obj = evaluate_ast(target.value, state, static_tools, custom_tools, authorized_imports)
            key = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
            return obj[key]
        elif isinstance(target, ast.Attribute):
            obj = evaluate_ast(target.value, state, static_tools, custom_tools, authorized_imports)
            return getattr(obj, target.attr)
        elif isinstance(target, ast.Tuple):
            return tuple(get_current_value(elt) for elt in target.elts)
        elif isinstance(target, ast.List):
            return [get_current_value(elt) for elt in target.elts]
        else:
            raise InterpreterError("AugAssign not supported for {type(target)} targets.")

    current_value = get_current_value(expression.target)
    value_to_add = evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)

    if isinstance(expression.op, ast.Add):
        if isinstance(current_value, list):
            if not isinstance(value_to_add, list):
                raise InterpreterError(f"Cannot add non-list value {value_to_add} to a list.")
            current_value += value_to_add
        else:
            current_value += value_to_add
    elif isinstance(expression.op, ast.Sub):
        current_value -= value_to_add
    elif isinstance(expression.op, ast.Mult):
        current_value *= value_to_add
    elif isinstance(expression.op, ast.Div):
        current_value /= value_to_add
    elif isinstance(expression.op, ast.Mod):
        current_value %= value_to_add
    elif isinstance(expression.op, ast.Pow):
        current_value **= value_to_add
    elif isinstance(expression.op, ast.FloorDiv):
        current_value //= value_to_add
    elif isinstance(expression.op, ast.BitAnd):
        current_value &= value_to_add
    elif isinstance(expression.op, ast.BitOr):
        current_value |= value_to_add
    elif isinstance(expression.op, ast.BitXor):
        current_value ^= value_to_add
    elif isinstance(expression.op, ast.LShift):
        current_value <<= value_to_add
    elif isinstance(expression.op, ast.RShift):
        current_value >>= value_to_add
    else:
        raise InterpreterError(f"Operation {type(expression.op).__name__} is not supported.")

    # Update the state: current_value has been updated in-place
    set_value(
        expression.target,
        current_value,
        state,
        static_tools,
        custom_tools,
        authorized_imports,
    )

    return current_value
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

Where it is called (keep these calls working):
src/smolagents/local_python_executor.py:1577: _EvaluatorHandler(ast.AugAssign, lambda expression, params, state, imports: evaluate_augassign(expression, *params)),

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `evaluate_augassign` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_augassign` must be clearly simpler (fewer branches).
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
# the complete new version of evaluate_augassign, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _AugAssignStrategy(ABC):
    @abstractmethod
    def apply(self, current_value: Any, value_to_add: Any) -> Any:
        pass


class _AddAugAssignStrategy(_AugAssignStrategy):
    def apply(self, current_value: Any, value_to_add: Any) -> Any:
        if isinstance(current_value, list):
            if not isinstance(value_to_add, list):
                raise InterpreterError(f"Cannot add non-list value {value_to_add} to a list.")
            current_value += value_to_add
        else:
            current_value += value_to_add
        return current_value


class _OperatorAugAssignStrategy(_AugAssignStrategy):
    def __init__(self, operator: str):
        self.operator = operator

    def apply(self, current_value: Any, value_to_add: Any) -> Any:
        if self.operator == "Sub":
            current_value -= value_to_add
        elif self.operator == "Mult":
            current_value *= value_to_add
        elif self.operator == "Div":
            current_value /= value_to_add
        elif self.operator == "Mod":
            current_value %= value_to_add
        elif self.operator == "Pow":
            current_value **= value_to_add
        elif self.operator == "FloorDiv":
            current_value //= value_to_add
        elif self.operator == "BitAnd":
            current_value &= value_to_add
        elif self.operator == "BitOr":
            current_value |= value_to_add
        elif self.operator == "BitXor":
            current_value ^= value_to_add
        elif self.operator == "LShift":
            current_value <<= value_to_add
        elif self.operator == "RShift":
            current_value >>= value_to_add
        return current_value


_AUGASSIGN_STRATEGIES: dict[type[ast.operator], _AugAssignStrategy] = {
    ast.Add: _AddAugAssignStrategy(),
    ast.Sub: _OperatorAugAssignStrategy("Sub"),
    ast.Mult: _OperatorAugAssignStrategy("Mult"),
    ast.Div: _OperatorAugAssignStrategy("Div"),
    ast.Mod: _OperatorAugAssignStrategy("Mod"),
    ast.Pow: _OperatorAugAssignStrategy("Pow"),
    ast.FloorDiv: _OperatorAugAssignStrategy("FloorDiv"),
    ast.BitAnd: _OperatorAugAssignStrategy("BitAnd"),
    ast.BitOr: _OperatorAugAssignStrategy("BitOr"),
    ast.BitXor: _OperatorAugAssignStrategy("BitXor"),
    ast.LShift: _OperatorAugAssignStrategy("LShift"),
    ast.RShift: _OperatorAugAssignStrategy("RShift"),
}
```

### NEW FUNCTION
```python
def evaluate_augassign(
    expression: ast.AugAssign,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> Any:
    def get_current_value(target: ast.AST) -> Any:
        if isinstance(target, ast.Name):
            return state.get(target.id, 0)
        elif isinstance(target, ast.Subscript):
            obj = evaluate_ast(target.value, state, static_tools, custom_tools, authorized_imports)
            key = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
            return obj[key]
        elif isinstance(target, ast.Attribute):
            obj = evaluate_ast(target.value, state, static_tools, custom_tools, authorized_imports)
            return getattr(obj, target.attr)
        elif isinstance(target, ast.Tuple):
            return tuple(get_current_value(elt) for elt in target.elts)
        elif isinstance(target, ast.List):
            return [get_current_value(elt) for elt in target.elts]
        else:
            raise InterpreterError("AugAssign not supported for {type(target)} targets.")

    current_value = get_current_value(expression.target)
    value_to_add = evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)

    strategy = _AUGASSIGN_STRATEGIES.get(type(expression.op))
    if strategy is None:
        raise InterpreterError(f"Operation {type(expression.op).__name__} is not supported.")
    current_value = strategy.apply(current_value, value_to_add)

    # Update the state: current_value has been updated in-place
    set_value(
        expression.target,
        current_value,
        state,
        static_tools,
        custom_tools,
        authorized_imports,
    )

    return current_value
```

- Each supported operator now delegates to a strategy selected by operator type.
- Preserved evaluation, validation, state update order, and error messages.