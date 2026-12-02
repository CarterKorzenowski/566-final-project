import ast
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModuleInventory:
    path: str
    classes: tuple[str, ...]
    functions: tuple[str, ...]
    imports: tuple[str, ...]
    line_count: int


def inventory_source(source_dir: Path) -> list[ModuleInventory]:
    inventory: list[ModuleInventory] = []

    for path in sorted(source_dir.rglob("*.py")):
        if any(part.startswith(".") or part == "__pycache__" for part in path.parts):
            continue

        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        relative_path = path.relative_to(source_dir).as_posix()
        classes = tuple(
            node.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
        )
        functions = tuple(
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
        imports = tuple(
            sorted(
                {
                    _import_name(node)
                    for node in ast.walk(tree)
                    if isinstance(node, (ast.Import, ast.ImportFrom))
                }
            )
        )
        inventory.append(
            ModuleInventory(
                path=relative_path,
                classes=classes,
                functions=functions,
                imports=imports,
                line_count=len(source.splitlines()),
            )
        )

    return inventory


def _import_name(node: ast.Import | ast.ImportFrom) -> str:
    if isinstance(node, ast.Import):
        return ", ".join(alias.name for alias in node.names)
    module = node.module or ""
    names = ", ".join(alias.name for alias in node.names)
    return f"{module}: {names}" if module else names


def inventory_as_dict(source_dir: Path) -> dict:
    inventory = inventory_source(source_dir)
    return {
        "source_directory": str(source_dir),
        "module_count": len(inventory),
        "total_line_count": sum(module.line_count for module in inventory),
        "modules": [asdict(module) for module in inventory],
    }
