# SPDX-License-Identifier: MIT
"""Obsługa plików JSON i atomowy zapis kolejnych odpowiedzi."""

import argparse
import json
import os
import tempfile
from pathlib import Path
from time import monotonic

from . import START
from .input_checks import checked_input
from .planning import solve, time_budget


def main():
    parser = argparse.ArgumentParser(description="Terminarz PZPN")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, help="Lokalny limit czasu całego procesu")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Dane wejściowe i wynik muszą być w różnych plikach.")
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        parser.error(f"{args.input}, wiersz {exc.lineno}, kolumna {exc.colno} – {exc.msg}")
    except (OSError, UnicodeError) as exc:
        parser.error(f"Nie można odczytać {args.input} – {exc}")
    try:
        try:
            data = checked_input(data)
        except ValueError as exc:
            atomic_save(args.output, {"status": "INVALID_INPUT", "reason": str(exc)})
            return
        budget = args.seconds if args.seconds is not None else time_budget(data)
        atomic_save(args.output, {"status": "UNKNOWN"})
        solve(
            data,
            seconds=START + budget - monotonic(),
            on_result=lambda answer: atomic_save(args.output, answer),
        )
    except OSError as exc:
        parser.error(f"Nie można zapisać {args.output} – {exc}")
    except (KeyError, IndexError) as exc:
        parser.error(f"Sprawdź nazwy drużyn, pola reguł i numery kolejek – {exc}")


def atomic_save(path, answer):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", dir=path.parent, delete=False, encoding="utf-8", suffix=".tmp"
        ) as f:
            tmp = f.name
            json.dump(answer, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
