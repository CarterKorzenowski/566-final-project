### NEW MODULE CODE
```python
NOT_HANDLED = object()


class _SerializationHandler:
    def handle(self, obj: Any) -> Any:
        return NOT_HANDLED


class _PrimitiveHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) in (str, int, float, bool) or obj is None:
            return obj
        return NOT_HANDLED


class _ListHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is list:
            return [SafeSerializer.to_json_safe(item) for item in obj]
        return NOT_HANDLED


class _TupleHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is tuple:
            return {"__type__": "tuple", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return NOT_HANDLED


class _DictHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        if type(obj) is not dict:
            return NOT_HANDLED
        if all(type(key) is str for key in obj):
            return {key: SafeSerializer.to_json_safe(value) for key, value in obj.items()}
        return {
            "__type__": "dict_with_complex_keys",
            "data": [[SafeSerializer.to_json_safe(key), SafeSerializer.to_json_safe(value)] for key, value in obj.items()],
        }


class _BuiltinHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if obj_type is set:
            return {"__type__": "set", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        if obj_type is frozenset:
            return {"__type__": "frozenset", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        if obj_type is bytes:
            return {"__type__": "bytes", "data": base64.b64encode(obj).decode()}
        if obj_type is complex:
            return {"__type__": "complex", "real": obj.real, "imag": obj.imag}
        return NOT_HANDLED


class _DateTimeHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if getattr(obj_type, "__module__", "") != "datetime":
            return NOT_HANDLED
        type_name = obj_type.__name__
        if type_name == "datetime":
            return {"__type__": "datetime", "data": obj.isoformat()}
        if type_name == "date":
            return {"__type__": "date", "data": obj.isoformat()}
        if type_name == "time":
            return {"__type__": "time", "data": obj.isoformat()}
        if type_name == "timedelta":
            return {"__type__": "timedelta", "total_seconds": obj.total_seconds()}
        return NOT_HANDLED


class _DecimalHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if getattr(obj_type, "__module__", "") == "decimal" and obj_type.__name__ == "Decimal":
            return {"__type__": "Decimal", "data": str(obj)}
        return NOT_HANDLED


class _PathHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        if getattr(obj_type, "__module__", "").startswith("pathlib") and "Path" in obj_type.__name__:
            return {"__type__": "Path", "data": str(obj)}
        return NOT_HANDLED


class _PILImageHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        pil_image_cls = SafeSerializer._get_optional_type("PIL.Image", "Image")
        if pil_image_cls is not None and isinstance(obj, pil_image_cls):
            buffer = BytesIO()
            obj.save(buffer, format="PNG")
            return {"__type__": "PIL.Image", "data": base64.b64encode(buffer.getvalue()).decode()}
        return NOT_HANDLED


class _NumpyHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        obj_type = type(obj)
        type_module = getattr(obj_type, "__module__", "")
        if type_module != "numpy" and not type_module.startswith("numpy."):
            return NOT_HANDLED
        np_ndarray = SafeSerializer._get_optional_type("numpy", "ndarray")
        if np_ndarray is not None and obj_type is np_ndarray:
            return {"__type__": "ndarray", "data": obj.tolist(), "dtype": str(obj.dtype)}
        np_integer = SafeSerializer._get_optional_type("numpy", "integer")
        np_floating = SafeSerializer._get_optional_type("numpy", "floating")
        if (np_integer and isinstance(obj, np_integer)) or (np_floating and isinstance(obj, np_floating)):
            return obj.item()
        return NOT_HANDLED


class _DataclassHandler(_SerializationHandler):
    def handle(self, obj: Any) -> Any:
        import dataclasses

        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            obj_type = type(obj)
            return {
                "__type__": "dataclass",
                "class_name": obj_type.__name__,
                "module": getattr(obj_type, "__module__", ""),
                "data": {
                    field.name: SafeSerializer.to_json_safe(getattr(obj, field.name))
                    for field in dataclasses.fields(obj)
                },
            }
        return NOT_HANDLED


_SERIALIZATION_HANDLERS = (
    _PrimitiveHandler(),
    _ListHandler(),
    _TupleHandler(),
    _DictHandler(),
    _BuiltinHandler(),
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
        for handler in _SERIALIZATION_HANDLERS:
            result = handler.handle(obj)
            if result is not NOT_HANDLED:
                return result

        type_name = type(obj).__name__
        raise SerializationError(f"Cannot safely serialize object of type {type_name}")
```


- Moved each serialization path into a handler and retained the original order.
- Kept `None` distinct from the not-handled signal with a sentinel.