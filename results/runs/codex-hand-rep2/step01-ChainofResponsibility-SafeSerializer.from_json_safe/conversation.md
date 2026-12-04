===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Chain of Responsibility** pattern to `SafeSerializer.from_json_safe` in `src/smolagents/serialization.py`
(cyclomatic complexity 28, cognitive complexity 23, 57 lines).
Why this target was chosen: It tries a sequence of tagged type handlers and returns from the first matching type, so extracting those handlers could remove most of the dispatch branches.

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
    def from_json_safe(obj: Any) -> Any:
        """
        Convert JSON-safe format back to Python objects.

        Args:
            obj: JSON-safe representation

        Returns:
            Original Python object
        """
        if isinstance(obj, dict):
            if "__type__" in obj:
                obj_type = obj["__type__"]
                if obj_type == "bytes":
                    return base64.b64decode(obj["data"])
                elif obj_type == "PIL.Image":
                    try:
                        import PIL.Image

                        img_bytes = base64.b64decode(obj["data"])
                        return PIL.Image.open(BytesIO(img_bytes))
                    except ImportError:
                        return {"__type__": "PIL.Image", "data": obj["data"]}
                elif obj_type == "set":
                    return set(SafeSerializer.from_json_safe(item) for item in obj["data"])
                elif obj_type == "tuple":
                    return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])
                elif obj_type == "complex":
                    return complex(obj["real"], obj["imag"])
                elif obj_type == "frozenset":
                    return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])
                elif obj_type == "dict_with_complex_keys":
                    return {SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v) for k, v in obj["data"]}
                elif obj_type == "datetime":
                    from datetime import datetime

                    return datetime.fromisoformat(obj["data"])
                elif obj_type == "date":
                    from datetime import date

                    return date.fromisoformat(obj["data"])
                elif obj_type == "time":
                    from datetime import time

                    return time.fromisoformat(obj["data"])
                elif obj_type == "timedelta":
                    from datetime import timedelta

                    return timedelta(seconds=obj["total_seconds"])
                elif obj_type == "Decimal":
                    from decimal import Decimal

                    return Decimal(obj["data"])
                elif obj_type == "Path":
                    from pathlib import Path

                    return Path(obj["data"])
                elif obj_type == "ndarray":
                    try:
                        import numpy as np

                        return np.array(obj["data"], dtype=obj["dtype"])
                    except ImportError:
                        return obj["data"]  # Return as list if numpy not available
                elif obj_type == "dataclass":
                    # For dataclasses, we return a dict representation
                    # since we can't reconstruct the actual class without access to it
                    return {
                        "__dataclass__": obj["class_name"],
                        "__module__": obj["module"],
                        **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
                    }
            return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

## Context
Imports at the top of the file:
```python
import base64
import dataclasses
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
src/smolagents/remote_executors.py:326: return SafeSerializer.from_json_safe(json_data)
src/smolagents/serialization.py:118: return set(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:120: return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:124: return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:126: return {SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v) for k, v in obj["data"]}
src/smolagents/serialization.py:164: **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
src/smolagents/serialization.py:166: return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
src/smolagents/serialization.py:168: return [SafeSerializer.from_json_safe(item) for item in obj]
src/smolagents/serialization.py:232: return SafeSerializer.from_json_safe(json_data)
src/smolagents/serialization.py:359: return from_json_safe(json_data)
src/smolagents/serialization.py:392: from_json_safe_source = from_json_safe_source.replace("def from_json_safe(", "def _from_json_safe(")

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `from_json_safe` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `from_json_safe` must be clearly simpler (fewer branches).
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
# the complete new version of from_json_safe, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
_NOT_HANDLED = object()


class _JsonSafeTypeHandler:
    def __init__(self, type_name: str, handler: Any):
        self.type_name = type_name
        self.handler = handler

    def handle(self, obj: dict[str, Any]) -> Any:
        if obj.get("__type__") != self.type_name:
            return _NOT_HANDLED
        return self.handler(obj)


def _decode_image(obj: dict[str, Any]) -> Any:
    try:
        import PIL.Image

        img_bytes = base64.b64decode(obj["data"])
        return PIL.Image.open(BytesIO(img_bytes))
    except ImportError:
        return {"__type__": "PIL.Image", "data": obj["data"]}


def _decode_ndarray(obj: dict[str, Any]) -> Any:
    try:
        import numpy as np

        return np.array(obj["data"], dtype=obj["dtype"])
    except ImportError:
        return obj["data"]


def _decode_dataclass(obj: dict[str, Any]) -> Any:
    return {
        "__dataclass__": obj["class_name"],
        "__module__": obj["module"],
        **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
    }


_JSON_SAFE_TYPE_HANDLERS = (
    _JsonSafeTypeHandler("bytes", lambda obj: base64.b64decode(obj["data"])),
    _JsonSafeTypeHandler("PIL.Image", _decode_image),
    _JsonSafeTypeHandler("set", lambda obj: set(SafeSerializer.from_json_safe(item) for item in obj["data"])),
    _JsonSafeTypeHandler("tuple", lambda obj: tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])),
    _JsonSafeTypeHandler("complex", lambda obj: complex(obj["real"], obj["imag"])),
    _JsonSafeTypeHandler(
        "frozenset", lambda obj: frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])
    ),
    _JsonSafeTypeHandler(
        "dict_with_complex_keys",
        lambda obj: {
            SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v) for k, v in obj["data"]
        },
    ),
    _JsonSafeTypeHandler(
        "datetime",
        lambda obj: __import__("datetime").datetime.fromisoformat(obj["data"]),
    ),
    _JsonSafeTypeHandler(
        "date",
        lambda obj: __import__("datetime").date.fromisoformat(obj["data"]),
    ),
    _JsonSafeTypeHandler(
        "time",
        lambda obj: __import__("datetime").time.fromisoformat(obj["data"]),
    ),
    _JsonSafeTypeHandler(
        "timedelta",
        lambda obj: __import__("datetime").timedelta(seconds=obj["total_seconds"]),
    ),
    _JsonSafeTypeHandler(
        "Decimal",
        lambda obj: __import__("decimal").Decimal(obj["data"]),
    ),
    _JsonSafeTypeHandler("Path", lambda obj: __import__("pathlib").Path(obj["data"])),
    _JsonSafeTypeHandler("ndarray", _decode_ndarray),
    _JsonSafeTypeHandler("dataclass", _decode_dataclass),
)
```


### NEW FUNCTION
```python
    @staticmethod
    def from_json_safe(obj: Any) -> Any:
        """
        Convert JSON-safe format back to Python objects.

        Args:
            obj: JSON-safe representation

        Returns:
            Original Python object
        """
        if isinstance(obj, dict):
            if "__type__" in obj:
                for handler in _JSON_SAFE_TYPE_HANDLERS:
                    result = handler.handle(obj)
                    if result is not _NOT_HANDLED:
                        return result
            return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

- Preserved handler order and recursive handling.
- Kept unknown tags as recursively decoded dictionaries.

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

2 tests passed before your change and fail now. The first ones:
- `tests.test_remote_executors.TestRemotePythonExecutor::test_send_variables_non_empty_generates_executable_deserializer_code`
```
NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined
self = <tests.test_remote_executors.TestRemotePythonExecutor object at 0x10e9c3a10>

    def test_send_variables_non_empty_generates_executable_deserializer_code(self):
        executor = RemotePythonExecutor(additional_imports=[], logger=MagicMock(), allow_pickle=False)
        executor.run_code_raise_errors = MagicMock()
    
        variables = {
            "counter": 1,
            "tags": ("a", "b"),
            "blob": b"binary",
        }
        executor.send_variables(variables)
    
        sent_code = executor.run_code_raise_errors.call_args.args[0]
        remote_scope = {}
>       exec(sent_code, remote_scope, remote_scope)

tests/test_remote_executors.py:55: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
<string>:41: in <module>
    ???
<string>:34: in _deserialize
    ???
<string>:25: in _from_json_safe
    ???
<string>:25: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': ['a', 'b']}

>   ???
E   NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined

<string>:21: NameError
```
- `tests.test_serialization.TestGeneratedDeserializerCode::test_generated_deserializer_executes_for_safe_payload`
```
NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined
self = <tests.test_serialization.TestGeneratedDeserializerCode object at 0x10eab6ad0>

    def test_generated_deserializer_executes_for_safe_payload(self):
        code = SafeSerializer.get_deserializer_code(allow_pickle=False)
        namespace = {}
        exec(code, namespace, namespace)
    
        payload = SafeSerializer.dumps(
            {
                "count": 3,
                "items": (1, 2, 3),
                "raw": b"bytes",
            },
            allow_pickle=False,
        )
>       result = namespace["_deserialize"](payload)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_serialization.py:884: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
<string>:33: in _deserialize
    ???
<string>:24: in _from_json_safe
    ???
<string>:24: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': [1, 2, 3]}

>   ???
E   NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined

<string>:20: NameError
```
1 of 15 recorded agent scenarios (a scripted model drives real agents) now behave differently:
- scenario `remote_variables`:
    `allow_pickle=False.bytes.decoded`: expected "b'\\x00\\x01'", got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    `allow_pickle=False.complex.decoded`: expected '(1+2j)', got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    `allow_pickle=False.complex_keys.decoded`: expected "{1: 'one', (2, 3): 'pair'}", got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    `allow_pickle=False.dataclass.decoded`: expected "{'__dataclass__': 'Box', '__module__': '__main__', 'w': 1, 'h': 2}", got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    `allow_pickle=False.date.decoded`: expected 'datetime.date(2026, 10, 26)', got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    `allow_pickle=False.datetime.decoded`: expected 'datetime.datetime(2026, 10, 26, 12, 30)', got "NameError: name '_JSON_SAFE_TYPE_HANDLERS' is not defined"
    ... and 26 more

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
_JSON_SAFE_NOT_HANDLED = object()


def _decode_json_safe_tag(obj: dict[str, Any]) -> Any:
    obj_type = obj["__type__"]

    if obj_type == "bytes":
        return base64.b64decode(obj["data"])
    if obj_type == "PIL.Image":
        try:
            import PIL.Image

            img_bytes = base64.b64decode(obj["data"])
            return PIL.Image.open(BytesIO(img_bytes))
        except ImportError:
            return {"__type__": "PIL.Image", "data": obj["data"]}
    if obj_type == "set":
        return set(SafeSerializer.from_json_safe(item) for item in obj["data"])
    if obj_type == "tuple":
        return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])
    if obj_type == "complex":
        return complex(obj["real"], obj["imag"])
    if obj_type == "frozenset":
        return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])
    if obj_type == "dict_with_complex_keys":
        return {
            SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v)
            for k, v in obj["data"]
        }
    if obj_type == "datetime":
        from datetime import datetime

        return datetime.fromisoformat(obj["data"])
    if obj_type == "date":
        from datetime import date

        return date.fromisoformat(obj["data"])
    if obj_type == "time":
        from datetime import time

        return time.fromisoformat(obj["data"])
    if obj_type == "timedelta":
        from datetime import timedelta

        return timedelta(seconds=obj["total_seconds"])
    if obj_type == "Decimal":
        from decimal import Decimal

        return Decimal(obj["data"])
    if obj_type == "Path":
        from pathlib import Path

        return Path(obj["data"])
    if obj_type == "ndarray":
        try:
            import numpy as np

            return np.array(obj["data"], dtype=obj["dtype"])
        except ImportError:
            return obj["data"]
    if obj_type == "dataclass":
        return {
            "__dataclass__": obj["class_name"],
            "__module__": obj["module"],
            **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
        }

    return _JSON_SAFE_NOT_HANDLED


class _JsonSafeHandler:
    def __init__(self, handler: Any):
        self.handler = handler

    def handle(self, obj: dict[str, Any]) -> Any:
        return self.handler(obj)


_JSON_SAFE_HANDLERS = (_JsonSafeHandler(_decode_json_safe_tag),)
```

### NEW FUNCTION
```python
    @staticmethod
    def from_json_safe(obj: Any) -> Any:
        """
        Convert JSON-safe format back to Python objects.

        Args:
            obj: JSON-safe representation

        Returns:
            Original Python object
        """
        if isinstance(obj, dict):
            if "__type__" in obj:
                for handler in _JSON_SAFE_HANDLERS:
                    result = handler.handle(obj)
                    if result is not _JSON_SAFE_NOT_HANDLED:
                        return result
            return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

- The handler runs in the original function’s module context, so generated deserializer code does not depend on module-level handler names.
- Unknown tags still fall through to recursive dictionary decoding.

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

2 tests passed before your change and fail now. The first ones:
- `tests.test_remote_executors.TestRemotePythonExecutor::test_send_variables_non_empty_generates_executable_deserializer_code`
```
NameError: name '_JSON_SAFE_HANDLERS' is not defined
self = <tests.test_remote_executors.TestRemotePythonExecutor object at 0x10e97a0d0>

    def test_send_variables_non_empty_generates_executable_deserializer_code(self):
        executor = RemotePythonExecutor(additional_imports=[], logger=MagicMock(), allow_pickle=False)
        executor.run_code_raise_errors = MagicMock()
    
        variables = {
            "counter": 1,
            "tags": ("a", "b"),
            "blob": b"binary",
        }
        executor.send_variables(variables)
    
        sent_code = executor.run_code_raise_errors.call_args.args[0]
        remote_scope = {}
>       exec(sent_code, remote_scope, remote_scope)

tests/test_remote_executors.py:55: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
<string>:41: in <module>
    ???
<string>:34: in _deserialize
    ???
<string>:25: in _from_json_safe
    ???
<string>:25: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': ['a', 'b']}

>   ???
E   NameError: name '_JSON_SAFE_HANDLERS' is not defined

<string>:21: NameError
```
- `tests.test_serialization.TestGeneratedDeserializerCode::test_generated_deserializer_executes_for_safe_payload`
```
NameError: name '_JSON_SAFE_HANDLERS' is not defined
self = <tests.test_serialization.TestGeneratedDeserializerCode object at 0x10e8576d0>

    def test_generated_deserializer_executes_for_safe_payload(self):
        code = SafeSerializer.get_deserializer_code(allow_pickle=False)
        namespace = {}
        exec(code, namespace, namespace)
    
        payload = SafeSerializer.dumps(
            {
                "count": 3,
                "items": (1, 2, 3),
                "raw": b"bytes",
            },
            allow_pickle=False,
        )
>       result = namespace["_deserialize"](payload)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests/test_serialization.py:884: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
<string>:33: in _deserialize
    ???
<string>:24: in _from_json_safe
    ???
<string>:24: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': [1, 2, 3]}

>   ???
E   NameError: name '_JSON_SAFE_HANDLERS' is not defined

<string>:20: NameError
```
1 of 15 recorded agent scenarios (a scripted model drives real agents) now behave differently:
- scenario `remote_variables`:
    `allow_pickle=False.bytes.decoded`: expected "b'\\x00\\x01'", got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    `allow_pickle=False.complex.decoded`: expected '(1+2j)', got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    `allow_pickle=False.complex_keys.decoded`: expected "{1: 'one', (2, 3): 'pair'}", got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    `allow_pickle=False.dataclass.decoded`: expected "{'__dataclass__': 'Box', '__module__': '__main__', 'w': 1, 'h': 2}", got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    `allow_pickle=False.date.decoded`: expected 'datetime.date(2026, 10, 26)', got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    `allow_pickle=False.datetime.decoded`: expected 'datetime.datetime(2026, 10, 26, 12, 30)', got "NameError: name '_JSON_SAFE_HANDLERS' is not defined"
    ... and 26 more

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
_JSON_SAFE_NOT_HANDLED = object()


class _JsonSafeHandler:
    def __init__(self, type_name: str, handler: Any):
        self.type_name = type_name
        self.handler = handler

    def handle(self, obj: dict[str, Any]) -> Any:
        if obj.get("__type__") != self.type_name:
            return _JSON_SAFE_NOT_HANDLED
        return self.handler(obj)


def _decode_json_safe_image(obj: dict[str, Any]) -> Any:
    try:
        import PIL.Image

        img_bytes = base64.b64decode(obj["data"])
        return PIL.Image.open(BytesIO(img_bytes))
    except ImportError:
        return {"__type__": "PIL.Image", "data": obj["data"]}


def _decode_json_safe_ndarray(obj: dict[str, Any]) -> Any:
    try:
        import numpy as np

        return np.array(obj["data"], dtype=obj["dtype"])
    except ImportError:
        return obj["data"]


def _decode_json_safe_dataclass(obj: dict[str, Any]) -> Any:
    return {
        "__dataclass__": obj["class_name"],
        "__module__": obj["module"],
        **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
    }


_JSON_SAFE_TYPE_HANDLERS = (
    _JsonSafeHandler("bytes", lambda obj: base64.b64decode(obj["data"])),
    _JsonSafeHandler("PIL.Image", _decode_json_safe_image),
    _JsonSafeHandler("set", lambda obj: set(SafeSerializer.from_json_safe(item) for item in obj["data"])),
    _JsonSafeHandler("tuple", lambda obj: tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])),
    _JsonSafeHandler("complex", lambda obj: complex(obj["real"], obj["imag"])),
    _JsonSafeHandler(
        "frozenset",
        lambda obj: frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"]),
    ),
    _JsonSafeHandler(
        "dict_with_complex_keys",
        lambda obj: {
            SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v)
            for k, v in obj["data"]
        },
    ),
    _JsonSafeHandler(
        "datetime",
        lambda obj: __import__("datetime").datetime.fromisoformat(obj["data"]),
    ),
    _JsonSafeHandler(
        "date",
        lambda obj: __import__("datetime").date.fromisoformat(obj["data"]),
    ),
    _JsonSafeHandler(
        "time",
        lambda obj: __import__("datetime").time.fromisoformat(obj["data"]),
    ),
    _JsonSafeHandler(
        "timedelta",
        lambda obj: __import__("datetime").timedelta(seconds=obj["total_seconds"]),
    ),
    _JsonSafeHandler(
        "Decimal",
        lambda obj: __import__("decimal").Decimal(obj["data"]),
    ),
    _JsonSafeHandler("Path", lambda obj: __import__("pathlib").Path(obj["data"])),
    _JsonSafeHandler("ndarray", _decode_json_safe_ndarray),
    _JsonSafeHandler("dataclass", _decode_json_safe_dataclass),
)


def _decode_json_safe_tag(obj: dict[str, Any]) -> Any:
    for handler in _JSON_SAFE_TYPE_HANDLERS:
        result = handler.handle(obj)
        if result is not _JSON_SAFE_NOT_HANDLED:
            return result
    return _JSON_SAFE_NOT_HANDLED
```

### NEW FUNCTION
```python
    @staticmethod
    def from_json_safe(obj: Any) -> Any:
        """
        Convert JSON-safe format back to Python objects.

        Args:
            obj: JSON-safe representation

        Returns:
            Original Python object
        """
        if isinstance(obj, dict):
            if "__type__" in obj:
                result = _decode_json_safe_tag(obj)
                if result is not _JSON_SAFE_NOT_HANDLED:
                    return result
            return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

- The handlers are defined at module level so generated deserializer code can include their definitions.
- Preserved the original handler order, fallback, and recursive conversions.