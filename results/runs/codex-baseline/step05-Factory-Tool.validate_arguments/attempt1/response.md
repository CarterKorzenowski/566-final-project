### NEW MODULE CODE
```python
def _create_input_types_from_string(input_type):
    return [input_type]


def _create_input_types_from_list(input_type):
    if not all(isinstance(item, str) for item in input_type):
        raise TypeError(
            f"Input '{_create_input_types_from_list.input_name}': when type is a list, all elements must be strings, "
            f"got {_create_input_types_from_list.input_type}"
        )
    return input_type


def _create_input_types(input_name, input_type):
    if isinstance(input_type, str):
        return [input_type]
    if isinstance(input_type, list):
        if not all(isinstance(item, str) for item in input_type):
            raise TypeError(
                f"Input '{input_name}': when type is a list, all elements must be strings, got {input_type}"
            )
        return input_type
    raise TypeError(
        f"Input '{input_name}': type must be a string or list of strings, got {type(input_type).__name__}"
    )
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
            input_types = _create_input_types(input_name, input_content["type"])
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

            json_schema = _convert_type_hints_to_json_schema(self.forward, error_on_missing_type_hints=False)[
                "properties"
            ]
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

- Input type normalization is delegated to a helper.
- Validation order and error messages are preserved.