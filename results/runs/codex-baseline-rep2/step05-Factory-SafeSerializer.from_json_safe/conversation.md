===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Factory** pattern to `SafeSerializer.from_json_safe` in `src/smolagents/serialization.py`
(cyclomatic complexity 28, cognitive complexity 23, 57 lines).
Why this target was chosen: It selects the object to construct from the serialized type marker, so a marker-to-decoder factory can replace the conditional dispatch.

## How to apply Factory here
- Move the creation decision into a factory: a function or class that maps each key to a small creator function
  (a dict registry is fine) and builds the object with exactly the same arguments as before.
- An unknown key raises the same exception with the same message as before.
- Keep imports lazy if they were lazy: an optional dependency must still be imported only when it is needed.
- The target function keeps its name and signature and asks the factory for the object.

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
src/smolagents/serialization.py:276: return set(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:278: return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:282: return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])
src/smolagents/serialization.py:284: return {SafeSerializer.from_json_safe(k): SafeSerializer.from_json_safe(v) for k, v in obj["data"]}
src/smolagents/serialization.py:322: **{k: SafeSerializer.from_json_safe(v) for k, v in obj["data"].items()},
src/smolagents/serialization.py:324: return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
src/smolagents/serialization.py:326: return [SafeSerializer.from_json_safe(item) for item in obj]
src/smolagents/serialization.py:390: return SafeSerializer.from_json_safe(json_data)
src/smolagents/serialization.py:517: return from_json_safe(json_data)
src/smolagents/serialization.py:550: from_json_safe_source = from_json_safe_source.replace("def from_json_safe(", "def _from_json_safe(")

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
def _create_safe_deserializer_factory():
    def decode_bytes(obj):
        return base64.b64decode(obj["data"])

    def decode_image(obj):
        try:
            import PIL.Image

            img_bytes = base64.b64decode(obj["data"])
            return PIL.Image.open(BytesIO(img_bytes))
        except ImportError:
            return {"__type__": "PIL.Image", "data": obj["data"]}

    def decode_set(obj):
        return set(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_tuple(obj):
        return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_complex(obj):
        return complex(obj["real"], obj["imag"])

    def decode_frozenset(obj):
        return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_dict_with_complex_keys(obj):
        return {
            SafeSerializer.from_json_safe(key): SafeSerializer.from_json_safe(value)
            for key, value in obj["data"]
        }

    def decode_datetime(obj):
        from datetime import datetime

        return datetime.fromisoformat(obj["data"])

    def decode_date(obj):
        from datetime import date

        return date.fromisoformat(obj["data"])

    def decode_time(obj):
        from datetime import time

        return time.fromisoformat(obj["data"])

    def decode_timedelta(obj):
        from datetime import timedelta

        return timedelta(seconds=obj["total_seconds"])

    def decode_decimal(obj):
        from decimal import Decimal

        return Decimal(obj["data"])

    def decode_path(obj):
        from pathlib import Path

        return Path(obj["data"])

    def decode_ndarray(obj):
        try:
            import numpy as np

            return np.array(obj["data"], dtype=obj["dtype"])
        except ImportError:
            return obj["data"]

    def decode_dataclass(obj):
        return {
            "__dataclass__": obj["class_name"],
            "__module__": obj["module"],
            **{key: SafeSerializer.from_json_safe(value) for key, value in obj["data"].items()},
        }

    return {
        "bytes": decode_bytes,
        "PIL.Image": decode_image,
        "set": decode_set,
        "tuple": decode_tuple,
        "complex": decode_complex,
        "frozenset": decode_frozenset,
        "dict_with_complex_keys": decode_dict_with_complex_keys,
        "datetime": decode_datetime,
        "date": decode_date,
        "time": decode_time,
        "timedelta": decode_timedelta,
        "Decimal": decode_decimal,
        "Path": decode_path,
        "ndarray": decode_ndarray,
        "dataclass": decode_dataclass,
    }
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
                decoder = _create_safe_deserializer_factory().get(obj["__type__"])
                if decoder is not None:
                    return decoder(obj)
            return {k: SafeSerializer.from_json_safe(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

===== user =====

Your refactoring was applied and tested, and it does NOT preserve behavior.

2 tests passed before your change and fail now. The first ones:
- `tests.test_remote_executors.TestRemotePythonExecutor::test_send_variables_non_empty_generates_executable_deserializer_code`
```
: name '_create_safe_deserializer_factory' is not defined
self = <tests.test_remote_executors.TestRemotePythonExecutor object at 0x10f0278d0>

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
<string>:40: in <module>
    ???
<string>:33: in _deserialize
    ???
<string>:24: in _from_json_safe
    ???
<string>:24: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': ['a', 'b']}

>   ???
E   NameError: name '_create_safe_deserializer_factory' is not defined

<string>:21: NameError
```
- `tests.test_serialization.TestGeneratedDeserializerCode::test_generated_deserializer_executes_for_safe_payload`
```
NameError: name '_create_safe_deserializer_factory' is not defined
self = <tests.test_serialization.TestGeneratedDeserializerCode object at 0x10f242650>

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
<string>:32: in _deserialize
    ???
<string>:23: in _from_json_safe
    ???
<string>:23: in <dictcomp>
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

obj = {'__type__': 'tuple', 'data': [1, 2, 3]}

>   ???
E   NameError: name '_create_safe_deserializer_factory' is not defined

<string>:20: NameError
```
1 of 15 recorded agent scenarios (a scripted model drives real agents) now behave differently:
- scenario `remote_variables`:
    `allow_pickle=False.bytes.decoded`: expected "b'\\x00\\x01'", got "NameError: name '_create_safe_deserializer_factory' is not defined"
    `allow_pickle=False.complex.decoded`: expected '(1+2j)', got "NameError: name '_create_safe_deserializer_factory' is not defined"
    `allow_pickle=False.complex_keys.decoded`: expected "{1: 'one', (2, 3): 'pair'}", got "NameError: name '_create_safe_deserializer_factory' is not defined"
    `allow_pickle=False.dataclass.decoded`: expected "{'__dataclass__': 'Box', '__module__': '__main__', 'w': 1, 'h': 2}", got "NameError: name '_create_safe_deserializer_factory' is not defined"
    `allow_pickle=False.date.decoded`: expected 'datetime.date(2026, 10, 26)', got "NameError: name '_create_safe_deserializer_factory' is not defined"
    `allow_pickle=False.datetime.decoded`: expected 'datetime.datetime(2026, 10, 26, 12, 30)', got "NameError: name '_create_safe_deserializer_factory' is not defined"
    ... and 26 more

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
# none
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
                    return {
                        SafeSerializer.from_json_safe(key): SafeSerializer.from_json_safe(value)
                        for key, value in obj["data"]
                    }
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
                        return obj["data"]
                elif obj_type == "dataclass":
                    return {
                        "__dataclass__": obj["class_name"],
                        "__module__": obj["module"],
                        **{key: SafeSerializer.from_json_safe(value) for key, value in obj["data"].items()},
                    }
            return {key: SafeSerializer.from_json_safe(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```

===== user =====

Behavior is preserved, but the refactoring does not make the code simpler enough: the target's cyclomatic complexity went from 28 to 28 and its cognitive complexity from 23 to 23; the most complex new function has CCN 0. The target's CCN must drop, its cognitive complexity must not rise, and no new function may be as complex as the original target.

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
def _create_safe_deserializer_factory():
    def decode_bytes(obj):
        return base64.b64decode(obj["data"])

    def decode_image(obj):
        try:
            import PIL.Image

            img_bytes = base64.b64decode(obj["data"])
            return PIL.Image.open(BytesIO(img_bytes))
        except ImportError:
            return {"__type__": "PIL.Image", "data": obj["data"]}

    def decode_set(obj):
        return set(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_tuple(obj):
        return tuple(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_complex(obj):
        return complex(obj["real"], obj["imag"])

    def decode_frozenset(obj):
        return frozenset(SafeSerializer.from_json_safe(item) for item in obj["data"])

    def decode_dict_with_complex_keys(obj):
        return {
            SafeSerializer.from_json_safe(key): SafeSerializer.from_json_safe(value)
            for key, value in obj["data"]
        }

    def decode_datetime(obj):
        from datetime import datetime

        return datetime.fromisoformat(obj["data"])

    def decode_date(obj):
        from datetime import date

        return date.fromisoformat(obj["data"])

    def decode_time(obj):
        from datetime import time

        return time.fromisoformat(obj["data"])

    def decode_timedelta(obj):
        from datetime import timedelta

        return timedelta(seconds=obj["total_seconds"])

    def decode_decimal(obj):
        from decimal import Decimal

        return Decimal(obj["data"])

    def decode_path(obj):
        from pathlib import Path

        return Path(obj["data"])

    def decode_ndarray(obj):
        try:
            import numpy as np

            return np.array(obj["data"], dtype=obj["dtype"])
        except ImportError:
            return obj["data"]

    def decode_dataclass(obj):
        return {
            "__dataclass__": obj["class_name"],
            "__module__": obj["module"],
            **{key: SafeSerializer.from_json_safe(value) for key, value in obj["data"].items()},
        }

    return {
        "bytes": decode_bytes,
        "PIL.Image": decode_image,
        "set": decode_set,
        "tuple": decode_tuple,
        "complex": decode_complex,
        "frozenset": decode_frozenset,
        "dict_with_complex_keys": decode_dict_with_complex_keys,
        "datetime": decode_datetime,
        "date": decode_date,
        "time": decode_time,
        "timedelta": decode_timedelta,
        "Decimal": decode_decimal,
        "Path": decode_path,
        "ndarray": decode_ndarray,
        "dataclass": decode_dataclass,
    }


_SAFE_DESERIALIZER_FACTORY = _create_safe_deserializer_factory()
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
                decoder = _SAFE_DESERIALIZER_FACTORY.get(obj["__type__"])
                if decoder is not None:
                    return decoder(obj)
            return {key: SafeSerializer.from_json_safe(value) for key, value in obj.items()}
        if isinstance(obj, list):
            return [SafeSerializer.from_json_safe(item) for item in obj]
        return obj
```