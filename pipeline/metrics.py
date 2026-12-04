"""Function-level metrics with qualified names (Class.method), used to pick targets and to judge each step.

CCN       cyclomatic complexity (lizard): number of independent paths through the function
cognitive cognitive complexity (SonarSource rules, `cognitive_complexity` package): how hard it is to read
nloc      lines of code without comments and blank lines (lizard)
"""

import ast
from pathlib import Path

import lizard
from cognitive_complexity.api import get_cognitive_complexity

from .common import PACKAGE


def _qualified_functions(tree):
    """(qualname, node, top-level node) for every function and method that is not nested in another function."""
    out = []

    def visit(body, prefix, top):
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.", top or node)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((f"{prefix}{node.name}", node, top or node))

    visit(tree.body, "", None)
    return out


def file_functions(path, rel):
    source = Path(path).read_text()
    tree = ast.parse(source)
    by_line = {f.start_line: f for f in lizard.analyze_file.analyze_source_code(str(path), source).function_list}
    functions = []
    for qualname, node, top in _qualified_functions(tree):
        liz = by_line.get(node.lineno)
        first = min([d.lineno for d in node.decorator_list] + [node.lineno])
        functions.append({
            "file": rel,
            "qualname": qualname,
            "start": first,             # first line, including decorators
            "def_line": node.lineno,
            "end": node.end_lineno,
            "top_start": min([d.lineno for d in getattr(top, "decorator_list", [])] + [top.lineno]),
            "indent": node.col_offset,
            "ccn": liz.cyclomatic_complexity if liz else 1,
            "nloc": liz.nloc if liz else node.end_lineno - node.lineno + 1,
            "params": len(node.args.args) + len(node.args.kwonlyargs),
            "cognitive": get_cognitive_complexity(node),
        })
    return functions


def package_functions(repo):
    root = Path(repo)
    functions = []
    for path in sorted((root / PACKAGE).rglob("*.py")):
        functions += file_functions(path, str(path.relative_to(root)))
    return functions


def find_function(functions, file, qualname):
    for f in functions:
        if f["qualname"] == qualname and (file is None or f["file"] == file):
            return f
    return None


def resolve_target(functions, text):
    """Find a function from what an LLM wrote: 'file.py::Class.method', 'Class.method', 'method', ..."""
    text = text.strip().strip("`").replace("()", "")
    file = None
    if "::" in text:
        file, text = text.split("::", 1)
    text = text.replace("::", ".")
    candidates = [f for f in functions if f["qualname"] == text or f["qualname"].endswith("." + text)]
    if file:
        narrowed = [f for f in candidates if f["file"].endswith(file.split("/")[-1])]
        candidates = narrowed or candidates
    return candidates[0] if len(candidates) == 1 else None


def hotspots(repo, top=15, min_ccn=6):
    functions = package_functions(repo)
    ranked = sorted(functions, key=lambda f: (-f["ccn"], -f["cognitive"], f["file"], f["start"]))
    return [f for f in ranked if f["ccn"] >= min_ccn][:top]


def package_summary(repo):
    functions = package_functions(repo)
    ccn = [f["ccn"] for f in functions]
    cog = [f["cognitive"] for f in functions]
    return {
        "functions": len(functions),
        "nloc": sum(f["nloc"] for f in functions),
        "avg_ccn": round(sum(ccn) / len(ccn), 3),
        "max_ccn": max(ccn),
        "fns_ccn_gt10": sum(c > 10 for c in ccn),
        "fns_ccn_gt15": sum(c > 15 for c in ccn),
        "avg_cognitive": round(sum(cog) / len(cog), 3),
        "max_cognitive": max(cog),
        "fns_cognitive_gt15": sum(c > 15 for c in cog),
    }


def step_metrics(before_functions, after_functions, target):
    """What one step did to its target, and what new code it added.

    target_*      metrics of the target function itself (it keeps its name and signature)
    new_*         functions that did not exist before the step (new handlers, strategies, commands, ...)
    changed       existing functions other than the target whose metrics changed
    """
    key = lambda f: (f["file"], f["qualname"])  # noqa: E731
    before = {key(f): f for f in before_functions}
    after = {key(f): f for f in after_functions}
    t_before, t_after = before.get(key(target)), after.get(key(target))
    new = [f for k, f in after.items() if k not in before]
    removed = [f for k, f in before.items() if k not in after]
    changed = [
        f for k, f in after.items()
        if k in before and k != key(target) and (f["ccn"], f["nloc"]) != (before[k]["ccn"], before[k]["nloc"])
    ]
    result = {
        "target_ccn_before": t_before["ccn"] if t_before else None,
        "target_ccn_after": t_after["ccn"] if t_after else None,
        "target_cognitive_before": t_before["cognitive"] if t_before else None,
        "target_cognitive_after": t_after["cognitive"] if t_after else None,
        "target_nloc_before": t_before["nloc"] if t_before else None,
        "target_nloc_after": t_after["nloc"] if t_after else None,
        "new_functions": len(new),
        "new_max_ccn": max((f["ccn"] for f in new), default=0),
        "new_nloc": sum(f["nloc"] for f in new),
        "removed_functions": len(removed),
        "other_changed_functions": len(changed),
        "max_ccn_before_in_files": max((f["ccn"] for k, f in before.items() if k[0] == target["file"]), default=0),
        "max_ccn_after_in_files": max((f["ccn"] for k, f in after.items() if k[0] == target["file"]), default=0),
    }
    result["structural_gain"] = bool(
        t_before and t_after
        and t_after["ccn"] < t_before["ccn"]
        and t_after["cognitive"] <= t_before["cognitive"]
        and result["new_max_ccn"] < t_before["ccn"]
    )
    return result
