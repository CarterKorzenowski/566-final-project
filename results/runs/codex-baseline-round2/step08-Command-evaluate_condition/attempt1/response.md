### NEW MODULE CODE
```python
class _ComparisonCommand(ABC):
    @abstractmethod
    def execute(self, left: Any, right: Any) -> bool | object:
        pass


class _EqCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left == right


class _NotEqCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left != right


class _LtCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left < right


class _LtECommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left <= right


class _GtCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left > right


class _GtECommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left >= right


class _IsCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left is right


class _IsNotCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left is not right


class _InCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left in right


class _NotInCommand(_ComparisonCommand):
    def execute(self, left: Any, right: Any) -> bool | object:
        return left not in right


_COMPARISON_COMMANDS: dict[type, _ComparisonCommand] = {
    ast.Eq: _EqCommand(),
    ast.NotEq: _NotEqCommand(),
    ast.Lt: _LtCommand(),
    ast.LtE: _LtECommand(),
    ast.Gt: _GtCommand(),
    ast.GtE: _GtECommand(),
    ast.Is: _IsCommand(),
    ast.IsNot: _IsNotCommand(),
    ast.In: _InCommand(),
    ast.NotIn: _NotInCommand(),
}
```

### NEW FUNCTION
```python
def evaluate_condition(
    condition: ast.Compare,
    state: dict[str, Any],
    static_tools: dict[str, Callable],
    custom_tools: dict[str, Callable],
    authorized_imports: list[str],
) -> bool | object:
    result = True
    left = evaluate_ast(condition.left, state, static_tools, custom_tools, authorized_imports)
    for i, (op, comparator) in enumerate(zip(condition.ops, condition.comparators)):
        op = type(op)
        right = evaluate_ast(comparator, state, static_tools, custom_tools, authorized_imports)
        command = _COMPARISON_COMMANDS.get(op)
        if command is None:
            raise InterpreterError(f"Unsupported comparison operator: {op}")
        current_result = command.execute(left, right)

        if current_result is False:
            return False
        result = current_result if i == 0 else (result and current_result)
        left = right
    return result
```

- Added one command class per comparison operator and a module-level dispatch table.
- Kept operand evaluation order, short-circuit behavior, and unsupported-operator error.