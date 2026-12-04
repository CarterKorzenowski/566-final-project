===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Chain of Responsibility** pattern to `SafeSerializer.to_json_safe` in `src/smolagents/serialization.py`
(cyclomatic complexity 43, cognitive complexity 38, 60 lines).
Why this target was chosen: It checks successive object types and uses the first matching serialization path, so type-specific handlers could remove most of its branches.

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
        # Fast path: use exact type check for primitives (most common case)
        obj_type = type(obj)
        if obj_type is str or obj_type is int or obj_type is float or obj_type is bool or obj is None:
            return obj

        # Fast path: list (very common for return values)
        if obj_type is list:
            return [SafeSerializer.to_json_safe(item) for item in obj]

        # Fast path: tuple (common for multiple return values)
        if obj_type is tuple:
            return {"__type__": "tuple", "data": [SafeSerializer.to_json_safe(item) for item in obj]}

        # Fast path: dict (common, check string keys)
        if obj_type is dict:
            if all(type(k) is str for k in obj):
                return {k: SafeSerializer.to_json_safe(v) for k, v in obj.items()}
            return {
                "__type__": "dict_with_complex_keys",
                "data": [[SafeSerializer.to_json_safe(k), SafeSerializer.to_json_safe(v)] for k, v in obj.items()],
            }

        # Other builtin types - exact type checks
        if obj_type is set:
            return {"__type__": "set", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        if obj_type is frozenset:
            return {"__type__": "frozenset", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
        if obj_type is bytes:
            return {"__type__": "bytes", "data": base64.b64encode(obj).decode()}
        if obj_type is complex:
            return {"__type__": "complex", "real": obj.real, "imag": obj.imag}

        # Use type module/name for lazy-loaded types (avoids import until needed)
        type_module = getattr(obj_type, "__module__", "")
        type_name = obj_type.__name__

        # datetime module types (check module first to skip unrelated types quickly)
        if type_module == "datetime":
            if type_name == "datetime":
                return {"__type__": "datetime", "data": obj.isoformat()}
            if type_name == "date":
                return {"__type__": "date", "data": obj.isoformat()}
            if type_name == "time":
                return {"__type__": "time", "data": obj.isoformat()}
            if type_name == "timedelta":
                return {"__type__": "timedelta", "total_seconds": obj.total_seconds()}

        # decimal.Decimal
        if type_module == "decimal" and type_name == "Decimal":
            return {"__type__": "Decimal", "data": str(obj)}

        # pathlib.Path (and subclasses like PosixPath, WindowsPath)
        if type_module.startswith("pathlib") and "Path" in type_name:
            return {"__type__": "Path", "data": str(obj)}

        # PIL.Image - use cached import
        pil_image_cls = SafeSerializer._get_optional_type("PIL.Image", "Image")
        if pil_image_cls is not None and isinstance(obj, pil_image_cls):
            buffer = BytesIO()
            obj.save(buffer, format="PNG")
            return {"__type__": "PIL.Image", "data": base64.b64encode(buffer.getvalue()).decode()}

        # numpy types - use cached import
        if type_module == "numpy" or type_module.startswith("numpy."):
            np_ndarray = SafeSerializer._get_optional_type("numpy", "ndarray")
            if np_ndarray is not None and obj_type is np_ndarray:
                return {"__type__": "ndarray", "data": obj.tolist(), "dtype": str(obj.dtype)}
            np_integer = SafeSerializer._get_optional_type("numpy", "integer")
            np_floating = SafeSerializer._get_optional_type("numpy", "floating")
            if (np_integer and isinstance(obj, np_integer)) or (np_floating and isinstance(obj, np_floating)):
                return obj.item()

        # dataclass - check last as is_dataclass() has overhead
        import dataclasses

        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return {
                "__type__": "dataclass",
                "class_name": type_name,
                "module": type_module,
                "data": {f.name: SafeSerializer.to_json_safe(getattr(obj, f.name)) for f in dataclasses.fields(obj)},
            }

        raise SerializationError(f"Cannot safely serialize object of type {type_name}")
```

## Context
Imports at the top of the file:
```python
import base64
import json
import pickle
from io import BytesIO
from typing import Any
```

The function is a method of this class:
```python
class SafeSerializer:
    # methods: _get_optional_type, to_json_safe, from_json_safe, dumps, loads, _extract_method_body, get_safe_serializer_code, get_deserializer_code
```

Where it is called (keep these calls working):
src/smolagents/serialization.py:95: return [SafeSerializer.to_json_safe(item) for item in obj]
src/smolagents/serialization.py:99: return {"__type__": "tuple", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
src/smolagents/serialization.py:104: return {k: SafeSerializer.to_json_safe(v) for k, v in obj.items()}
src/smolagents/serialization.py:107: "data": [[SafeSerializer.to_json_safe(k), SafeSerializer.to_json_safe(v)] for k, v in obj.items()],
src/smolagents/serialization.py:112: return {"__type__": "set", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
src/smolagents/serialization.py:114: return {"__type__": "frozenset", "data": [SafeSerializer.to_json_safe(item) for item in obj]}
src/smolagents/serialization.py:168: "data": {f.name: SafeSerializer.to_json_safe(getattr(obj, f.name)) for f in dataclasses.fields(obj)},
src/smolagents/serialization.py:269: json_safe = SafeSerializer.to_json_safe(obj)  # Raises SerializationError if fails
src/smolagents/serialization.py:274: json_safe = SafeSerializer.to_json_safe(obj)
src/smolagents/serialization.py:418: json_safe = to_json_safe(obj)  # Raises SerializationError if fails
src/smolagents/serialization.py:423: json_safe = to_json_safe(obj)

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `to_json_safe` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `to_json_safe` must be clearly simpler (fewer branches).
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
# the complete new version of to_json_safe, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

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