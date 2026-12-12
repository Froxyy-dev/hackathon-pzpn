#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Powtórz lokalne sprawdzenie projektu. Wygenerowane wyniki zapisuj tylko w out/."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(*args):
    print("\n→ python", *args, flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="Rozwiąż testy jawne od nowa, sprawdź też 225 permutacji.")
    args = parser.parse_args()
    run("-m", "unittest", "-q")
    run("verify_small.py")
    run("verify_fresh.py")
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    # Nowy katalog wyklucza odczyt odpowiedzi z wcześniejszego uruchomienia.
    folder = Path(tempfile.mkdtemp(dir=out, prefix="verify-")).relative_to(ROOT)
    answers = "results"
    if args.full:
        answers = str(folder / "public")
        run("batch.py", "pzpn2026/tests", answers)
    report = folder / "report.json"
    run("score_public.py", "pzpn2026", answers, "--report", str(report))
    scores = json.loads((ROOT / report).read_text(encoding="utf-8"))
    if (scores["base_passed"], scores["passed"], scores["points"]) != (5, 45, 195):
        raise SystemExit("Wykryto zmianę wyniku. Szczegóły w " + str(report))
    if args.full:
        run("shuffle_tests.py", "pzpn2026", "--seeds", "5")
    print("\nWszystkie kontrole zakończone powodzeniem. Raport w", report)


if __name__ == "__main__":
    main()
