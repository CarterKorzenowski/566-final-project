"""Record the public names of the touched modules from the baseline (run with the baseline checked out)."""

import ast
import json
import subprocess
import sys
from pathlib import Path


MODULES = [
    "smolagents",
    "smolagents.agents",
    "smolagents.models",
    "smolagents.local_python_executor",
    "smolagents.serialization",
    "smolagents.remote_executors",
]


def public_names(module, submodules=None):
    """Public names right after importing `module` in a fresh interpreter (same as the test)."""
    code = (
        "import importlib, types; m = importlib.import_module(%r); "
        "print([(n, isinstance(getattr(m, n), types.ModuleType) and getattr(m, n).__name__.startswith('smolagents.')) "
        "for n in dir(m) if n[0] != '_'])" % module
    )
    output = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    return sorted(n for n, is_sub in ast.literal_eval(output) if submodules is None or is_sub == submodules)


golden = {m: public_names(m) for m in MODULES[1:]}
golden["smolagents"] = {"names": public_names("smolagents", False), "submodules": public_names("smolagents", True)}
out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "golden_namespaces.json")
out.write_text(json.dumps(golden, indent=1) + "\n")
print({m: len(v) for m, v in golden.items()})
