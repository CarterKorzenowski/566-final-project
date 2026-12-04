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