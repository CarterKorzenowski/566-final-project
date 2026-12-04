"""Shared helpers: paths, git, subprocess, and small file utilities."""

import json
import os
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # the final-pipeline folder
TOOLS = ROOT / "tools"
PACKAGE = "src/smolagents"

GIT_ID = ["-c", "user.name=CIS566-Pipeline", "-c", "user.email=cis566-pipeline@example.invalid"]


def git(repo, *args, check=True):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def commit_all(repo, message):
    git(repo, "add", "-A", "src", "tests")
    git(repo, *GIT_ID, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def reset_to(repo, ref):
    git(repo, "reset", "-q", "--hard", ref)
    git(repo, "clean", "-qfd", "src", "tests")


def venv_python(repo):
    return str(Path(repo) / ".venv" / "bin" / "python")


def run(cmd, cwd=None, env=None, timeout=None):
    """Run a command and return (returncode, combined output, seconds)."""
    full_env = os.environ | {"PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"} | (env or {})
    start = time.time()
    try:
        result = subprocess.run(
            [str(c) for c in cmd], cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode, result.stdout + result.stderr, time.time() - start
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return -1, out + f"\nTIMEOUT after {timeout}s", time.time() - start


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=1, default=str) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text())


def log(message):
    print(time.strftime("[%H:%M:%S] ") + message, flush=True)
