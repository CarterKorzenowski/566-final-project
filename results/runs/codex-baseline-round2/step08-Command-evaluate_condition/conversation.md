===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Command** pattern to `evaluate_condition` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 15, cognitive complexity 18, 39 lines).
Why this target was chosen: It dispatches comparison operators to different evaluation operations, each of which could be represented as an executable command.

## How to apply Command here
- Turn each action into a command class with a single `execute(...)` method that receives what the old branch
  used (pass the original arguments explicitly; do not rely on hidden state).
- A dispatch table maps each action key to its command (instances or classes), built once at module level.
- The target function looks up the command and calls `execute`; the fallback for unknown actions is unchanged
  (same exception type and message, or same default).
- Keep the evaluation order and every side effect exactly as before.

## The function to refactor
```python
def evaluate_condition(
    condition: ast.Compare,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> bool | object:
    result = True
    left = evaluate_ast(condition.left, state, static_tools, custom_tools, authorized_imports)
    for i, (op, comparator) in enumerate(zip(condition.ops, condition.comparators)):
        op = type(op)
        right = evaluate_ast(comparator, state, static_tools, custom_tools, authorized_imports)
        if op == ast.Eq:
            current_result = left == right
        elif op == ast.NotEq:
            current_result = left != right
        elif op == ast.Lt:
            current_result = left < right
        elif op == ast.LtE:
            current_result = left <= right
        elif op == ast.Gt:
            current_result = left > right
        elif op == ast.GtE:
            current_result = left >= right
        elif op == ast.Is:
            current_result = left is right
        elif op == ast.IsNot:
            current_result = left is not right
        elif op == ast.In:
            current_result = left in right
        elif op == ast.NotIn:
            current_result = left not in right
        else:
            raise InterpreterError(f"Unsupported comparison operator: {op}")

        if current_result is False:
            return False
        result = current_result if i == 0 else (result and current_result)
        left = right
    return result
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
src/smolagents/local_python_executor.py:1647: _EvaluatorHandler(ast.Compare, lambda expression, params, state, imports: evaluate_condition(expression, *params)),

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `evaluate_condition` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_condition` must be clearly simpler (fewer branches).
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
# the complete new version of evaluate_condition, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _ComparisonCommand(ABC):
    @abstractmethod
    def execute(self, left: Any, right: Any) -> bool | object:
        pass


class _EqCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left == right


class _NotEqCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left != right


class _LtCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left < right


class _LtECommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left <= right


class _GtCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left > right


class _GtECommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left >= right


class _IsCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left is right


class _IsNotCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left is not right


class _InCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left in right


class _NotInCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left not in right


_COMPARISON_COMMANDS: dict[type, _ComparisonCommand] = {
    ast.Eq: _EqCommand(),
    ast.NotEq: _NotEqCommand(),
    ast.Lt: _LtCommand(),
    ast.LtE: _LtECommand(),
    ast.Gt: _GtCommand(),
    ast.GtE: _GtECommand(),
    ast.Is: _IsCommand(),
    ast.IsNot: _IsNotCommand(),
    ast.In: _InCommand(),
    ast.NotIn: _NotInCommand(),
}
```

### NEW FUNCTION
```python
def evaluate_condition(
    condition: ast.Compare,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> bool | object:
    result = True
    left = evaluate_ast(condition.left, state, static_tools, custom_tools, authorized_imports)
    for i, (op, comparator) in enumerate(zip(condition.ops, condition.comparators)):
        op = type(op)
        right = evaluate_ast(comparator, state, static_tools, custom_tools, authorized_imports)
        command = _COMPARISON_COMMANDS.get(op)
        if command is None:
            raise InterpreterError(f"Unsupported comparison operator: {op}")
        current_result = command.execute(left, right)

        if current_result is False:
            return False
        result = current_result if i == 0 else (result and current_result)
        left = right
    return result
```

- Added one command class per comparison operator and a module-level dispatch table.
- Kept operand evaluation order, short-circuit behavior, and unsupported-operator error.