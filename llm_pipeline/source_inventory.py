import ast
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModuleInventory:
    path: str
    classes: tuple[str, ...]
    functions: tuple[str, ...]
    qualified_methods: tuple[str, ...]
    module_variables: tuple[str, ...]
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
        qualified_methods = tuple(sorted(_qualified_methods(tree)))
        module_variables = tuple(sorted(_module_bindings(tree)))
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
                qualified_methods=qualified_methods,
                module_variables=module_variables,
                imports=imports,
                line_count=len(source.splitlines()),
            )
        )

    return inventory

# TODO I don't know what this is doing lol
def _qualified_methods(tree: ast.Module) -> set[str]:
    methods: set[str] = set()

    def visit_class(node: ast.ClassDef, parents: tuple[str, ...]) -> None:
        class_path = (*parents, node.name)
        for member in node.body:
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods.add(".".join((*class_path, member.name)))
            elif isinstance(member, ast.ClassDef):
                visit_class(member, class_path)

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            visit_class(node, ())

    return methods


def _module_bindings(tree: ast.Module) -> set[str]:
    bindings: set[str] = set()

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                bindings.update(_target_names(target))
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            bindings.update(_target_names(node.target))
        elif isinstance(node, ast.Import):
            bindings.update(alias.asname or alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            bindings.update(
                alias.asname or alias.name
                for alias in node.names
                if alias.name != "*"
            )

    return bindings


def _target_names(target: ast.expr) -> set[str]:
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        names: set[str] = set()
        for element in target.elts:
            names.update(_target_names(element))
        return names
    if isinstance(target, ast.Starred):
        return _target_names(target.value)
    return set()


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
