===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `_parse_type_hint` in `src/smolagents/_function_type_hints_utils.py`
(cyclomatic complexity 19, cognitive complexity 16, 47 lines).
Why this target was chosen: It selects among distinct schema-conversion algorithms based on the type hint origin, making each origin’s conversion a natural strategy.

## How to apply Strategy here
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.

## The function to refactor
```python
def _parse_type_hint(hint: type) -> dict:
    origin = get_origin(hint)
    args = get_args(hint)

    if origin is None:
        try:
            return _get_json_schema_type(hint)
        except KeyError:
            raise TypeHintParsingException(
                "Couldn't parse this type hint, likely due to a custom class or object: ",
                hint,
            )

    elif origin is Union or (hasattr(types, "UnionType") and origin is types.UnionType):
        return _parse_union_type(args)

    elif origin is list:
        if not args:
            return {"type": "array"}
        else:
            # Lists can only have a single type argument, so recurse into it
            return {"type": "array", "items": _parse_type_hint(args[0])}

    elif origin is tuple:
        if not args:
            return {"type": "array"}
        if len(args) == 1:
            raise TypeHintParsingException(
                f"The type hint {str(hint).replace('typing.', '')} is a Tuple with a single element, which "
                "we do not automatically convert to JSON schema as it is rarely necessary. If this input can contain "
                "more than one element, we recommend "
                "using a List[] type instead, or if it really is a single element, remove the Tuple[] wrapper and just "
                "pass the element directly."
            )
        if ... in args:
            raise TypeHintParsingException(
                "Conversion of '...' is not supported in Tuple type hints. "
                "Use List[] types for variable-length"
                " inputs instead."
            )
        return {"type": "array", "prefixItems": [_parse_type_hint(t) for t in args]}

    elif origin is dict:
        # The JSON equivalent to a dict is 'object', which mandates that all keys are strings
        # However, we can specify the type of the dict values with "additionalProperties"
        out = {"type": "object"}
        if len(args) == 2:
            out["additionalProperties"] = _parse_type_hint(args[1])
        return out

    elif origin is Literal:
        literal_types = set(type(arg) for arg in args)
        final_type = _parse_union_type(literal_types)

        # None literal value is represented by 'nullable' field set by _parse_union_type
        final_type.update({"enum": [arg for arg in args if arg is not None]})
        return final_type

    raise TypeHintParsingException("Couldn't parse this type hint, likely due to a custom class or object: ", hint)
```

## Context
Imports at the top of the file:
```python
import inspect
import json
import re
import types
from collections.abc import Callable
from copy import copy
from typing import (
    Any,
    Literal,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)
```

Where it is called (keep these calls working):
src/smolagents/_function_type_hints_utils.py:297: properties[param_name] = _parse_type_hint(param_type)
src/smolagents/_function_type_hints_utils.py:347: return {"type": "array", "items": _parse_type_hint(args[0])}
src/smolagents/_function_type_hints_utils.py:366: return {"type": "array", "prefixItems": [_parse_type_hint(t) for t in args]}
src/smolagents/_function_type_hints_utils.py:373: out["additionalProperties"] = _parse_type_hint(args[1])
src/smolagents/_function_type_hints_utils.py:388: subtypes = [_parse_type_hint(t) for t in args if t is not type(None)]

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `_parse_type_hint` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `_parse_type_hint` must be clearly simpler (fewer branches).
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
# the complete new version of _parse_type_hint, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
from typing import Protocol


class _TypeHintParsingStrategy(Protocol):
    def parse(self, hint: type, args: tuple) -> dict: ...


class _PlainTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        try:
            return _get_json_schema_type(hint)
        except KeyError:
            raise TypeHintParsingException(
                "Couldn't parse this type hint, likely due to a custom class or object: ",
                hint,
            )


class _UnionTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        return _parse_union_type(args)


class _ListTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        if not args:
            return {"type": "array"}
        else:
            # Lists can only have a single type argument, so recurse into it
            return {"type": "array", "items": _parse_type_hint(args[0])}


class _TupleTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        if not args:
            return {"type": "array"}
        if len(args) == 1:
            raise TypeHintParsingException(
                f"The type hint {str(hint).replace('typing.', '')} is a Tuple with a single element, which "
                "we do not automatically convert to JSON schema as it is rarely necessary. If this input can contain "
                "more than one element, we recommend "
                "using a List[] type instead, or if it really is a single element, remove the Tuple[] wrapper and just "
                "pass the element directly."
            )
        if ... in args:
            raise TypeHintParsingException(
                "Conversion of '...' is not supported in Tuple type hints. "
                "Use List[] types for variable-length"
                " inputs instead."
            )
        return {"type": "array", "prefixItems": [_parse_type_hint(t) for t in args]}


class _DictTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        # The JSON equivalent to a dict is 'object', which mandates that all keys are strings
        # However, we can specify the type of the dict values with "additionalProperties"
        out = {"type": "object"}
        if len(args) == 2:
            out["additionalProperties"] = _parse_type_hint(args[1])
        return out


class _LiteralTypeHintStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        literal_types = set(type(arg) for arg in args)
        final_type = _parse_union_type(literal_types)

        # None literal value is represented by 'nullable' field set by _parse_union_type
        final_type.update({"enum": [arg for arg in args if arg is not None]})
        return final_type


_PLAIN_TYPE_HINT_STRATEGY = _PlainTypeHintStrategy()
_UNION_TYPE_HINT_STRATEGY = _UnionTypeHintStrategy()
_LIST_TYPE_HINT_STRATEGY = _ListTypeHintStrategy()
_TUPLE_TYPE_HINT_STRATEGY = _TupleTypeHintStrategy()
_DICT_TYPE_HINT_STRATEGY = _DictTypeHintStrategy()
_LITERAL_TYPE_HINT_STRATEGY = _LiteralTypeHintStrategy()
_UNSUPPORTED_TYPE_HINT_STRATEGY = None

_TYPE_HINT_STRATEGIES = {
    list: _LIST_TYPE_HINT_STRATEGY,
    tuple: _TUPLE_TYPE_HINT_STRATEGY,
    dict: _DICT_TYPE_HINT_STRATEGY,
    Literal: _LITERAL_TYPE_HINT_STRATEGY,
}
```

### NEW FUNCTION
```python
def _parse_type_hint(hint: type) -> dict:
    origin = get_origin(hint)
    args = get_args(hint)

    if origin is None:
        strategy = _PLAIN_TYPE_HINT_STRATEGY
    elif origin is Union or (hasattr(types, "UnionType") and origin is types.UnionType):
        strategy = _UNION_TYPE_HINT_STRATEGY
    else:
        strategy = _TYPE_HINT_STRATEGIES.get(origin, _UNSUPPORTED_TYPE_HINT_STRATEGY)

    if strategy is None:
        raise TypeHintParsingException(
            "Couldn't parse this type hint, likely due to a custom class or object: ",
            hint,
        )
    return strategy.parse(hint, args)
```

- Moved each origin’s conversion logic into its own strategy class.
- Kept the original origin checks, conversion behavior, and error messages.