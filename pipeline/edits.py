"""SEARCH/REPLACE edit blocks: parse them from an LLM response, apply them to a repository, and build them from a
unified diff (used to turn an archived patch into a canned response for offline tests).

Block format (one or more per response; the path line comes right before the block):

    src/smolagents/models.py
    <<<<<<< SEARCH
    exact lines from the current file
    =======
    replacement lines
    >>>>>>> REPLACE

An empty SEARCH section creates a new file.
"""

import re
from dataclasses import dataclass
from pathlib import Path


SEARCH, DIVIDER, REPLACE = "<<<<<<< SEARCH", "=======", ">>>>>>> REPLACE"
PATH_LINE = re.compile(r"^[`*\s]*([\w./-]+\.\w+)[`*:\s]*$")


@dataclass
class Edit:
    path: str
    search: str
    replace: str


class EditError(Exception):
    pass


def parse_edits(text):
    """Return the edit blocks of an LLM response, in order. Markdown fences around blocks are ignored."""
    lines = text.splitlines()
    edits, i = [], 0
    while i < len(lines):
        if lines[i].strip() != SEARCH:
            i += 1
            continue
        path = None
        for j in range(i - 1, max(i - 4, -1), -1):  # the path line, possibly above a ``` fence
            match = PATH_LINE.match(lines[j])
            if match and not lines[j].strip().startswith("```"):
                path = match.group(1)
                break
        if path is None:
            raise EditError(f"Block at line {i + 1}: no file path on the line before {SEARCH!r}")
        try:
            divider = next(k for k in range(i + 1, len(lines)) if lines[k].strip() == DIVIDER)
            end = next(k for k in range(divider + 1, len(lines)) if lines[k].strip() == REPLACE)
        except StopIteration:
            raise EditError(f"Block at line {i + 1} ({path}): missing {DIVIDER!r} or {REPLACE!r}") from None
        search = "\n".join(lines[i + 1 : divider])
        replace = "\n".join(lines[divider + 1 : end])
        edits.append(Edit(path, search + "\n" if search else "", replace + "\n" if replace else ""))
        i = end + 1
    if not edits:
        raise EditError("The response contains no SEARCH/REPLACE blocks")
    return edits


def _find(content, search):
    """Start/end of the single occurrence of `search` in `content`: exact match first, then a match that ignores
    trailing whitespace on each line. Raises EditError if there is no match or more than one."""
    count = content.count(search)
    if count == 1:
        start = content.index(search)
        return start, start + len(search)
    if count > 1:
        raise EditError(f"SEARCH text occurs {count} times; it must be unique")
    file_lines = content.splitlines(keepends=True)
    wanted = [line.rstrip() for line in search.splitlines()]
    hits = [
        k
        for k in range(len(file_lines) - len(wanted) + 1)
        if [line.rstrip() for line in file_lines[k : k + len(wanted)]] == wanted
    ]
    if len(hits) != 1:
        raise EditError("SEARCH text not found in the file" if not hits else f"SEARCH text occurs {len(hits)} times")
    start = sum(len(line) for line in file_lines[: hits[0]])
    return start, start + sum(len(line) for line in file_lines[hits[0] : hits[0] + len(wanted)])


def apply_edits(repo, edits):
    """Apply the edits in order. Returns a log of what was done; raises EditError at the first edit that fails."""
    log = []
    for number, edit in enumerate(edits, 1):
        target = Path(repo) / edit.path
        if not edit.search:
            if target.exists() and target.read_text().strip():
                raise EditError(f"Edit {number} ({edit.path}): empty SEARCH, but the file already exists")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(edit.replace)
            log.append(f"edit {number}: created {edit.path}")
            continue
        if not target.exists():
            raise EditError(f"Edit {number} ({edit.path}): file does not exist")
        content = target.read_text()
        try:
            start, end = _find(content, edit.search)
        except EditError as e:
            raise EditError(f"Edit {number} ({edit.path}): {e}") from None
        target.write_text(content[:start] + edit.replace + content[end:])
        log.append(f"edit {number}: {edit.path} lines {content[:start].count(chr(10)) + 1}+")
    return log


def edits_from_diff(diff_text):
    """Convert a unified diff (git format) into SEARCH/REPLACE text, one block per hunk."""
    blocks, path, new_file = [], None, False
    lines = diff_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("diff --git"):
            path, new_file = None, False
        elif line.startswith("new file mode"):
            new_file = True
        elif line.startswith("+++ "):
            path = line[4:].removeprefix("b/")
        elif line.startswith("@@") and path:
            search, replace = [], []
            i += 1
            while i < len(lines) and not lines[i].startswith(("@@", "diff --git")):
                body = lines[i]
                if body.startswith("\\"):
                    pass
                elif body.startswith("-"):
                    search.append(body[1:])
                elif body.startswith("+"):
                    replace.append(body[1:])
                else:
                    search.append(body[1:])
                    replace.append(body[1:])
                i += 1
            if new_file:
                search = []
            blocks.append("\n".join([path, SEARCH, *search, DIVIDER, *replace, REPLACE]))
            continue
        i += 1
    return "\n\n".join(blocks) + "\n"
