### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _TypeHintHandler:
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        return _NOT_HANDLED


class _PlainTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is not None:
            return _NOT_HANDLED
        try:
            return _get_json_schema_type(hint)
        except KeyError:
            raise TypeHintParsingException(
                "Couldn't parse this type hint, likely due to a custom class or object: ",
                hint,
            )


class _UnionTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is Union or (hasattr(types, "UnionType") and origin is types.UnionType):
            return _parse_union_type(args)
        return _NOT_HANDLED


class _ListTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is not list:
            return _NOT_HANDLED
        if not args:
            return {"type": "array"}
        return {"type": "array", "items": _parse_type_hint(args[0])}


class _TupleTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is not tuple:
            return _NOT_HANDLED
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


class _DictTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is not dict:
            return _NOT_HANDLED
        out = {"type": "object"}
        if len(args) == 2:
            out["additionalProperties"] = _parse_type_hint(args[1])
        return out


class _LiteralTypeHintHandler(_TypeHintHandler):
    def handle(self, hint: type, origin: Any, args: tuple) -> Any:
        if origin is not Literal:
            return _NOT_HANDLED
        literal_types = set(type(arg) for arg in args)
        final_type = _parse_union_type(literal_types)
        final_type.update({"enum": [arg for arg in args if arg is not None]})
        return final_type


_TYPE_HINT_HANDLERS = (
    _PlainTypeHintHandler(),
    _UnionTypeHintHandler(),
    _ListTypeHintHandler(),
    _TupleTypeHintHandler(),
    _DictTypeHintHandler(),
    _LiteralTypeHintHandler(),
)
```

### NEW FUNCTION
```python
def _parse_type_hint(hint: type) -> dict:
    origin = get_origin(hint)
    args = get_args(hint)

    for handler in _TYPE_HINT_HANDLERS:
        result = handler.handle(hint, origin, args)
        if result is not _NOT_HANDLED:
            return result

    raise TypeHintParsingException("Couldn't parse this type hint, likely due to a custom class or object: ", hint)
```

- Moved each origin case into a handler and kept the original order.
- Used a sentinel so valid results can include `None`.
- Preserved the fallback exception and its message.