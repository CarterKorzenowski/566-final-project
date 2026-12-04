"""Summarize the targeted-test junit files written by run_targeted.sh into a Markdown table.
Usage: summarize.py <results_dir> [<out.md>]"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


VERSIONS = ["baseline", "R1", "R1b", "R2a1", "R2a2", "R3", "R4a1", "R4a2", "R4s", "R5", "R7"]


def load(path):
    rows = []
    for case in ET.parse(path).iter("testcase"):
        markers = next((p.get("value") for p in case.iter("property") if p.get("name") == "markers"), "")
        failed = any(child.tag in ("failure", "error") for child in case)
        rows.append({"name": case.get("name"), "markers": set(markers.split(",")), "failed": failed})
    return rows


def main(results_dir, out=None):
    results = {v: load(Path(results_dir) / f"{v}.xml") for v in VERSIONS}
    lines = [
        "| Version | Tests | Public failures | Seam failures | Failing tests |",
        "|---|---|---|---|---|",
    ]
    for version, rows in results.items():
        failed = [r for r in rows if r["failed"]]
        public = sum("public" in r["markers"] for r in failed)
        seam = sum("seam" in r["markers"] for r in failed)
        names = ", ".join(sorted({r["name"].split("[")[0] for r in failed})) or "none"
        lines.append(f"| {version} | {len(rows) - len(failed)}/{len(rows)} | {public} | {seam} | {names} |")
    text = "\n".join(lines) + "\n"
    if out:
        Path(out).write_text(text)
    print(text)


if __name__ == "__main__":
    main(*sys.argv[1:])
