# SPDX-License-Identifier: MIT
"""Obsługa plików JSON i atomowy zapis kolejnych odpowiedzi."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from time import monotonic

from . import START
from .planning import solve, time_budget


def main():
    parser = argparse.ArgumentParser(description="Terminarz PZPN")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, help="Lokalny limit czasu całego procesu")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    budget = args.seconds if args.seconds is not None else time_budget(data)
    atomic_save(args.output, {"status": "UNKNOWN"})
    solve(data, seconds=START+budget-monotonic(), on_result=lambda a: atomic_save(args.output, a))


def atomic_save(path, answer):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                         encoding="utf-8", suffix=".tmp") as f:
            tmp = f.name
            json.dump(answer, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
