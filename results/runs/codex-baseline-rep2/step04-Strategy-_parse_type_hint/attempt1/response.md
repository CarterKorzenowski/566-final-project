### NEW MODULE CODE
```python
class _TypeHintParsingStrategy:
    def parse(self, hint: type, args: tuple) -> dict:
        raise NotImplementedError


class _PlainTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        try:
            return _get_json_schema_type(hint)
        except KeyError:
            raise TypeHintParsingException(
                "Couldn't parse this type hint, likely due to a custom class or object: ",
                hint,
            )


class _UnionTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        return _parse_union_type(args)


class _ListTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        if not args:
            return {"type": "array"}
        else:
            # Lists can only have a single type argument, so recurse into it
            return {"type": "array", "items": _parse_type_hint(args[0])}


class _TupleTypeHintStrategy(_TypeHintParsingStrategy):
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


class _DictTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        # The JSON equivalent to a dict is 'object', which mandates that all keys are strings
        # However, we can specify the type of the dict values with "additionalProperties"
        out = {"type": "object"}
        if len(args) == 2:
            out["additionalProperties"] = _parse_type_hint(args[1])
        return out


class _LiteralTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        literal_types = set(type(arg) for arg in args)
        final_type = _parse_union_type(literal_types)

        # None literal value is represented by 'nullable' field set by _parse_union_type
        final_type.update({"enum": [arg for arg in args if arg is not None]})
        return final_type


class _UnsupportedTypeHintStrategy(_TypeHintParsingStrategy):
    def parse(self, hint: type, args: tuple) -> dict:
        raise TypeHintParsingException(
            "Couldn't parse this type hint, likely due to a custom class or object: ",
            hint,
        )


_TYPE_HINT_PARSING_STRATEGIES = (
    (None, _PlainTypeHintStrategy()),
    (Union, _UnionTypeHintStrategy()),
    (list, _ListTypeHintStrategy()),
    (tuple, _TupleTypeHintStrategy()),
    (dict, _DictTypeHintStrategy()),
    (Literal, _LiteralTypeHintStrategy()),
)
```

### NEW FUNCTION
```python
def _parse_type_hint(hint: type) -> dict:
    origin = get_origin(hint)
    args = get_args(hint)

    if hasattr(types, "UnionType") and origin is types.UnionType:
        strategy = _UnionTypeHintStrategy()
    else:
        strategy = next(
            (
                candidate
                for mode, candidate in _TYPE_HINT_PARSING_STRATEGIES
                if origin is mode
            ),
            _UnsupportedTypeHintStrategy(),
        )

    return strategy.parse(hint, args)
```

- Added one parsing strategy per type-hint mode.
- Kept the existing conversion branches and exception messages in their strategies.
- `_parse_type_hint` now selects a strategy and delegates parsing.