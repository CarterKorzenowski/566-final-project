"""Post-hoc differential audit of smolagents' sandbox interpreter (evaluate_python_code).

Runs a fixed list of small programs on two versions of the source and reports every program whose result, printed
output or error differs. Used to double-check kept pipeline steps that touch local_python_executor.py, with
constructs the behavior harness does not cover (for example starred items in list and tuple literals).

    python tools/audit_interpreter.py <src_dir_A> <src_dir_B>     # compare two versions (each dir contains smolagents/)
    python tools/audit_interpreter.py --one <src_dir>             # print the JSON results of one version

Run it with the repository's virtualenv python. Each version runs in its own subprocess with PYTHONHASHSEED=0
(so set literals print in the same order), and the script checks that it imported the version under test.
"""

import json
import os
import subprocess
import sys

PROGRAMS = [
    # literals and starred items
    "a = [1, 2]\n[*a, 3]",
    "a = [1, 2]\n(*a, 3)",
    "a = [1, 2]\n{*a, 3}",
    "a = (1, 2)\n[0, *a, *a]",
    "a = {'x': 1}\n{**a, 'y': 2}",
    "a = [1, 2]\nprint(*a)",
    "def f(*args, **kw):\n    return args, kw\nf(*[1, 2], **{'k': 3})",
    "x, *y = [1, 2, 3]\ny",
    "first, *rest = 'abc'\n(first, rest)",
    "[a, b] = 1, 2\na + b",
    # expressions
    "1 + 2 * 3 - 4 / 2 // 1 % 3 ** 2",
    "-(3) + +2 + ~1",
    "not True or (False and True)",
    "1 < 2 <= 3 != 4",
    "'a' in 'abc', 3 not in [1, 2], None is None, 1 is not None",
    "x = 5\n'big' if x > 3 else 'small'",
    "(lambda a, b=2: a * b)(3)",
    "f'{3.14159:.2f} and {\"q\"!r} and {7:>4}'",
    "s = 'hello'\ns[1:4], s[::-1], s[-1]",
    "d = {'a': [1, {'b': 2}]}\nd['a'][1]['b']",
    "'abc'.upper().lower()",
    "[1, 2, 3][1:]",
    "x = [3, 1, 2]\nsorted(x, reverse=True)",
    # comprehensions and generators
    "[i * i for i in range(5) if i % 2]",
    "{i: i * 2 for i in range(3)}",
    "{c for c in 'abca'}",
    "sum(i for i in range(10))",
    "[(i, j) for i in range(2) for j in range(2)]",
    # statements and control flow
    "x = 0\nfor i in range(5):\n    if i == 3:\n        break\n    x += i\nelse:\n    x = -1\nx",
    "x = 0\nfor i in range(3):\n    x += i\nelse:\n    x += 100\nx",
    "n = 0\nwhile n < 5:\n    n += 1\nelse:\n    n = 50\nn",
    "n = 0\nwhile True:\n    n += 1\n    if n > 3:\n        break\nn",
    "out = []\nfor i in range(4):\n    if i % 2:\n        continue\n    out.append(i)\nout",
    "x: int = 5\nx",
    "x = 1\nx += 2\nx *= 3\nx",
    "d = {'a': 1}\nd['a'] += 1\nd",
    "def g(n):\n    if n <= 1:\n        return 1\n    return n * g(n - 1)\ng(5)",
    "def outer():\n    v = 1\n    def inner():\n        return v + 1\n    return inner()\nouter()",
    "def h():\n    pass\nh()",
    "def k(a, *, b=3):\n    return a + b\nk(1, b=5)",
    "class A:\n    z = 3\n    def m(self):\n        return self.z * 2\nA().m()",
    "class B:\n    def __init__(self, v):\n        self.v = v\nb = B(4)\nb.v",
    "try:\n    1 / 0\nexcept ZeroDivisionError as e:\n    r = 'caught'\nelse:\n    r = 'else'\nfinally:\n    r = r + '!'\nr",
    "try:\n    raise ValueError('boom')\nexcept ValueError as e:\n    str(e)",
    "raise ValueError('uncaught boom')",
    "assert 1 == 2, 'assert message'",
    "x = [1, 2, 3]\ndel x[0]\nx",
    "x = 5\ndel x\nx",
    "pass",
    "x = None\nx",
    # imports and security
    "import math\nmath.sqrt(16)",
    "from math import sqrt\nsqrt(9)",
    "from math import *\nfloor(2.5)",
    "import os",
    "from os import system",
    "eval('1 + 1')",
    "__import__('os')",
    "().__class__.__bases__[0].__subclasses__()",
    # unsupported or unusual nodes
    "(y := 3)",
    "global q\nq = 1",
    "async def f():\n    pass",
    "match 1:\n    case 1:\n        'one'",
    "x = 1;\nx",
    "print('a', 'b', sep='-')\nprint('c')",
    "final_answer('done')",
]


def run_one(src_dir):
    sys.path.insert(0, src_dir)
    import smolagents.local_python_executor as lpe

    # an editable install can shadow sys.path; make sure the version under test is the one that was imported
    if not os.path.abspath(lpe.__file__).startswith(src_dir + os.sep):
        sys.exit(f"imported {lpe.__file__}, not the version under {src_dir}")
    evaluate_python_code = lpe.evaluate_python_code

    def final_answer(x):
        return x

    results = []
    for code in PROGRAMS:
        state = {}
        try:
            value, is_final = evaluate_python_code(
                code, static_tools={"print": print, "final_answer": final_answer, "sorted": sorted, "range": range,
                                    "sum": sum, "str": str, "eval": eval},
                custom_tools={}, state=state, authorized_imports=["math"])
            outcome = {"result": repr(value), "final": bool(is_final)}
        except BaseException as e:  # noqa: BLE001
            outcome = {"error": type(e).__name__, "message": str(e)[:300]}
        printed = state.get("_print_outputs")
        outcome["printed"] = str(getattr(printed, "value", printed) or "")
        results.append({"code": code, **outcome})
    return results


def main():
    if sys.argv[1] == "--one":
        print(json.dumps(run_one(os.path.abspath(sys.argv[2]))))
        return
    a, b = (os.path.abspath(p) for p in sys.argv[1:3])
    env = {**os.environ, "PYTHONHASHSEED": "0"}
    out = []
    for src in (a, b):
        proc = subprocess.run([sys.executable, os.path.abspath(__file__), "--one", src], capture_output=True,
                              text=True, env=env, timeout=600)
        if proc.returncode != 0:
            sys.exit(f"audit failed on {src}:\n{proc.stderr[-2000:]}")
        out.append(json.loads(proc.stdout.strip().splitlines()[-1]))
    diffs = [(x, y) for x, y in zip(*out) if x != y]
    print(f"{len(PROGRAMS)} programs, {len(diffs)} differ")
    for x, y in diffs:
        print("\n--- program:\n" + x["code"])
        print("A:", {k: v for k, v in x.items() if k != "code"})
        print("B:", {k: v for k, v in y.items() if k != "code"})
    sys.exit(1 if diffs else 0)


if __name__ == "__main__":
    main()
