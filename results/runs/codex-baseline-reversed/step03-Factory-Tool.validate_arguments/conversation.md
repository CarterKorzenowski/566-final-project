===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Factory** pattern to `Tool.validate_arguments` in `src/smolagents/tools.py`
(cyclomatic complexity 25, cognitive complexity 32, 70 lines).
Why this target was chosen: It selects the accepted input type representation from configuration values and derives normalized input types, which could be delegated to type-specific constructors.

## How to apply Factory here
- Move the creation decision into a factory: a function or class that maps each key to a small creator function
  (a dict registry is fine) and builds the object with exactly the same arguments as before.
- An unknown key raises the same exception with the same message as before.
- Keep imports lazy if they were lazy: an optional dependency must still be imported only when it is needed.
- The target function keeps its name and signature and asks the factory for the object.

## The function to refactor
```python
    def validate_arguments(self):
        required_attributes = {
            "description": str,
            "name": str,
            "inputs": dict,
            "output_type": str,
        }
        # Validate class attributes
        for attr, expected_type in required_attributes.items():
            attr_value = getattr(self, attr, None)
            if attr_value is None:
                raise TypeError(f"You must set an attribute {attr}.")
            if not isinstance(attr_value, expected_type):
                raise TypeError(
                    f"Attribute {attr} should have type {expected_type.__name__}, got {type(attr_value)} instead."
                )

        # Validate optional output_schema attribute
        output_schema = getattr(self, "output_schema", None)
        if output_schema is not None and not isinstance(output_schema, dict):
            raise TypeError(f"Attribute output_schema should have type dict, got {type(output_schema)} instead.")

        # - Validate name
        if not is_valid_name(self.name):
            raise Exception(
                f"Invalid Tool name '{self.name}': must be a valid Python identifier and not a reserved keyword"
            )
        # Validate inputs
        for input_name, input_content in self.inputs.items():
            assert isinstance(input_content, dict), f"Input '{input_name}' should be a dictionary."
            assert "type" in input_content and "description" in input_content, (
                f"Input '{input_name}' should have keys 'type' and 'description', has only {list(input_content.keys())}."
            )
            # Get input_types as a list, whether from a string or list
            if isinstance(input_content["type"], str):
                input_types = [input_content["type"]]
            elif isinstance(input_content["type"], list):
                input_types = input_content["type"]
                # Check if all elements are strings
                if not all(isinstance(t, str) for t in input_types):
                    raise TypeError(
                        f"Input '{input_name}': when type is a list, all elements must be strings, got {input_content['type']}"
                    )
            else:
                raise TypeError(
                    f"Input '{input_name}': type must be a string or list of strings, got {type(input_content['type']).__name__}"
                )
            # Check all types are authorized
            invalid_types = [t for t in input_types if t not in AUTHORIZED_TYPES]
            if invalid_types:
                raise ValueError(f"Input '{input_name}': types {invalid_types} must be one of {AUTHORIZED_TYPES}")
        # Validate output type
        assert getattr(self, "output_type", None) in AUTHORIZED_TYPES

        # Validate forward function signature, except for Tools that use a "generic" signature (PipelineTool, SpaceToolWrapper, LangChainToolWrapper)
        if not (
            hasattr(self, "skip_forward_signature_validation")
            and getattr(self, "skip_forward_signature_validation") is True
        ):
            signature = inspect.signature(self.forward)
            actual_keys = set(key for key in signature.parameters.keys() if key != "self")
            expected_keys = set(self.inputs.keys())
            if actual_keys != expected_keys:
                raise Exception(
                    f"In tool '{self.name}', 'forward' method parameters were {actual_keys}, but expected {expected_keys}. "
                    f"It should take 'self' as its first argument, then its next arguments should match the keys of tool attribute 'inputs'."
                )

            json_schema = _convert_type_hints_to_json_schema(self.forward, error_on_missing_type_hints=False)[
                "properties"
            ]  # This function will not raise an error on missing docstrings, contrary to get_json_schema
            for key, value in self.inputs.items():
                assert key in json_schema, (
                    f"Input '{key}' should be present in function signature, found only {json_schema.keys()}"
                )
                if "nullable" in value:
                    assert "nullable" in json_schema[key], (
                        f"Nullable argument '{key}' in inputs should have key 'nullable' set to True in function signature."
                    )
                if key in json_schema and "nullable" in json_schema[key]:
                    assert "nullable" in value, (
                        f"Nullable argument '{key}' in function signature should have key 'nullable' set to True in inputs."
                    )
```

## Context
Imports at the top of the file:
```python
from __future__ import annotations
import ast
import inspect
import json
import logging
import os
import sys
import tempfile
import textwrap
import types
import warnings
from abc import ABC, abstractmethod
from collections.abc import Callable
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from typing import TYPE_CHECKING, Any
from huggingface_hub import (
    CommitOperationAdd,
    create_commit,
    create_repo,
    get_collection,
    hf_hub_download,
    metadata_update,
)
from ._function_type_hints_utils import (
    TypeHintParsingException,
    _convert_type_hints_to_json_schema,
    _get_json_schema_type,
    get_imports,
    get_json_schema,
)
from .agent_types import AgentAudio, AgentImage, handle_agent_input_types, handle_agent_output_types
from .tool_validation import MethodChecker, validate_tool_attributes
from .utils import (
    BASE_BUILTIN_MODULES,
    _is_package_available,
    get_source,
    instance_to_source,
    is_valid_name,
)
```

The function is a method of this class:
```python
class Tool(BaseTool):
    # methods: __init__, __init_subclass__, validate_arguments, forward, __call__, setup, to_code_prompt, to_tool_calling_prompt, to_dict, from_dict, save, _write_file, push_to_hub, _initialize_hub_repo, _prepare_hub_files, _get_tool_code, _get_gradio_app_code, _get_requirements, from_hub, from_code, from_space, from_gradio, from_langchain
```

Where it is called (keep these calls working):
src/smolagents/tools.py:76: self.validate_arguments()

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `validate_arguments` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `validate_arguments` must be clearly simpler (fewer branches).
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
# the complete new version of validate_arguments, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
def _create_input_types_from_string(input_type):
    return [input_type]


def _create_input_types_from_list(input_type):
    if not all(isinstance(item, str) for item in input_type):
        raise TypeError(
            f"Input '{input_name}': when type is a list, all elements must be strings, got {input_type}"
        )
    return input_type


def _get_input_types(input_name, input_type):
    creators = {
        str: lambda value: [value],
        list: lambda value: _create_input_types_from_list(value),
    }
    creator = creators.get(type(input_type))
    if creator is None:
        raise TypeError(
            f"Input '{input_name}': type must be a string or list of strings, got {type(input_type).__name__}"
        )
    return creator(input_type)
```

### NEW FUNCTION
```python
def validate_arguments(self):
    required_attributes = {
        "description": str,
        "name": str,
        "inputs": dict,
        "output_type": str,
    }
    for attr, expected_type in required_attributes.items():
        attr_value = getattr(self, attr, None)
        if attr_value is None:
            raise TypeError(f"You must set an attribute {attr}.")
        if not isinstance(attr_value, expected_type):
            raise TypeError(
                f"Attribute {attr} should have type {expected_type.__name__}, got {type(attr_value)} instead."
            )

    output_schema = getattr(self, "output_schema", None)
    if output_schema is not None and not isinstance(output_schema, dict):
        raise TypeError(f"Attribute output_schema should have type dict, got {type(output_schema)} instead.")

    if not is_valid_name(self.name):
        raise Exception(
            f"Invalid Tool name '{self.name}': must be a valid Python identifier and not a reserved keyword"
        )

    for input_name, input_content in self.inputs.items():
        assert isinstance(input_content, dict), f"Input '{input_name}' should be a dictionary."
        assert "type" in input_content and "description" in input_content, (
            f"Input '{input_name}' should have keys 'type' and 'description', has only {list(input_content.keys())}."
        )
        input_types = _get_input_types(input_name, input_content["type"])
        invalid_types = [item for item in input_types if item not in AUTHORIZED_TYPES]
        if invalid_types:
            raise ValueError(f"Input '{input_name}': types {invalid_types} must be one of {AUTHORIZED_TYPES}")

    assert getattr(self, "output_type", None) in AUTHORIZED_TYPES

    if not (
        hasattr(self, "skip_forward_signature_validation")
        and getattr(self, "skip_forward_signature_validation") is True
    ):
        signature = inspect.signature(self.forward)
        actual_keys = set(key for key in signature.parameters.keys() if key != "self")
        expected_keys = set(self.inputs.keys())
        if actual_keys != expected_keys:
            raise Exception(
                f"In tool '{self.name}', 'forward' method parameters were {actual_keys}, but expected {expected_keys}. "
                f"It should take 'self' as its first argument, then its next arguments should match the keys of tool attribute 'inputs'."
            )

        json_schema = _convert_type_hints_to_json_schema(self.forward, error_on_missing_type_hints=False)["properties"]
        for key, value in self.inputs.items():
            assert key in json_schema, (
                f"Input '{key}' should be present in function signature, found only {json_schema.keys()}"
            )
            if "nullable" in value:
                assert "nullable" in json_schema[key], (
                    f"Nullable argument '{key}' in inputs should have key 'nullable' set to True in function signature."
                )
            if key in json_schema and "nullable" in json_schema[key]:
                assert "nullable" in value, (
                    f"Nullable argument '{key}' in function signature should have key 'nullable' set to True in inputs."
                )
```

- The helper centralizes string/list type normalization and preserves the original error messages.
- Input-type dispatch uses a creator registry; remaining validation order is unchanged.

===== user =====

The new code uses names that are not defined (or redefines names):
src/smolagents/tools.py:113:23: F821 Undefined name `input_name`

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
def _create_input_types_from_string(input_type):
    return [input_type]


def _create_input_types_from_list(input_name, input_type):
    if not all(isinstance(item, str) for item in input_type):
        raise TypeError(
            f"Input '{input_name}': when type is a list, all elements must be strings, got {input_type}"
        )
    return input_type


def _get_input_types(input_name, input_type):
    creators = {
        str: lambda value: _create_input_types_from_string(value),
        list: lambda value: _create_input_types_from_list(input_name, value),
    }
    creator = creators.get(type(input_type))
    if creator is None:
        raise TypeError(
            f"Input '{input_name}': type must be a string or list of strings, got {type(input_type).__name__}"
        )
    return creator(input_type)
```

### NEW FUNCTION
```python
def validate_arguments(self):
    required_attributes = {
        "description": str,
        "name": str,
        "inputs": dict,
        "output_type": str,
    }
    for attr, expected_type in required_attributes.items():
        attr_value = getattr(self, attr, None)
        if attr_value is None:
            raise TypeError(f"You must set an attribute {attr}.")
        if not isinstance(attr_value, expected_type):
            raise TypeError(
                f"Attribute {attr} should have type {expected_type.__name__}, got {type(attr_value)} instead."
            )

    output_schema = getattr(self, "output_schema", None)
    if output_schema is not None and not isinstance(output_schema, dict):
        raise TypeError(f"Attribute output_schema should have type dict, got {type(output_schema)} instead.")

    if not is_valid_name(self.name):
        raise Exception(
            f"Invalid Tool name '{self.name}': must be a valid Python identifier and not a reserved keyword"
        )

    for input_name, input_content in self.inputs.items():
        assert isinstance(input_content, dict), f"Input '{input_name}' should be a dictionary."
        assert "type" in input_content and "description" in input_content, (
            f"Input '{input_name}' should have keys 'type' and 'description', has only {list(input_content.keys())}."
        )
        input_types = _get_input_types(input_name, input_content["type"])
        invalid_types = [item for item in input_types if item not in AUTHORIZED_TYPES]
        if invalid_types:
            raise ValueError(f"Input '{input_name}': types {invalid_types} must be one of {AUTHORIZED_TYPES}")

    assert getattr(self, "output_type", None) in AUTHORIZED_TYPES

    if not (
        hasattr(self, "skip_forward_signature_validation")
        and getattr(self, "skip_forward_signature_validation") is True
    ):
        signature = inspect.signature(self.forward)
        actual_keys = set(key for key in signature.parameters.keys() if key != "self")
        expected_keys = set(self.inputs.keys())
        if actual_keys != expected_keys:
            raise Exception(
                f"In tool '{self.name}', 'forward' method parameters were {actual_keys}, but expected {expected_keys}. "
                f"It should take 'self' as its first argument, then its next arguments should match the keys of tool attribute 'inputs'."
            )

        json_schema = _convert_type_hints_to_json_schema(self.forward, error_on_missing_type_hints=False)["properties"]
        for key, value in self.inputs.items():
            assert key in json_schema, (
                f"Input '{key}' should be present in function signature, found only {json_schema.keys()}"
            )
            if "nullable" in value:
                assert "nullable" in json_schema[key], (
                    f"Nullable argument '{key}' in inputs should have key 'nullable' set to True in function signature."
                )
            if key in json_schema and "nullable" in json_schema[key]:
                assert "nullable" in value, (
                    f"Nullable argument '{key}' in function signature should have key 'nullable' set to True in inputs."
                )
``` 

- Added `input_name` to the list creator so its validation error retains the input-specific message.
- Kept the factory dispatch and the remaining validation order unchanged.