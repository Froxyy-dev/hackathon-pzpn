"""Regresja K3 z różnymi budżetami. Sprawdź zapis jeszcze przed budową Season."""
import unittest
from unittest.mock import patch

from solver import solve
from stress import dense_instance, measure


class FirstPlanTest(unittest.TestCase):
    def test_permuted_circle_before_cp(self):
        class Published(Exception):
            pass

        for seed in (15042,17011):
            data, witness = dense_instance("K3",seed,24)
            def capture(answer):
                self.assertLessEqual(measure(data,answer["matches"]),measure(data,witness))
                raise Published

            for budget in (3,18.5):
                with self.subTest(seed=seed, budget=budget), patch("solver.Season") as model:
                    with self.assertRaises(Published):
                        solve(data,budget,capture)
                    model.assert_not_called()
