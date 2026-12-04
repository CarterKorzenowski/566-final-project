### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _JsonSafeHandler:
    def handle(self, obj: Any) -> Any:
        return _NOT_HANDLED


class _PrimitiveHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) in (str, int, float, bool) or obj is None:
            return obj
        return _NOT_HANDLED


class _ListHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is list:
            return [SafeSerializer.to_json_safe(item) for item in obj]
        return _NOT_HANDLED


class _TupleHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is tuple:
            return {"__type__": "tuple", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _DictHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is not dict:
            return _NOT_HANDLED
        if all(type(key) is str for key in obj):
            return {key: SafeSerializer.to_json_safe(value) for key, value in obj.items()}
        return {
            "__type__": "dict_with_complex_keys",
            "data": [[SafeSerializer.to_json_safe(key), SafeSerializer.to_json_safe(value)] for key, value in obj.items()],
        }


class _SetHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is set:
            return {"__type__": "set", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _FrozenSetHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is frozenset:
            return {"__type__": "frozenset", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _BytesHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is bytes:
            return {"__type__": "bytes", "data": base64.b64encode(obj).decode()}
        return _NOT_HANDLED


class _ComplexHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is complex:
            return {"__type__": "complex", "real": obj.real, "imag": obj.imag}
        return _NOT_HANDLED


class _DateTimeHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        type_module = getattr(obj_type, "__module__", "")
        type_name = obj_type.__name__
        if type_module != "datetime":
            return _NOT_HANDLED
        if type_name in ("datetime", "date", "time"):
            return {"__type__": type_name, "data": obj.isoformat()}
        if type_name == "timedelta":
            return {"__type__": "timedelta", "total_seconds": obj.total_seconds()}
        return _NOT_HANDLED


class _DecimalHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if getattr(obj_type, "__module__", "") == "decimal" and obj_type.__name__ == "Decimal":
            return {"__type__": "Decimal", "data": str(obj)}
        return _NOT_HANDLED


class _PathHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if getattr(obj_type, "__module__", "").startswith("pathlib") and "Path" in obj_type.__name__:
            return {"__type__": "Path", "data": str(obj)}
        return _NOT_HANDLED


class _PILImageHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        pil_image_cls = SafeSerializer._get_optional_type("PIL.Image", "Image")
        if pil_image_cls is None or not isinstance(obj, pil_image_cls):
            return _NOT_HANDLED
        buffer = BytesIO()
        obj.save(buffer, format="PNG")
        return {"__type__": "PIL.Image", "data": base64.b64encode(buffer.getvalue()).decode()}


class _NumpyHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        type_module = getattr(obj_type, "__module__", "")
        if type_module != "numpy" and not type_module.startswith("numpy."):
            return _NOT_HANDLED
        np_ndarray = SafeSerializer._get_optional_type("numpy", "ndarray")
        if np_ndarray is not None and obj_type is np_ndarray:
            return {"__type__": "ndarray", "data": obj.tolist(), "dtype": str(obj.dtype)}
        np_integer = SafeSerializer._get_optional_type("numpy", "integer")
        np_floating = SafeSerializer._get_optional_type("numpy", "floating")
        if (np_integer and isinstance(obj, np_integer)) or (np_floating and isinstance(obj, np_floating)):
            return obj.item()
        return _NOT_HANDLED


class _DataclassHandler(_JsonSafeHandler):
    def handle(self, obj: Any) -> Any:
        import dataclasses

        obj_type = type(obj)
        type_name = obj_type.__name__
        type_module = getattr(obj_type, "__module__", "")
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return {
                "__type__": "dataclass",
                "class_name": type_name,
                "module": type_module,
                "data": {
                    field.name: SafeSerializer.to_json_safe(getattr(obj, field.name))
                    for field in dataclasses.fields(obj)
                },
            }
        return _NOT_HANDLED


_JSON_SAFE_HANDLERS = (
    _PrimitiveHandler(),
    _ListHandler(),
    _TupleHandler(),
    _DictHandler(),
    _SetHandler(),
    _FrozenSetHandler(),
    _BytesHandler(),
    _ComplexHandler(),
    _DateTimeHandler(),
    _DecimalHandler(),
    _PathHandler(),
    _PILImageHandler(),
    _NumpyHandler(),
    _DataclassHandler(),
)
```

### NEW FUNCTION
```python
    @staticmethod
    def to_json_safe(obj: Any) -> Any:
        """Convert Python objects to JSON-serializable format with type markers.

        Args:
            obj: Object to convert.

        Returns:
            JSON-serializable representation.

        Raises:
            SerializationError: If the object cannot be safely serialized.
        """
        for handler in _JSON_SAFE_HANDLERS:
            result = handler.handle(obj)
            if result is not _NOT_HANDLED:
                return result

        type_name = type(obj).__name__
        raise SerializationError(f"Cannot safely serialize object of type {type_name}")
```

- Split each serialization path into a handler and retained the original order.
- Used a dedicated sentinel so `None` remains a valid result.
- Kept the original fallback exception message.