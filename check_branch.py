"""Check that a branch behaves exactly like another one (default: baseline), with the same gate the pipeline uses.

    python check_branch.py --repo <smolagents> --branch hand [--against baseline]

Used to confirm that the hand-refactored starting version preserves behavior after merging the team's patterns.
"""

import argparse
from pathlib import Path

from pipeline.common import ROOT, git, write_json
from pipeline.gate import evaluate, prepare_reference


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--branch", required=True)
    ap.add_argument("--against", default="baseline")
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "_reference")
    args = ap.parse_args()
    repo = args.repo.resolve()
    start = git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    prepare_reference(repo, args.against, args.out / args.against)
    prepare_reference(repo, args.branch, args.out / args.branch)
    git(repo, "checkout", "-q", "--force", start)
    ev = evaluate(args.out / args.against, args.out / args.branch, {"import_ok": True})
    write_json(args.out / f"check_{args.branch}_vs_{args.against}.json", ev)
    print({k: v for k, v in ev.items() if k != "feedback"})
    print(ev["feedback"] or "Behavior identical.")


if __name__ == "__main__":
    main()
