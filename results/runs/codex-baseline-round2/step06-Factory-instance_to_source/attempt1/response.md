### NEW MODULE CODE
```python
# none
```

### NEW FUNCTION
```python
def instance_to_source(instance, base_cls=None):
    """Convert an instance to its class source code representation."""
    cls = instance.__class__
    class_name = cls.__name__
    class_lines = [f"class {class_name}({base_cls.__name__}):" if base_cls else f"class {class_name}:"]

    if cls.__doc__ and (not base_cls or cls.__doc__ != base_cls.__doc__):
        class_lines.append(f'    """{cls.__doc__}"""')

    def create_attribute(name, value):
        if isinstance(value, str):
            if "\n" in value:
                escaped_value = value.replace('"""', r"\"\"\"")
                return f'    {name} = """{escaped_value}"""'
            return f"    {name} = {json.dumps(value)}"
        return f"    {name} = {repr(value)}"

    def create_method(name, func):
        method = func.__wrapped__ if hasattr(func, "__wrapped__") else func
        method_source = get_source(method)
        method_lines = method_source.split("\n")
        indent = len(method_lines[0]) - len(method_lines[0].lstrip())
        method_lines = [line[indent:] for line in method_lines]
        return "\n".join(["    " + line if line.strip() else line for line in method_lines])

    def create_import(package):
        return f"import {package}"

    creators = {
        "attribute": create_attribute,
        "method": create_method,
        "import": create_import,
    }

    class_attrs = {
        name: value
        for name, value in cls.__dict__.items()
        if not name.startswith("__")
        and name != "_abc_impl"
        and not callable(value)
        and not (base_cls and hasattr(base_cls, name) and getattr(base_cls, name) == value)
    }

    class_lines.extend(creators["attribute"](name, value) for name, value in class_attrs.items())
    if class_attrs:
        class_lines.append("")

    methods = {
        name: func
        for name, func in cls.__dict__.items()
        if callable(func)
        and (
            not base_cls
            or not hasattr(base_cls, name)
            or isinstance(func, (staticmethod, classmethod))
            or getattr(base_cls, name).__code__.co_code != func.__code__.co_code
        )
    }

    for name, func in methods.items():
        class_lines.append(creators["method"](name, func))
        class_lines.append("")

    import_finder = ImportFinder()
    import_finder.visit(ast.parse("\n".join(class_lines)))
    required_imports = import_finder.packages

    final_lines = [f"from {base_cls.__module__} import {base_cls.__name__}"] if base_cls else []
    final_lines.extend(creators["import"](package) for package in required_imports)
    if final_lines:
        final_lines.append("")
    final_lines.extend(class_lines)

    return "\n".join(final_lines)
```

- Preserved the function signature, output assembly order, and lazy method source lookup.
- Moved attribute, method, and import fragment construction into registered creator functions.