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
