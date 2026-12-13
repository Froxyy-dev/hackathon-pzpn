# SPDX-License-Identifier: MIT
"""Pełne wywołania CLI z innego katalogu niż kod i bez danych organizatora."""

import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from check import validate
from tests.fixtures.leagues import circle
from tests.fixtures.stress import instance

ROOT = Path(__file__).resolve().parents[1]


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


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.source = self.work / "dane ligi.json"
        self.output = self.work / "wyniki" / "sezon.json"

    def run_program(self, *extra, timeout=20):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                ROOT / "solver.py",
                "--input",
                self.source,
                "--output",
                self.output,
                *extra,
            ],
            cwd=self.work,
            text=True,
            capture_output=True,
            timeout=timeout,
        )

    def answer(self, data, *extra, timeout=20):
        self.source.write_text(json.dumps(data), encoding="utf-8")
        self.output.unlink(missing_ok=True)
        result = self.run_program(*extra, timeout=timeout)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(list(self.output.parent.glob("*.tmp")))
        return json.loads(self.output.read_text(encoding="utf-8"))

    def test_conflict_file_excludes_unrelated_security_rule(self):
        data = json.loads((ROOT / "examples/conflict.json").read_text())
        ans = self.answer(data, timeout=10)
        self.assertEqual(ans["status"], "INFEASIBLE_PROVEN")
        self.assertCountEqual(ans["conflict"], ["TV1", "TV2", "TV3", "TV4"])

    def test_zero_seconds_replaces_stale_result(self):
        self.source.write_text('{"teams":["A","B"],"legs":1}')
        self.output.parent.mkdir()
        self.output.write_text('{"status":"INFEASIBLE_PROVEN"}')
        result = self.run_program("--seconds", "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.output.read_text()), {"status": "UNKNOWN"})

    def test_invalid_json_identifies_line(self):
        self.source.write_text('{\n"teams": ]}')
        result = self.run_program()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wiersz 2", result.stderr)
        self.assertFalse(self.output.exists())

        # Błędne pole punktacji powoduje ostrzeżenie walidatora, a nie odrzucenie ligi.
        unscored = self.answer({"teams": ["A", "B", "C", "D"], "scored": None})
        self.assertEqual(unscored["status"], "FEASIBLE")
        cases = [
            ({"teams": ["A", "A"]}, "teams"),
            ({"teams": ["A", None]}, "teams"),
            ({"max_breaks_per_team": None}, "max_breaks_per_team"),
            ({"home_required": [{"id": "H", "team": "A", "rounds": []}]}, "home_required[H]"),
            (
                {"security_groups": [{"id": "G", "teams": ["A", "B", "A"], "max_home": 1}]},
                "security_groups[G]",
            ),
            (
                {
                    "teams": ["A", "B", "C", "D"],
                    "scored": ["K23"],
                    "mode": "in_season",
                    "played_rounds": 1,
                    "previous_schedule": None,
                },
                "previous_schedule",
            ),
            ({"tv_picks": None}, "tv_picks"),
            ({"tv_picks": [{"id": "T7", "teams": ["A", "B"], "round": 0}]}, "tv_picks[T7]"),
            ({"security_pairs": [{"id": "S1", "teams": ["A", "X"]}]}, "security_pairs[S1]"),
        ]
        for change, field in cases:
            with self.subTest(change=change):
                answer = self.answer({"teams": ["A", "B"], **change})
                self.assertEqual(answer["status"], "INVALID_INPUT")
                self.assertIn(field, answer["reason"])

    def test_k3_time_and_quality(self):
        # Czas obejmuje start interpretera, odczyt danych i zapis całego sezonu.
        data, _ = instance("K3", 45)
        ans = self.answer(data, timeout=10)
        self.assertEqual(ans["status"], "FEASIBLE")
        self.assertEqual(validate(data, ans["matches"])["breaks"], 66)

    def test_moving_a_single_broadcast_changes_feasibility(self):
        rng = random.Random(2026)
        for size in (8, 10, 12, 14, 16):
            for legs in (1, 2):
                for sample in range(3):
                    yes, no, witness = make_pair(rng, size, legs)
                    validate(yes, witness)
                    cases = [(yes, "FEASIBLE"), (no, "INFEASIBLE_PROVEN")]
                    rng.shuffle(cases)
                    for data, status in cases:
                        with self.subTest(
                            seed=2026, size=size, legs=legs, sample=sample, status=status
                        ):
                            ans = self.answer(data, timeout=10 if size == 8 else 60)
                            self.assertEqual(ans["status"], status)
                            if status == "FEASIBLE":
                                validate(data, ans["matches"])
