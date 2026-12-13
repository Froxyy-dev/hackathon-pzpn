# SPDX-License-Identifier: MIT
"""Rozwiąż lokalne pliki z testami, zachowując strukturę katalogów."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from time import monotonic, time

from check import validate


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tests", type=Path)
    cli.add_argument("results", type=Path)
    args = cli.parse_args()
    source = args.tests.resolve()
    dest = args.results.resolve()
    if not source.is_dir() or dest == source or dest in source.parents:
        cli.error("Podaj katalog testów i osobny katalog wyników.")
    paths = sorted(p for p in source.rglob("*.json") if dest not in p.parents)
    if any(p.name.endswith(".input.json") for p in paths):
        paths = [p for p in paths if p.name.endswith(".input.json")]
    solver = Path(__file__).with_name("solver.py")
    done = failed = 0
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict) or "teams" not in data or "legs" not in data:
                continue
            started_at, t = time(), monotonic()
            limit = 10 if len(data["teams"]) <= 8 else 60
            if {"K3", "K4", "K23"}.intersection(data.get("scored", [])):
                limit = 20
            out = dest / path.relative_to(source)
            if out.name.endswith(".input.json"):
                out = out.with_name(out.name.removesuffix(".input.json") + ".output.json")
            out.parent.mkdir(exist_ok=True, parents=True)
            try:
                subprocess.run(
                    [sys.executable, solver, "--input", path, "--output", out],
                    timeout=limit,
                    check=True,
                )
            except subprocess.TimeoutExpired:
                print("Limit czasu, odczyt ostatniego wyniku", file=sys.stderr)
                if not out.exists() or out.stat().st_mtime < started_at:
                    raise ValueError("Brak nowego wyniku po upływie czasu")
            elapsed = monotonic() - t
            answer = json.loads(out.read_text(encoding="utf-8"))
            status = answer["status"]
            detail = (
                validate(data, answer["matches"])
                if status == "FEASIBLE"
                else answer.get("conflict", [])
            )
            print(path.relative_to(source), status, f"{elapsed:.3f} s", detail, flush=True)
            done += 1
            if status == "UNKNOWN":
                failed += 1
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            print(f"Błąd w {path} – {exc}", file=sys.stderr)
            failed += 1
    print(f"Zapisano {done} odpowiedzi. Błędy i UNKNOWN łącznie {failed}.")
    return int(failed > 0 or done == 0)


if __name__ == "__main__":
    sys.exit(main())
