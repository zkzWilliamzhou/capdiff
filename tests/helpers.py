"""Shared subprocess helpers for capdiff end-to-end tests."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cli(root, *args, extra_env=None, timeout=90):
    env = os.environ.copy()
    env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "capdiff", "--root", root] + list(args),
        cwd=root, env=env, capture_output=True, text=True, timeout=timeout,
    )


def write_script(root, name, body):
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(body)
    return path


def fresh_root():
    return tempfile.TemporaryDirectory(prefix="capdiff-test-")


def read_json(path):
    import json
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)
