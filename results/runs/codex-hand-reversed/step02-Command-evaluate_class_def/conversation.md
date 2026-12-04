===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Command** pattern to `evaluate_class_def` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 24, cognitive complexity 35, 64 lines).
Why this target was chosen: It dispatches class-body statements by AST node type and performs separate operations that could be encapsulated as commands.

## How to apply Command here
- Turn each action into a command class with a single `execute(...)` method that receives what the old branch
  used (pass the original arguments explicitly; do not rely on hidden state).
- A dispatch table maps each action key to its command (instances or classes), built once at module level.
- The target function looks up the command and calls `execute`; the fallback for unknown actions is unchanged
  (same exception type and message, or same default).
- Keep the evaluation order and every side effect exactly as before.

## The function to refactor
```python
def evaluate_class_def(
    class_def: ast.ClassDef,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> type:
    class_name = class_def.name
    bases = [evaluate_ast(base, state, static_tools, custom_tools, authorized_imports) for base in class_def.bases]

    # Determine the metaclass to use
    # If any base class has a custom metaclass, use it
    metaclass = type
    for base in bases:
        base_metaclass = type(base)
        if base_metaclass is not type:
            metaclass = base_metaclass
            break

    # Use __prepare__ if the metaclass provides it (e.g., Enum uses _EnumDict)
    if hasattr(metaclass, "__prepare__"):
        class_dict = metaclass.__prepare__(class_name, bases)
    else:
        class_dict = {}

    for stmt in class_def.body:
        if isinstance(stmt, ast.FunctionDef):
            class_dict[stmt.name] = evaluate_ast(stmt, state, static_tools, custom_tools, authorized_imports)
        elif isinstance(stmt, ast.AnnAssign):
            if stmt.value:
                value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
            target = stmt.target
            # Handle target types for annotation
            if isinstance(target, ast.Name):
                # Simple variable annotation like "x: int"
                annotation = evaluate_ast(stmt.annotation, state, static_tools, custom_tools, authorized_imports)
                class_dict.setdefault("__annotations__", {})[target.id] = annotation
                # Assign value if provided
                if stmt.value:
                    class_dict[target.id] = value
            elif isinstance(target, ast.Attribute):
                # Attribute annotation like "obj.attr: int"
                obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
                # If there's a value assignment, set the attribute
                if stmt.value:
                    setattr(obj, target.attr, value)
            elif isinstance(target, ast.Subscript):
                # Subscript annotation like "dict[key]: int"
                container = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
                index = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
                # If there's a value assignment, set the item
                if stmt.value:
                    container[index] = value
            else:
                raise InterpreterError(f"Unsupported AnnAssign target in class body: {type(target).__name__}")
        elif isinstance(stmt, ast.Assign):
            value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    class_dict[target.id] = value
                elif isinstance(target, ast.Attribute):
                    obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
                    setattr(obj, target.attr, value)
        elif isinstance(stmt, ast.Pass):
            pass
        elif (
            isinstance(stmt, ast.Expr)
            and stmt == class_def.body[0]
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        ):
            # Check if it is a docstring: first statement in class body which is a string literal expression
            class_dict["__doc__"] = stmt.value.value
        else:
            raise InterpreterError(f"Unsupported statement in class body: {stmt.__class__.__name__}")

    new_class = metaclass(class_name, tuple(bases), class_dict)
    state[class_name] = new_class
    return new_class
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
1. `evaluate_class_def` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_class_def` must be clearly simpler (fewer branches).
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
# the complete new version of evaluate_class_def, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
class _ClassFunctionCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        class_dict[stmt.name] = evaluate_ast(stmt, state, static_tools, custom_tools, authorized_imports)


class _ClassAnnotationNameCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        annotation = evaluate_ast(stmt.annotation, state, static_tools, custom_tools, authorized_imports)
        class_dict.setdefault("__annotations__", {})[target.id] = annotation
        if has_value:
            class_dict[target.id] = value


class _ClassAnnotationAttributeCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        if has_value:
            setattr(obj, target.attr, value)


class _ClassAnnotationSubscriptCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        container = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        index = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
        if has_value:
            container[index] = value


_CLASS_ANNOTATION_COMMANDS = {
    ast.Name: _ClassAnnotationNameCommand(),
    ast.Attribute: _ClassAnnotationAttributeCommand(),
    ast.Subscript: _ClassAnnotationSubscriptCommand(),
}


class _ClassAnnAssignCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        has_value = bool(stmt.value)
        if has_value:
            value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
        target = stmt.target
        command = next(
            (command for target_type, command in _CLASS_ANNOTATION_COMMANDS.items() if isinstance(target, target_type)),
            None,
        )
        if command is None:
            raise InterpreterError(f"Unsupported AnnAssign target in class body: {type(target).__name__}")
        command.execute(
            stmt, target, value if has_value else None, has_value,
            state, static_tools, custom_tools, authorized_imports, class_dict,
        )


class _ClassAssignNameCommand:
    def execute(self, target, value, state, static_tools, custom_tools, authorized_imports, class_dict):
        class_dict[target.id] = value


class _ClassAssignAttributeCommand:
    def execute(self, target, value, state, static_tools, custom_tools, authorized_imports, class_dict):
        obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        setattr(obj, target.attr, value)


_CLASS_ASSIGN_TARGET_COMMANDS = {
    ast.Name: _ClassAssignNameCommand(),
    ast.Attribute: _ClassAssignAttributeCommand(),
}


class _ClassAssignCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
        for target in stmt.targets:
            command = next(
                (command for target_type, command in _CLASS_ASSIGN_TARGET_COMMANDS.items() if isinstance(target, target_type)),
                None,
            )
            if command is not None:
                command.execute(target, value, state, static_tools, custom_tools, authorized_imports, class_dict)


class _ClassPassCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        pass


class _ClassDocstringCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        class_dict["__doc__"] = stmt.value.value


_CLASS_BODY_COMMANDS = {
    ast.FunctionDef: _ClassFunctionCommand(),
    ast.AnnAssign: _ClassAnnAssignCommand(),
    ast.Assign: _ClassAssignCommand(),
    ast.Pass: _ClassPassCommand(),
}


def _class_body_command(stmt, class_def):
    for statement_type, command in _CLASS_BODY_COMMANDS.items():
        if isinstance(stmt, statement_type):
            return command
    if (
        isinstance(stmt, ast.Expr)
        and stmt == class_def.body[0]
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    ):
        return _ClassDocstringCommand()
    return None
```

### NEW FUNCTION
```python
def evaluate_class_def(
    class_def: ast.ClassDef,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> type:
    class_name = class_def.name
    bases = [evaluate_ast(base, state, static_tools, custom_tools, authorized_imports) for base in class_def.bases]

    metaclass = type
    for base in bases:
        base_metaclass = type(base)
        if base_metaclass is not type:
            metaclass = base_metaclass
            break

    if hasattr(metaclass, "__prepare__"):
        class_dict = metaclass.__prepare__(class_name, bases)
    else:
        class_dict = {}

    for stmt in class_def.body:
        command = _class_body_command(stmt, class_def)
        if command is None:
            raise InterpreterError(f"Unsupported statement in class body: {stmt.__class__.__name__}")
        command.execute(stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def)

    new_class = metaclass(class_name, tuple(bases), class_dict)
    state[class_name] = new_class
    return new_class
```

- Added command classes for class body statements and assignment targets, with module level dispatch tables.
- Preserved the existing fallback exceptions and evaluation order.