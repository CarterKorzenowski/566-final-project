### NEW MODULE CODE
```python
class _ImportCommand(ABC):
    @abstractmethod
    def execute(self, expression, state, authorized_imports):
        raise NotImplementedError


class _ImportStatementCommand(_ImportCommand):
    def execute(self, expression, state, authorized_imports):
        for alias in expression.names:
            if check_import_authorized(alias.name, authorized_imports):
                raw_module = import_module(alias.name)
                state[alias.asname or alias.name] = get_safe_module(raw_module, authorized_imports)
            else:
                raise InterpreterError(
                    f"Import of {alias.name} is not allowed. Authorized imports are: {str(authorized_imports)}"
                )
        return None


class _ImportFromCommand(_ImportCommand):
    def execute(self, expression, state, authorized_imports):
        if check_import_authorized(expression.module, authorized_imports):
            raw_module = __import__(expression.module, fromlist=[alias.name for alias in expression.names])
            module = get_safe_module(raw_module, authorized_imports)
            if expression.names[0].name == "*":
                if hasattr(module, "__all__"):
                    for name in module.__all__:
                        state[name] = getattr(module, name)
                else:
                    for name in dir(module):
                        if not name.startswith("_"):
                            state[name] = getattr(module, name)
            else:
                for alias in expression.names:
                    if hasattr(module, alias.name):
                        state[alias.asname or alias.name] = getattr(module, alias.name)
                    else:
                        raise InterpreterError(f"Module {expression.module} has no attribute {alias.name}")
        else:
            raise InterpreterError(
                f"Import from {expression.module} is not allowed. Authorized imports are: {str(authorized_imports)}"
            )
        return None


_EVALUATE_IMPORT_COMMANDS = {
    ast.Import: _ImportStatementCommand(),
    ast.ImportFrom: _ImportFromCommand(),
}
```

### NEW FUNCTION
```python
def evaluate_import(expression, state, authorized_imports):
    for expression_type, command in _EVALUATE_IMPORT_COMMANDS.items():
        if isinstance(expression, expression_type):
            return command.execute(expression, state, authorized_imports)
```

- Added command classes for `ast.Import` and `ast.ImportFrom`, preserving each branch’s operations.
- Added a module-level dispatch table and delegated execution from `evaluate_import`.
- Unknown expression types still return `None`.