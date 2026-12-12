#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Test offline na 30 parach nowych instancji ligi (60 uruchomień solvera).

Uruchom `python verify_fresh.py` lub powtórz serię przez `python verify_fresh.py --seed 2026`.
Obok skryptu umieść solver.py, pakiet solver/, check.py i katalog pzpn2026/validator od organizatora.
Test wymaga zainstalowanych zależności solvera. Nie czyta publicznych testów ani
plików z odpowiedziami. Sprawdza wykonalność, bez oceny optymalności i minimalności
konfliktów.
"""

import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from pzpn2026.validator import JsonFileError, load_json, validate

ROOT = Path(__file__).resolve().parent
SIZES = (8, 10, 12, 14, 16)
SAT = "FEASIBLE"
UNSAT = "INFEASIBLE_PROVEN"


def circle(teams, legs):
    """Metoda kołowa. Ostatni klub jest nieruchomy, pozostałe obracają się."""
    n = len(teams)
    r = n - 1
    games = []
    for t in range(r):
        for d in range(n // 2):
            a = (t + d) % r
            b = (t - d) % r if d else r
            reverse = d % 2 == 0 if d else t % 2 == 1
            if reverse:
                a, b = b, a
            games.append({"round": t + 1, "home": teams[a], "away": teams[b]})
    if legs == 2:
        games += [{"round": g["round"] + r, "home": g["away"], "away": g["home"]}
                  for g in games]
    return games


def make_pair(rng, n, legs):
    """Dwa wejścia różnią się wyłącznie numerem kolejki jednego meczu TV."""
    teams = [f"Klub-{x:012x}" for x in rng.sample(range(2**48), n)]
    games = circle(teams, legs)
    rng.shuffle(teams)
    r = n - 1
    source, target = rng.sample(range(1, r + 1), 2)
    fixed = [g for g in games if g["round"] == source]
    moved = rng.choice(fixed)

    # Nie zajmujemy dodatkowo żadnej z tych kolejek ani ich lustrzanych rewanżów.
    # Wybieramy każdą dodatkową parę najwyżej raz i losujemy rundę jej meczu.
    others = [g for g in games if g["round"] <= r and g["round"] not in (source, target)]
    for g in rng.sample(others, rng.randint(2, n // 2)):
        if legs == 2 and rng.randrange(2):
            g = {"round": g["round"] + r, "home": g["away"], "away": g["home"]}
        fixed.append(g)

    rng.shuffle(fixed)
    picks = []
    for g, token in zip(fixed, rng.sample(range(2**48), len(fixed))):
        pair = [g["home"], g["away"]]
        rng.shuffle(pair)
        pick = {"id": f"TV-{token:012x}", "teams": pair, "round": g["round"]}
        if g is not moved and rng.randrange(2):
            pick["home"] = g["home"]
        picks.append(pick)

    # H2 wymusza grę dwóch wolnych klubów ze sobą w kolejce źródłowej.
    # Po przeniesieniu TV wymaga tego samego spotkania w innej kolejce tej
    # samej rundy. H3 wyklucza powtórkę, a przy dwóch rundach obowiązuje też
    # lustro K1, więc rewanż musi wypaść w drugiej rundzie.
    other_picks = picks.copy()
    i = fixed.index(moved)
    other_picks[i] = dict(picks[i], round=target)
    feasible = {"teams": teams, "legs": legs, "tv_picks": picks}
    return feasible, dict(feasible, tv_picks=other_picks), games


def run_solver(data):
    """Nowy proces i katalog dla każdej próby. Wzorzec pozostaje w pamięci testu."""
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in ("solver.py", "check.py"):
            shutil.copyfile(ROOT / name, work / name)
        (work / "solver").mkdir()
        for module in (ROOT / "solver").glob("*.py"):
            shutil.copyfile(module, work / "solver" / module.name)
        (work / "input.json").write_text(json.dumps(data), encoding="utf-8")
        subprocess.run(
            [sys.executable, "-B", "solver.py", "--input", "input.json", "--output", "result.json"],
            cwd=work, stdin=subprocess.DEVNULL, check=True, timeout=65,
        )
        return load_json(work / "result.json")


def check(data, answer, status):
    # Walidator sam sprawdza terminarze. Dowód niewykonalności wynika z konstrukcji
    # w make_pair, więc tylko dla tego statusu przekazujemy oczekiwaną odpowiedź.
    expected = {"status": UNSAT} if status == UNSAT else None
    report = validate(data, answer, expected)
    if report["reported_status"] != status or report["verdict"] != "PASS" or report["warnings"]:
        raise ValueError(f"Oczekiwano {status}. Raport jury: {report}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, help="ziarno generatora, domyślnie losowe")
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else random.getrandbits(64)
    rng = random.Random(seed)
    print(f"Powtórzenie serii: python verify_fresh.py --seed {seed}", flush=True)
    passed = 0
    for n in SIZES:
        for legs in (1, 2):
            for sample in range(1, 4):
                yes, no, games = make_pair(rng, n, legs)
                stage = "terminarz wzorcowy"
                try:
                    check(yes, {"status": SAT, "matches": games}, SAT)
                    cases = [(yes, SAT), (no, UNSAT)]
                    rng.shuffle(cases)
                    for data, stage in cases:
                        check(data, run_solver(data), stage)
                        passed += 1
                except (JsonFileError, ValueError, OSError, subprocess.SubprocessError) as exc:
                    sys.exit(f"Błąd dla n={n}, legs={legs}, para={sample}, {stage}: {exc}")
            print(f"n={n}, legs={legs} — zaliczono 3 pary", flush=True)
    print(f"Zaliczono {passed}/60 prób (30 wykonalnych, 30 sprzecznych).")


if __name__ == "__main__":
    main()
