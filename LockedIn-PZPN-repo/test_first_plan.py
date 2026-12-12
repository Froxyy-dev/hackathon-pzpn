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
                with self.subTest(seed=seed, budget=budget), patch("solver.planning.Season") as model:
                    with self.assertRaises(Published):
                        solve(data,budget,capture)
                    model.assert_not_called()


class SparseTest(unittest.TestCase):
    def test_components_and_mirror(self):
        from solver import sparse_circle
        from time import monotonic
        from verify_sparse import transposed
        for n, seed in ((16,95000),(20,95001),(24,95003)):
            data, _ = transposed(seed,n)
            first = sparse_circle(data,monotonic()+1)
            self.assertTrue(first)
            measure(data,first)
            self.assertEqual(first, sparse_circle(data,monotonic()+1))
            self.assertIsNone(sparse_circle(data,monotonic()-1))

    def test_inconsistent_tv_is_not_a_proof(self):
        from solver import sparse_circle
        from time import monotonic
        from verify_sparse import transposed
        data, _ = transposed(95000,16)
        pick = data["tv_picks"][0]
        data["tv_picks"].append(dict(pick,id="other",round=1+pick["round"]%15))
        self.assertIsNone(sparse_circle(data,monotonic()+1))
