### NEW MODULE CODE
```python
class _NotHandled:
    pass


_NOT_HANDLED = _NotHandled()


class _SerializationHandler:
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        return _NOT_HANDLED


class _PrimitiveHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is str or obj_type is int or obj_type is float or obj_type is bool or obj is None:
            return obj
        return _NOT_HANDLED


class _ListHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is list:
            return [SafeSerializer.to_json_safe(item) for item in obj]
        return _NOT_HANDLED


class _TupleHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is tuple:
            return {"__type__": "tuple", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _DictHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is dict:
            if all(type(k) is str for k in obj):
                return {k: SafeSerializer.to_json_safe(v) for k, v in obj.items()}
            return {
                "__type__": "dict_with_complex_keys",
                "data": [[SafeSerializer.to_json_safe(k), SafeSerializer.to_json_safe(v)] for k, v in obj.items()],
            }
        return _NOT_HANDLED


class _SetHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is set:
            return {"__type__": "set", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _FrozenSetHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is frozenset:
            return {"__type__": "frozenset", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        return _NOT_HANDLED


class _BytesHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is bytes:
            return {"__type__": "bytes", "data": base64.b64encode(obj).decode()}
        return _NOT_HANDLED


class _ComplexHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if obj_type is complex:
            return {"__type__": "complex", "real": obj.real, "imag": obj.imag}
        return _NOT_HANDLED


class _DatetimeHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if type_module == "datetime":
            if type_name == "datetime":
                return {"__type__": "datetime", "data": obj.isoformat()}
            if type_name == "date":
                return {"__type__": "date", "data": obj.isoformat()}
            if type_name == "time":
                return {"__type__": "time", "data": obj.isoformat()}
            if type_name == "timedelta":
                return {"__type__": "timedelta", "total_seconds": obj.total_seconds()}
        return _NOT_HANDLED


class _DecimalHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if type_module == "decimal" and type_name == "Decimal":
            return {"__type__": "Decimal", "data": str(obj)}
        return _NOT_HANDLED


class _PathHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if type_module.startswith("pathlib") and "Path" in type_name:
            return {"__type__": "Path", "data": str(obj)}
        return _NOT_HANDLED


class _PILImageHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        pil_image_cls = SafeSerializer._get_optional_type("PIL.Image", "Image")
        if pil_image_cls is not None and isinstance(obj, pil_image_cls):
            buffer = BytesIO()
            obj.save(buffer, format="PNG")
            return {"__type__": "PIL.Image", "data": base64.b64encode(buffer.getvalue()).decode()}
        return _NOT_HANDLED


class _NumpyHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        if type_module == "numpy" or type_module.startswith("numpy."):
            np_ndarray = SafeSerializer._get_optional_type("numpy", "ndarray")
            if np_ndarray is not None and obj_type is np_ndarray:
                return {"__type__": "ndarray", "data": obj.tolist(), "dtype": str(obj.dtype)}
            np_integer = SafeSerializer._get_optional_type("numpy", "integer")
            np_floating = SafeSerializer._get_optional_type("numpy", "floating")
            if (np_integer and isinstance(obj, np_integer)) or (np_floating and isinstance(obj, np_floating)):
                return obj.item()
        return _NOT_HANDLED


class _DataclassHandler(_SerializationHandler):
    def handle(self, obj: Any, obj_type: type, type_module: str, type_name: str) -> Any:
        import dataclasses

        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return {
                "__type__": "dataclass",
                "class_name": type_name,
                "module": type_module,
                "data": {f.name: SafeSerializer.to_json_safe(getattr(obj, f.name)) for f in dataclasses.fields(obj)},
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
    _DatetimeHandler(),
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
        obj_type = type(obj)
        type_module = getattr(obj_type, "__module__", "")
        type_name = obj_type.__name__

        for handler in _JSON_SAFE_HANDLERS:
            result = handler.handle(obj, obj_type, type_module, type_name)
            if result is not _NOT_HANDLED:
                return result

        raise SerializationError(f"Cannot safely serialize object of type {type_name}")
```


- Extracted each serialization path into an ordered handler; the chain preserves the original match order.
- Used a dedicated sentinel so valid `None` results remain distinguishable from “not handled.”