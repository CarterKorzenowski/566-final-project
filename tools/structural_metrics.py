"""Structural metrics for a Python package, used for before/after refactoring comparison.

Usage: python structural_metrics.py <package_dir> [--out metrics.json]

Collects per-package, per-module and per-class metrics:
  size (NLOC, files, classes, functions), cyclomatic complexity (lizard),
  cognitive complexity, maintainability index (radon), duplication (pylint similarities),
  coupling (intra-package import graph: efferent/afferent coupling, instability),
  cohesion (LCOM4 per class) and pylint design-smell counts.
"""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

import lizard
from cognitive_complexity.api import get_cognitive_complexity
from radon.metrics import mi_visit


def py_files(pkg):
    out = []
    for d, _, files in os.walk(pkg):
        for f in files:
            if f.endswith(".py"):
                out.append(os.path.join(d, f))
    return sorted(out)


def module_name(pkg, path):
    rel = os.path.relpath(path, os.path.dirname(pkg))
    return rel[:-3].replace(os.sep, ".").removesuffix(".__init__")


def import_graph(pkg, files):
    root = os.path.basename(pkg.rstrip("/"))
    mods = {module_name(pkg, f): f for f in files}
    edges = defaultdict(set)
    for mod, f in mods.items():
        tree = ast.parse(open(f).read())
        pkg_parts = mod.split(".") if f.endswith("__init__.py") else mod.split(".")[:-1]
        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = pkg_parts[: len(pkg_parts) - node.level + 1]
                    target = ".".join(base + ([node.module] if node.module else []))
                else:
                    target = node.module or ""
                # `from . import submodule` / `from .pkg import submodule` depend on the submodule itself
                targets = [f"{target}.{a.name}" if f"{target}.{a.name}" in mods else target for a in node.names]
            for t in targets:
                if not t.startswith(root):
                    continue
                while t and t not in mods:
                    t = t.rpartition(".")[0]
                if t and t != mod:
                    edges[mod].add(t)
    ca = defaultdict(int)
    for m, ts in edges.items():
        for t in ts:
            ca[t] += 1
    coupling = {}
    for m in mods:
        ce = len(edges.get(m, ()))
        a = ca.get(m, 0)
        coupling[m] = {"Ce": ce, "Ca": a, "instability": round(ce / (ce + a), 3) if ce + a else 0.0}
    return coupling, {m: sorted(t) for m, t in edges.items()}


def lcom4(cls):
    """LCOM4: number of connected components among methods linked by shared self attributes or calls."""
    methods = {
        n.name: n
        for n in cls.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in n.decorator_list)
    }
    if len(methods) < 2:
        return 1
    uses = {}
    for name, m in methods.items():
        attrs, calls = set(), set()
        for node in ast.walk(m):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in ("self", "cls"):
                (calls if node.attr in methods else attrs).add(node.attr)
        uses[name] = (attrs, calls)
    parent = {m: m for m in methods}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    names = list(methods)
    for i, a in enumerate(names):
        for b in uses[a][1]:
            parent[find(a)] = find(b)
        for b in names[i + 1 :]:
            if uses[a][0] & uses[b][0]:
                parent[find(a)] = find(b)
    return len({find(m) for m in methods})


def class_metrics(files, pkg):
    out = []
    for f in files:
        tree = ast.parse(open(f).read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                meths = [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                out.append(
                    {
                        "class": node.name,
                        "module": module_name(pkg, f),
                        "lines": node.end_lineno - node.lineno + 1,
                        "methods": len(meths),
                        "lcom4": lcom4(node),
                    }
                )
    return out


def duplication(pkg, files, total_nloc):
    res = subprocess.run(
        [sys.executable, "-m", "pylint", "--disable=all", "--enable=duplicate-code", "--min-similarity-lines=6",
         "--ignore-imports=yes", "--ignore-signatures=yes", *files],
        capture_output=True, text=True,
    )
    blocks = re.findall(r"Similar lines in (\d+) files\n((?:==.*\n)+)((?:.*\n)*?)(?=\S|\Z)", res.stdout)
    dup_lines = 0
    count = 0
    for n, _, body in blocks:
        lines = len([l for l in body.splitlines() if l.strip()])
        dup_lines += lines * (int(n) - 1)
        count += 1
    return {"duplicate_blocks": count, "duplicated_lines": dup_lines,
            "duplication_pct": round(100 * dup_lines / total_nloc, 2) if total_nloc else 0.0}


SMELL_CHECKS = [
    "too-many-branches", "too-many-statements", "too-many-locals", "too-many-arguments",
    "too-many-positional-arguments", "too-many-instance-attributes", "too-many-public-methods",
    "too-many-return-statements", "too-many-nested-blocks", "too-many-boolean-expressions",
    "too-many-lines", "too-many-ancestors", "cyclic-import", "duplicate-code",
]


def pylint_smells(files):
    res = subprocess.run(
        [sys.executable, "-m", "pylint", "--disable=all", f"--enable={','.join(SMELL_CHECKS)}",
         "--output-format=json", *files],
        capture_output=True, text=True,
    )
    try:
        msgs = json.loads(res.stdout or "[]")
    except json.JSONDecodeError:
        msgs = []
    counts = defaultdict(int)
    for m in msgs:
        counts[m["symbol"]] += 1
    return dict(sorted(counts.items())), sum(counts.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pkg")
    ap.add_argument("--out")
    args = ap.parse_args()
    pkg = os.path.abspath(args.pkg)
    files = py_files(pkg)

    funcs, modules = [], {}
    for f in files:
        info = lizard.analyze_file(f)
        src = open(f).read()
        tree = ast.parse(src)
        cog = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cog[(node.name, node.lineno)] = get_cognitive_complexity(node)
        for fn in info.function_list:
            funcs.append({
                "module": module_name(pkg, f), "name": fn.name, "nloc": fn.nloc,
                "ccn": fn.cyclomatic_complexity, "params": len(fn.parameters),
                "cognitive": next((v for (n, l), v in cog.items() if n == fn.name.split("::")[-1] and l == fn.start_line), None),
            })
        modules[module_name(pkg, f)] = {"nloc": info.nloc, "functions": len(info.function_list),
                                        "mi": round(mi_visit(src, multi=True), 2)}

    coupling, edges = import_graph(pkg, files)
    for m in modules:
        modules[m].update(coupling.get(m, {}))
    classes = class_metrics(files, pkg)
    nloc = sum(m["nloc"] for m in modules.values())
    ccn = [f["ccn"] for f in funcs]
    cogs = [f["cognitive"] for f in funcs if f["cognitive"] is not None]
    smells, smell_total = pylint_smells(files)

    summary = {
        "files": len(files),
        "nloc": nloc,
        "classes": len(classes),
        "functions": len(funcs),
        "avg_ccn": round(sum(ccn) / len(ccn), 3),
        "max_ccn": max(ccn),
        "fns_ccn_gt10": sum(c > 10 for c in ccn),
        "fns_ccn_gt15": sum(c > 15 for c in ccn),
        "avg_cognitive": round(sum(cogs) / len(cogs), 3),
        "max_cognitive": max(cogs),
        "fns_cognitive_gt15": sum(c > 15 for c in cogs),
        "avg_mi": round(sum(m["mi"] for m in modules.values()) / len(modules), 2),
        "import_edges": sum(len(v) for v in edges.values()),
        "avg_instability": round(sum(c["instability"] for c in coupling.values()) / len(coupling), 3),
        "classes_lcom4_gt1": sum(c["lcom4"] > 1 for c in classes),
        "avg_lcom4": round(sum(c["lcom4"] for c in classes) / len(classes), 3),
        **duplication(pkg, files, nloc),
        "pylint_smells_total": smell_total,
    }
    result = {"package": pkg, "summary": summary, "pylint_smells": smells, "modules": modules,
              "import_edges": edges, "classes": classes, "functions": funcs}
    text = json.dumps(result, indent=1)
    if args.out:
        open(args.out, "w").write(text)
    print(json.dumps(summary, indent=1))
    print(json.dumps(smells, indent=1))


if __name__ == "__main__":
    main()
