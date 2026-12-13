"""Plan zapasowy nie może zmienić historii ani nadpisać lepszego rozwiązania."""

import unittest
from time import monotonic
from unittest.mock import patch

from kolejka import solve
from kolejka.repairs import remap_rounds
from tests.fixtures.leagues import generate, measure


class RemapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.witness = generate("K23", 25, 106001)

    def test_remap_cost_and_history(self):
        cost, answer = remap_rounds(self.data, monotonic() + 1)
        self.assertEqual(cost, measure(self.data, answer["matches"]))
        self.assertIsNone(remap_rounds(self.data, monotonic() - 1))

    def test_inconsistent_rounds(self):
        games = self.data["previous_schedule"]

        def pick(t, number, target):
            game = [g for g in games if g["round"] == t][number]
            return dict(teams=[game["home"], game["away"]], round=target)

        for picks in (
            [pick(7, 0, 9), pick(8, 0, 9)],
            [pick(9, 0, 7), pick(9, 1, 8)],
            [pick(6, 0, 7)],
            [pick(7, 0, 6)],
        ):
            data = dict(self.data, new_tv_picks=picks)
            self.assertIsNone(remap_rounds(data, monotonic() + 1))

    def test_save_before_full_model(self):
        class Saved(Exception):
            pass

        def stop(answer):
            measure(self.data, answer["matches"])
            raise Saved

        for dates in (None, (0, [])):
            with (
                patch("kolejka.repairs.repair_dates", return_value=dates),
                patch(
                    "kolejka.repairs.Season", side_effect=AssertionError("za wczesny pełny model")
                ),
            ):
                if dates:
                    # Poprawny plan o koszcie większym od dolnej granicy.
                    ready = (
                        measure(self.data, self.witness),
                        dict(status="FEASIBLE", matches=self.witness),
                    )
                    with (
                        patch("kolejka.repairs.orient_plan", return_value=ready),
                        self.assertRaises(Saved),
                    ):
                        solve(self.data, 4, stop)
                else:
                    with self.assertRaises(Saved):
                        solve(self.data, 4, stop)

    def test_retry_generator(self):
        data, games = generate("K23", 25, 105028)
        self.assertGreater(measure(data, games), 0)
