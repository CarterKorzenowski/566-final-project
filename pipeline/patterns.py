"""The four design patterns of the project, their ranking from Phases 2 and 3, and the guide each prompt carries.

The ranking order is the order in which stage 2 applies them. It comes from our hand-guided refactorings:
how much the target's complexity fell, and whether behavior was preserved on the first attempt.
"""

PATTERNS = {
    "Chain of Responsibility": {
        "evidence": "CoR-1 and CoR-2: both kept behavior on the first attempt (977 tests, 15/15 scenarios, 12,700 "
                    "recorded cases identical). to_json_safe CCN 43 -> 1, parse_code_blobs CCN 6 -> 1.",
        "fits": "a function that tries one option after another (if/elif on the type or shape of the input, or "
                "try/except fallbacks) and the first option that matches wins",
        "guide": """\
- Turn each branch of the if/elif (or each fallback) into one small handler class with one method, for example
  `handle(request)` or `parse(text)`, that either returns a result or returns a "not mine" signal.
- If `None` can be a real result, use a dedicated sentinel object (`NOT_HANDLED = object()`) as the "not mine" signal.
- A chain object (or a module-level tuple of handler instances) holds the handlers in the ORIGINAL order and walks
  them. The order is part of the behavior: keep it exactly.
- What happens when no branch matched (an exception, a default value) happens at the end of the chain, with the same
  exception type and the same message.
- The target function keeps its name and signature and just calls the chain.""",
    },
    "Strategy": {
        "evidence": "Strategy for CodeAgent's output format: step method CCN 21 -> 15, cognitive 27 -> 19, "
                    "behavior identical (all tests, targeted tests, side-by-side probe).",
        "fits": "a function whose behavior switches on a setting, mode, flag or kind, with the same switch "
                "repeated, or a family of interchangeable algorithms chosen by a parameter",
        "guide": """\
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.""",
    },
    "Factory": {
        "evidence": "Factory for CodeAgent's sandbox creation (create_python_executor): CCN 4 -> 1, 20 -> 9 lines, "
                    "0 regressions, 48/48 behavior cases identical; package metrics barely changed.",
        "fits": "a function that decides which class to instantiate (or how to configure a new object) with "
                "conditionals on a type name, a string key or a configuration value",
        "guide": """\
- Move the creation decision into a factory: a function or class that maps each key to a small creator function
  (a dict registry is fine) and builds the object with exactly the same arguments as before.
- An unknown key raises the same exception with the same message as before.
- Keep imports lazy if they were lazy: an optional dependency must still be imported only when it is needed.
- The target function keeps its name and signature and asks the factory for the object.""",
    },
    "Command": {
        "evidence": "Not measured yet in Phases 2-3 (a manual Command refactoring was in progress), so it is ranked "
                    "last.",
        "fits": "a function that dispatches on an action, node type or message type and runs a different block "
                "of code for each, where each block could be an object with an execute method",
        "guide": """\
- Turn each action into a command class with a single `execute(...)` method that receives what the old branch
  used (pass the original arguments explicitly; do not rely on hidden state).
- A dispatch table maps each action key to its command (instances or classes), built once at module level.
- The target function looks up the command and calls `execute`; the fallback for unknown actions is unchanged
  (same exception type and message, or same default).
- Keep the evaluation order and every side effect exactly as before.""",
    },
}

RANKED = ["Chain of Responsibility", "Strategy", "Factory", "Command"]


def ranking_table(order=RANKED):
    lines = ["| Rank | Pattern | Use it for | What happened when we applied it by hand |", "|---|---|---|---|"]
    for rank, name in enumerate(order, 1):
        p = PATTERNS[name]
        lines.append(f"| {rank} | {name} | {p['fits']} | {p['evidence']} |")
    return "\n".join(lines)


def normalize(name):
    key = name.lower().replace("-", " ").replace("_", " ")
    for pattern in PATTERNS:
        if pattern.lower() in key or key in pattern.lower():
            return pattern
    if "chain" in key:
        return "Chain of Responsibility"
    return None
