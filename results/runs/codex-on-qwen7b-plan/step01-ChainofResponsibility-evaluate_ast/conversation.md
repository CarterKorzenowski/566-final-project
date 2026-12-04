===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Chain of Responsibility** pattern to `evaluate_ast` in `src/smolagents/local_python_executor.py`
(cyclomatic complexity 58, cognitive complexity 54, 115 lines).
Why this target was chosen: The function uses multiple if/elif statements to handle different types of AST nodes, which is a classic example of the Chain of Responsibility pattern.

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
    if isinstance(expression, ast.Assign):
        # Assignment -> we evaluate the assignment which should update the state
        # We return the variable assigned as it may be used to determine the final result.
        return evaluate_assign(expression, *common_params)
    elif isinstance(expression, ast.AnnAssign):
        return evaluate_annassign(expression, *common_params)
    elif isinstance(expression, ast.AugAssign):
        return evaluate_augassign(expression, *common_params)
    elif isinstance(expression, ast.Call):
        # Function call -> we return the value of the function call
        return evaluate_call(expression, *common_params)
    elif isinstance(expression, ast.Constant):
        # Constant -> just return the value
        return expression.value
    elif isinstance(expression, ast.Tuple):
        return tuple((evaluate_ast(elt, *common_params) for elt in expression.elts))
    elif isinstance(expression, ast.GeneratorExp):
        return evaluate_generatorexp(expression, *common_params)
    elif isinstance(expression, ast.ListComp):
        return evaluate_listcomp(expression, *common_params)
    elif isinstance(expression, ast.DictComp):
        return evaluate_dictcomp(expression, *common_params)
    elif isinstance(expression, ast.SetComp):
        return evaluate_setcomp(expression, *common_params)
    elif isinstance(expression, ast.UnaryOp):
        return evaluate_unaryop(expression, *common_params)
    elif isinstance(expression, ast.Starred):
        return evaluate_ast(expression.value, *common_params)
    elif isinstance(expression, ast.BoolOp):
        # Boolean operation -> evaluate the operation
        return evaluate_boolop(expression, *common_params)
    elif isinstance(expression, ast.Break):
        raise BreakException()
    elif isinstance(expression, ast.Continue):
        raise ContinueException()
    elif isinstance(expression, ast.BinOp):
        # Binary operation -> execute operation
        return evaluate_binop(expression, *common_params)
    elif isinstance(expression, ast.Compare):
        # Comparison -> evaluate the comparison
        return evaluate_condition(expression, *common_params)
    elif isinstance(expression, ast.Lambda):
        return evaluate_lambda(expression, *common_params)
    elif isinstance(expression, ast.FunctionDef):
        return evaluate_function_def(expression, *common_params)
    elif isinstance(expression, ast.Dict):
        # Dict -> evaluate all keys and values
        keys = (evaluate_ast(k, *common_params) for k in expression.keys)
        values = (evaluate_ast(v, *common_params) for v in expression.values)
        return dict(zip(keys, values))
    elif isinstance(expression, ast.Expr):
        # Expression -> evaluate the content
        return evaluate_ast(expression.value, *common_params)
    elif isinstance(expression, ast.For):
        # For loop -> execute the loop
        return evaluate_for(expression, *common_params)
    elif isinstance(expression, ast.FormattedValue):
        # Formatted value (part of f-string) -> evaluate the content and format it
        value = evaluate_ast(expression.value, *common_params)
        # Early return if no format spec
        if not expression.format_spec:
            return value
        # Apply format specification
        format_spec = evaluate_ast(expression.format_spec, *common_params)
        return format(value, format_spec)
    elif isinstance(expression, ast.If):
        # If -> execute the right branch
        return evaluate_if(expression, *common_params)
    elif hasattr(ast, "Index") and isinstance(expression, ast.Index):
        return evaluate_ast(expression.value, *common_params)
    elif isinstance(expression, ast.JoinedStr):
        return "".join([str(evaluate_ast(v, *common_params)) for v in expression.values])
    elif isinstance(expression, ast.List):
        # List -> evaluate all elements
        return [evaluate_ast(elt, *common_params) for elt in expression.elts]
    elif isinstance(expression, ast.Name):
        # Name -> pick up the value in the state
        return evaluate_name(expression, *common_params)
    elif isinstance(expression, ast.Subscript):
        # Subscript -> return the value of the indexing
        return evaluate_subscript(expression, *common_params)
    elif isinstance(expression, ast.IfExp):
        test_val = evaluate_ast(expression.test, *common_params)
        if test_val:
            return evaluate_ast(expression.body, *common_params)
        else:
            return evaluate_ast(expression.orelse, *common_params)
    elif isinstance(expression, ast.Attribute):
        return evaluate_attribute(expression, *common_params)
    elif isinstance(expression, ast.Slice):
        return slice(
            evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
            evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
            evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
        )
    elif isinstance(expression, ast.While):
        return evaluate_while(expression, *common_params)
    elif isinstance(expression, (ast.Import, ast.ImportFrom)):
        return evaluate_import(expression, state, authorized_imports)
    elif isinstance(expression, ast.ClassDef):
        return evaluate_class_def(expression, *common_params)
    elif isinstance(expression, ast.Try):
        return evaluate_try(expression, *common_params)
    elif isinstance(expression, ast.Raise):
        return evaluate_raise(expression, *common_params)
    elif isinstance(expression, ast.Assert):
        return evaluate_assert(expression, *common_params)
    elif isinstance(expression, ast.With):
        return evaluate_with(expression, *common_params)
    elif isinstance(expression, ast.Set):
        return set((evaluate_ast(elt, *common_params) for elt in expression.elts))
    elif isinstance(expression, ast.Return):
        raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)
    elif isinstance(expression, ast.Pass):
        return None
    elif isinstance(expression, ast.Delete):
        return evaluate_delete(expression, *common_params)
    else:
        # For now we refuse anything else. Let's add things as we need them.
        raise InterpreterError(f"{expression.__class__.__name__} is not supported.")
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
src/smolagents/local_python_executor.py:392: value = evaluate_ast(expression.value, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:403: operand = evaluate_ast(expression.operand, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:429: return evaluate_ast(
src/smolagents/local_python_executor.py:448: while evaluate_ast(while_loop.test, state, static_tools, custom_tools, authorized_imports):
src/smolagents/local_python_executor.py:451: evaluate_ast(node, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:475: evaluate_ast(d, state, static_tools, custom_tools, authorized_imports) for d in func_def.args.defaults
src/smolagents/local_python_executor.py:512: result = evaluate_ast(stmt, func_state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:548: bases = [evaluate_ast(base, state, static_tools, custom_tools, authorized_imports) for base in class_def.bases]
src/smolagents/local_python_executor.py:567: class_dict[stmt.name] = evaluate_ast(stmt, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:570: value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:575: annotation = evaluate_ast(stmt.annotation, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:582: obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:588: container = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:589: index = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
src/smolagents/local_python_executor.py:596: value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `evaluate_ast` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `evaluate_ast` must be clearly simpler (fewer branches).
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
# the complete new version of evaluate_ast, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
NOT_HANDLED = object()


class _ASTHandler(ABC):
    @abstractmethod
    def handle(self, expression, common_params, state, authorized_imports):
        pass


class _TypeHandler(_ASTHandler):
    def __init__(self, node_type, evaluator):
        self.node_type = node_type
        self.evaluator = evaluator

    def handle(self, expression, common_params, state, authorized_imports):
        if isinstance(expression, self.node_type):
            return self.evaluator(expression, common_params, state, authorized_imports)
        return NOT_HANDLED


def _evaluate_constant(expression, common_params, state, authorized_imports):
    return expression.value


def _evaluate_tuple(expression, common_params, state, authorized_imports):
    return tuple(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _evaluate_starred(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_break(expression, common_params, state, authorized_imports):
    raise BreakException()


def _evaluate_continue(expression, common_params, state, authorized_imports):
    raise ContinueException()


def _evaluate_dict(expression, common_params, state, authorized_imports):
    keys = (evaluate_ast(k, *common_params) for k in expression.keys)
    values = (evaluate_ast(v, *common_params) for v in expression.values)
    return dict(zip(keys, values))


def _evaluate_expr(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_formatted_value(expression, common_params, state, authorized_imports):
    value = evaluate_ast(expression.value, *common_params)
    if not expression.format_spec:
        return value
    format_spec = evaluate_ast(expression.format_spec, *common_params)
    return format(value, format_spec)


def _evaluate_index(expression, common_params, state, authorized_imports):
    return evaluate_ast(expression.value, *common_params)


def _evaluate_joined_str(expression, common_params, state, authorized_imports):
    return "".join([str(evaluate_ast(v, *common_params)) for v in expression.values])


def _evaluate_list(expression, common_params, state, authorized_imports):
    return [evaluate_ast(elt, *common_params) for elt in expression.elts]


def _evaluate_ifexp(expression, common_params, state, authorized_imports):
    test_val = evaluate_ast(expression.test, *common_params)
    if test_val:
        return evaluate_ast(expression.body, *common_params)
    else:
        return evaluate_ast(expression.orelse, *common_params)


def _evaluate_slice(expression, common_params, state, authorized_imports):
    return slice(
        evaluate_ast(expression.lower, *common_params) if expression.lower is not None else None,
        evaluate_ast(expression.upper, *common_params) if expression.upper is not None else None,
        evaluate_ast(expression.step, *common_params) if expression.step is not None else None,
    )


def _evaluate_import_node(expression, common_params, state, authorized_imports):
    return evaluate_import(expression, state, authorized_imports)


def _evaluate_set(expression, common_params, state, authorized_imports):
    return set(evaluate_ast(elt, *common_params) for elt in expression.elts)


def _evaluate_return(expression, common_params, state, authorized_imports):
    raise ReturnException(evaluate_ast(expression.value, *common_params) if expression.value else None)


def _evaluate_pass(expression, common_params, state, authorized_imports):
    return None


_AST_HANDLERS = (
    _TypeHandler(ast.Assign, lambda e, p, s, a: evaluate_assign(e, *p)),
    _TypeHandler(ast.AnnAssign, lambda e, p, s, a: evaluate_annassign(e, *p)),
    _TypeHandler(ast.AugAssign, lambda e, p, s, a: evaluate_augassign(e, *p)),
    _TypeHandler(ast.Call, lambda e, p, s, a: evaluate_call(e, *p)),
    _TypeHandler(ast.Constant, _evaluate_constant),
    _TypeHandler(ast.Tuple, _evaluate_tuple),
    _TypeHandler(ast.GeneratorExp, lambda e, p, s, a: evaluate_generatorexp(e, *p)),
    _TypeHandler(ast.ListComp, lambda e, p, s, a: evaluate_listcomp(e, *p)),
    _TypeHandler(ast.DictComp, lambda e, p, s, a: evaluate_dictcomp(e, *p)),
    _TypeHandler(ast.SetComp, lambda e, p, s, a: evaluate_setcomp(e, *p)),
    _TypeHandler(ast.UnaryOp, lambda e, p, s, a: evaluate_unaryop(e, *p)),
    _TypeHandler(ast.Starred, _evaluate_starred),
    _TypeHandler(ast.BoolOp, lambda e, p, s, a: evaluate_boolop(e, *p)),
    _TypeHandler(ast.Break, _evaluate_break),
    _TypeHandler(ast.Continue, _evaluate_continue),
    _TypeHandler(ast.BinOp, lambda e, p, s, a: evaluate_binop(e, *p)),
    _TypeHandler(ast.Compare, lambda e, p, s, a: evaluate_condition(e, *p)),
    _TypeHandler(ast.Lambda, lambda e, p, s, a: evaluate_lambda(e, *p)),
    _TypeHandler(ast.FunctionDef, lambda e, p, s, a: evaluate_function_def(e, *p)),
    _TypeHandler(ast.Dict, _evaluate_dict),
    _TypeHandler(ast.Expr, _evaluate_expr),
    _TypeHandler(ast.For, lambda e, p, s, a: evaluate_for(e, *p)),
    _TypeHandler(ast.FormattedValue, _evaluate_formatted_value),
    _TypeHandler(ast.If, lambda e, p, s, a: evaluate_if(e, *p)),
    _TypeHandler(ast.Index, _evaluate_index) if hasattr(ast, "Index") else None,
    _TypeHandler(ast.JoinedStr, _evaluate_joined_str),
    _TypeHandler(ast.List, _evaluate_list),
    _TypeHandler(ast.Name, lambda e, p, s, a: evaluate_name(e, *p)),
    _TypeHandler(ast.Subscript, lambda e, p, s, a: evaluate_subscript(e, *p)),
    _TypeHandler(ast.IfExp, _evaluate_ifexp),
    _TypeHandler(ast.Attribute, lambda e, p, s, a: evaluate_attribute(e, *p)),
    _TypeHandler(ast.Slice, _evaluate_slice),
    _TypeHandler(ast.While, lambda e, p, s, a: evaluate_while(e, *p)),
    _TypeHandler((ast.Import, ast.ImportFrom), _evaluate_import_node),
    _TypeHandler(ast.ClassDef, lambda e, p, s, a: evaluate_class_def(e, *p)),
    _TypeHandler(ast.Try, lambda e, p, s, a: evaluate_try(e, *p)),
    _TypeHandler(ast.Raise, lambda e, p, s, a: evaluate_raise(e, *p)),
    _TypeHandler(ast.Assert, lambda e, p, s, a: evaluate_assert(e, *p)),
    _TypeHandler(ast.With, lambda e, p, s, a: evaluate_with(e, *p)),
    _TypeHandler(ast.Set, _evaluate_set),
    _TypeHandler(ast.Return, _evaluate_return),
    _TypeHandler(ast.Pass, _evaluate_pass),
    _TypeHandler(ast.Delete, lambda e, p, s, a: evaluate_delete(e, *p)),
)


def _dispatch_ast(expression, common_params, state, authorized_imports):
    for handler in _AST_HANDLERS:
        if handler is not None:
            result = handler.handle(expression, common_params, state, authorized_imports)
            if result is not NOT_HANDLED:
                return result
    raise InterpreterError(f"{expression.__class__.__name__} is not supported.")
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
    return _dispatch_ast(expression, common_params, state, authorized_imports)
```

- The ordered handler tuple preserves the original branch precedence.
- `NOT_HANDLED` distinguishes an unmatched node from valid `None` results.
- Each handler delegates to the prior evaluator or preserves the original inline behavior.