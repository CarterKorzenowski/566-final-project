# Design-pattern refactorings of smolagents (CIS-566 Refactoring)

Each folder is one self-contained refactoring of smolagents **v1.26.0**, following the method in our proposal:
- the LLM prompt (logged);
- the refactored source;
- tests showing behavior is preserved;
- structural metrics before and after;
- a classification (refactoring / conditional refactoring / not a refactoring).

| Pattern | Folder | Target in smolagents | Status |
| --- | --- | --- | --- |
| Strategy | `strategy-output-format/` | `CodeAgent` output format: code blocks vs structured JSON (`agents.py`) | Done: proposed *Refactoring* |

Each folder's `README.md` explains the change, the evidence, and how to re-run the tests. Changed code is marked with `CIS-566 Refactoring` comment blocks.
