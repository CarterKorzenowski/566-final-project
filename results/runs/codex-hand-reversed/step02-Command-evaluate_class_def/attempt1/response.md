### NEW MODULE CODE
```python
class _ClassFunctionCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        class_dict[stmt.name] = evaluate_ast(stmt, state, static_tools, custom_tools, authorized_imports)


class _ClassAnnotationNameCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        annotation = evaluate_ast(stmt.annotation, state, static_tools, custom_tools, authorized_imports)
        class_dict.setdefault("__annotations__", {})[target.id] = annotation
        if has_value:
            class_dict[target.id] = value


class _ClassAnnotationAttributeCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        if has_value:
            setattr(obj, target.attr, value)


class _ClassAnnotationSubscriptCommand:
    def execute(self, stmt, target, value, has_value, state, static_tools, custom_tools, authorized_imports, class_dict):
        container = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        index = evaluate_ast(target.slice, state, static_tools, custom_tools, authorized_imports)
        if has_value:
            container[index] = value


_CLASS_ANNOTATION_COMMANDS = {
    ast.Name: _ClassAnnotationNameCommand(),
    ast.Attribute: _ClassAnnotationAttributeCommand(),
    ast.Subscript: _ClassAnnotationSubscriptCommand(),
}


class _ClassAnnAssignCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        has_value = bool(stmt.value)
        if has_value:
            value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
        target = stmt.target
        command = next(
            (command for target_type, command in _CLASS_ANNOTATION_COMMANDS.items() if isinstance(target, target_type)),
            None,
        )
        if command is None:
            raise InterpreterError(f"Unsupported AnnAssign target in class body: {type(target).__name__}")
        command.execute(
            stmt, target, value if has_value else None, has_value,
            state, static_tools, custom_tools, authorized_imports, class_dict,
        )


class _ClassAssignNameCommand:
    def execute(self, target, value, state, static_tools, custom_tools, authorized_imports, class_dict):
        class_dict[target.id] = value


class _ClassAssignAttributeCommand:
    def execute(self, target, value, state, static_tools, custom_tools, authorized_imports, class_dict):
        obj = evaluate_ast(target.value, class_dict, static_tools, custom_tools, authorized_imports)
        setattr(obj, target.attr, value)


_CLASS_ASSIGN_TARGET_COMMANDS = {
    ast.Name: _ClassAssignNameCommand(),
    ast.Attribute: _ClassAssignAttributeCommand(),
}


class _ClassAssignCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        value = evaluate_ast(stmt.value, state, static_tools, custom_tools, authorized_imports)
        for target in stmt.targets:
            command = next(
                (command for target_type, command in _CLASS_ASSIGN_TARGET_COMMANDS.items() if isinstance(target, target_type)),
                None,
            )
            if command is not None:
                command.execute(target, value, state, static_tools, custom_tools, authorized_imports, class_dict)


class _ClassPassCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        pass


class _ClassDocstringCommand:
    def execute(self, stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def):
        class_dict["__doc__"] = stmt.value.value


_CLASS_BODY_COMMANDS = {
    ast.FunctionDef: _ClassFunctionCommand(),
    ast.AnnAssign: _ClassAnnAssignCommand(),
    ast.Assign: _ClassAssignCommand(),
    ast.Pass: _ClassPassCommand(),
}


def _class_body_command(stmt, class_def):
    for statement_type, command in _CLASS_BODY_COMMANDS.items():
        if isinstance(stmt, statement_type):
            return command
    if (
        isinstance(stmt, ast.Expr)
        and stmt == class_def.body[0]
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    ):
        return _ClassDocstringCommand()
    return None
```

### NEW FUNCTION
```python
def evaluate_class_def(
    class_def: ast.ClassDef,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> type:
    class_name = class_def.name
    bases = [evaluate_ast(base, state, static_tools, custom_tools, authorized_imports) for base in class_def.bases]

    metaclass = type
    for base in bases:
        base_metaclass = type(base)
        if base_metaclass is not type:
            metaclass = base_metaclass
            break

    if hasattr(metaclass, "__prepare__"):
        class_dict = metaclass.__prepare__(class_name, bases)
    else:
        class_dict = {}

    for stmt in class_def.body:
        command = _class_body_command(stmt, class_def)
        if command is None:
            raise InterpreterError(f"Unsupported statement in class body: {stmt.__class__.__name__}")
        command.execute(stmt, state, static_tools, custom_tools, authorized_imports, class_dict, class_def)

    new_class = metaclass(class_name, tuple(bases), class_dict)
    state[class_name] = new_class
    return new_class
```

- Added command classes for class body statements and assignment targets, with module level dispatch tables.
- Preserved the existing fallback exceptions and evaluation order.