===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Command** pattern to `evaluate_import` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 16, cognitive complexity 46, 34 lines).
Why this target was chosen: It dispatches on import node type and executes distinct import operations, which could be represented as commands with execution methods.

## How to apply Command here
- Turn each action into a command class with a single `execute(...)` method that receives what the old branch
  used (pass the original arguments explicitly; do not rely on hidden state).
- A dispatch table maps each action key to its command (instances or classes), built once at module level.
- The target function looks up the command and calls `execute`; the fallback for unknown actions is unchanged
  (same exception type and message, or same default).
- Keep the evaluation order and every side effect exactly as before.

## The function to refactor
```python
def evaluate_import(expression, state, authorized_imports):
    if isinstance(expression, ast.Import):
        for alias in expression.names:
            if check_import_authorized(alias.name, authorized_imports):
                raw_module = import_module(alias.name)
                state[alias.asname or alias.name] = get_safe_module(raw_module, authorized_imports)
            else:
                raise InterpreterError(
                    f"Import of {alias.name} is not allowed. Authorized imports are: {str(authorized_imports)}"
                )
        return None
    elif isinstance(expression, ast.ImportFrom):
        if check_import_authorized(expression.module, authorized_imports):
            raw_module = __import__(expression.module, fromlist=[alias.name for alias in expression.names])
            module = get_safe_module(raw_module, authorized_imports)
            if expression.names[0].name == "*":  # Handle "from module import *"
                if hasattr(module, "__all__"):  # If module has __all__, import only those names
                    for name in module.__all__:
                        state[name] = getattr(module, name)
                else:  # If no __all__, import all public names (those not starting with '_')
                    for name in dir(module):
                        if not name.startswith("_"):
                            state[name] = getattr(module, name)
            else:  # regular from imports
                for alias in expression.names:
                    if hasattr(module, alias.name):
                        state[alias.asname or alias.name] = getattr(module, alias.name)
                    else:
                        raise InterpreterError(f"Module {expression.module} has no attribute {alias.name}")
        else:
            raise InterpreterError(
                f"Import from {expression.module} is not allowed. Authorized imports are: {str(authorized_imports)}"
            )
        return None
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
src/smolagents/local_python_executor.py:1548: return evaluate_import(expression, state, authorized_imports)

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `evaluate_import` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_import` must be clearly simpler (fewer branches).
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
# the complete new version of evaluate_import, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _ImportCommand(ABC):
    @abstractmethod
    def execute(self, expression, state, authorized_imports):
        raise NotImplementedError


class _ImportStatementCommand(_ImportCommand):
    def execute(self, expression, state, authorized_imports):
        for alias in expression.names:
            if check_import_authorized(alias.name, authorized_imports):
                raw_module = import_module(alias.name)
                state[alias.asname or alias.name] = get_safe_module(raw_module, authorized_imports)
            else:
                raise InterpreterError(
                    f"Import of {alias.name} is not allowed. Authorized imports are: {str(authorized_imports)}"
                )
        return None


class _ImportFromCommand(_ImportCommand):
    def execute(self, expression, state, authorized_imports):
        if check_import_authorized(expression.module, authorized_imports):
            raw_module = __import__(expression.module, fromlist=[alias.name for alias in expression.names])
            module = get_safe_module(raw_module, authorized_imports)
            if expression.names[0].name == "*":
                if hasattr(module, "__all__"):
                    for name in module.__all__:
                        state[name] = getattr(module, name)
                else:
                    for name in dir(module):
                        if not name.startswith("_"):
                            state[name] = getattr(module, name)
            else:
                for alias in expression.names:
                    if hasattr(module, alias.name):
                        state[alias.asname or alias.name] = getattr(module, alias.name)
                    else:
                        raise InterpreterError(f"Module {expression.module} has no attribute {alias.name}")
        else:
            raise InterpreterError(
                f"Import from {expression.module} is not allowed. Authorized imports are: {str(authorized_imports)}"
            )
        return None


_EVALUATE_IMPORT_COMMANDS = {
    ast.Import: _ImportStatementCommand(),
    ast.ImportFrom: _ImportFromCommand(),
}
```

### NEW FUNCTION
```python
def evaluate_import(expression, state, authorized_imports):
    for expression_type, command in _EVALUATE_IMPORT_COMMANDS.items():
        if isinstance(expression, expression_type):
            return command.execute(expression, state, authorized_imports)
```

- Added command classes for `ast.Import` and `ast.ImportFrom`, preserving each branch’s operations.
- Added a module-level dispatch table and delegated execution from `evaluate_import`.
- Unknown expression types still return `None`.