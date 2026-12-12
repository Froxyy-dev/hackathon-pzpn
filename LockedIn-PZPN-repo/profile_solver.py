# SPDX-License-Identifier: MIT
"""Zmierz pierwszy zapis, wynik końcowy i koszt kontroli gotowego planu."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
import sys
from time import monotonic

from check import validate
from solver import solve


def measure(data):
    saved = []
    start = monotonic()

    def record(answer):
        if answer["status"] == "FEASIBLE":
            saved.append((monotonic() - start, answer))

    result = solve(data, on_result=record)
    total = monotonic() - start
    if not saved:
        return [result["status"], 0, None, round(total, 4), None, None, None]
    first, initial = saved[0]
    if result != saved[-1][1]:
        raise ValueError("Ostatni zapis różni się od zwróconego wyniku")

    def cost(answer):
        metrics = validate(data, answer["matches"])
        if data.get("mode") != "in_season":
            return metrics["breaks"]
        current = {(g["round"], g["home"], g["away"]) for g in answer["matches"]}
        return sum((g["round"], g["home"], g["away"]) not in current
                   for g in data["previous_schedule"])

    # Kontrolę mierzymy osobno po zakończeniu solvera, bez odczytu pliku.
    samples = []
    for _ in range(25):
        before = monotonic()
        validate(data, result["matches"])
        samples.append((monotonic() - before) * 1000)
    return [result["status"], len(saved), round(first, 4), round(total, 4),
            cost(initial), cost(result), round(median(samples), 3)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("inputs", nargs="+", type=Path)
    args = cli.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["input", "status", "saves", "first_s", "total_s",
                  "first_cost", "final_cost", "validate_ms"])
    for path in args.inputs:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        out.writerow([path.name, *measure(data)])
        sys.stdout.flush()
