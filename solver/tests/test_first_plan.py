"""Regresja K3 z różnymi budżetami. Sprawdź zapis jeszcze przed budową Season."""

import unittest
from unittest.mock import patch

from kolejka import solve
from tests.fixtures.leagues import measure
from tests.fixtures.stress import dense_instance


class FirstPlanTest(unittest.TestCase):
    def test_minimum_from_groups_ends_before_full_model(self):
        from tests.fixtures.leagues import circle

        names = [str(i) for i in range(16)]
        data = dict(teams=names, legs=1, scored=["K3"])
        plan = circle(names, 1)
        with (
            patch("kolejka.planning.construct_schedule", return_value=(plan, "groups")),
            patch("kolejka.planning.Season", side_effect=AssertionError),
        ):
            result = solve(data, 18.5)
        self.assertEqual(result["penalties"]["breaks"], 14)

    def test_minimum_after_host_change_ends_before_full_model(self):
        from tests.fixtures.leagues import circle

        names = [str(i) for i in range(16)]
        data = dict(teams=names, legs=1, scored=["K3"])
        best = circle(names, 1)
        plan = best.copy()
        game = best[0]
        plan[0] = dict(game, home=game["away"], away=game["home"])
        costs = []
        with (
            patch("kolejka.planning.construct_schedule", return_value=(plan, "sparse_circle")),
            patch("kolejka.planning.orient_dates", return_value=best),
            patch("kolejka.planning.Season", side_effect=AssertionError),
        ):
            solve(data, 18.5, lambda answer: costs.append(answer["penalties"]["breaks"]))
        self.assertEqual(len(costs), 2)
        self.assertGreater(costs[0], costs[1])
        self.assertEqual(costs[1], 14)

    def test_exact_attempt_keeps_plan_if_no_improvement(self):
        from kolejka.k3 import K3Quality
        from tests.fixtures.leagues import circle

        names = [str(i) for i in range(16)]
        plan = circle(names, 1)
        game = plan[0]
        plan[0] = dict(game, home=game["away"], away=game["home"])
        pick = dict(id="tv", teams=[game["home"], game["away"]], round=1)
        data = dict(teams=names, legs=1, scored=["K3"], tv_picks=[pick])
        for method, seconds, extra, expected in [
            ("groups", 18.5, [], True),
            ("sparse_circle", 18.5, [], True),
            ("permuted_circle", 18.5, [], True),
            ("groups", 18.5, [dict(id="B", team=plan[0]["away"], rounds=[1])], False),
            ("groups", 5, [], False),
        ]:
            with self.subTest(method=method, seconds=seconds, extra=extra):
                saved = []
                with (
                    patch("kolejka.planning.construct_schedule", return_value=(plan, method)),
                    patch("kolejka.planning.orient_dates", return_value=None),
                    patch.object(K3Quality, "paired_start", return_value=False) as attempt,
                    patch.object(K3Quality, "bounded_start", return_value=False),
                    patch.object(K3Quality, "improve", return_value=None),
                ):
                    result = solve(dict(data, home_forbidden=extra), seconds, saved.append)
                self.assertEqual(attempt.called, expected)
                self.assertEqual(saved, [result])
                self.assertEqual(result["matches"], plan)

    def test_permuted_circle_before_cp(self):
        class Published(Exception):
            pass

        for seed in (15042, 17011):
            data, witness = dense_instance("K3", seed, 24)

            def capture(answer):
                self.assertLessEqual(measure(data, answer["matches"]), measure(data, witness))
                raise Published

            for budget in (3, 18.5):
                with (
                    self.subTest(seed=seed, budget=budget),
                    patch("kolejka.planning.Season") as model,
                ):
                    with self.assertRaises(Published):
                        solve(data, budget, capture)
                    model.assert_not_called()


class SparseTest(unittest.TestCase):
    def test_components_and_mirror(self):
        from time import monotonic

        from kolejka.circle import sparse_circle
        from tests.fixtures.sparse import transposed

        for n, seed in ((16, 95000), (20, 95001), (24, 95003)):
            data, _ = transposed(seed, n)
            first = sparse_circle(data, monotonic() + 1)
            self.assertTrue(first)
            measure(data, first)
            self.assertEqual(first, sparse_circle(data, monotonic() + 1))
            self.assertIsNone(sparse_circle(data, monotonic() - 1))

    def test_inconsistent_tv_is_not_a_proof(self):
        from time import monotonic

        from kolejka.circle import sparse_circle
        from tests.fixtures.sparse import transposed

        data, _ = transposed(95000, 16)
        pick = data["tv_picks"][0]
        data["tv_picks"].append(dict(pick, id="other", round=1 + pick["round"] % 15))
        self.assertIsNone(sparse_circle(data, monotonic() + 1))


class FirstPlanMeasurementTest(unittest.TestCase):
    def test_measurement_keeps_budget_and_stops_before_improvement(self):
        from tests.fixtures.optimal_roles import first_plan, optimal

        data, games = optimal(16, 123, 2, 16, reverse=True)

        def publish_once(problem, seconds, publish):
            self.assertIs(problem, data)
            self.assertEqual(seconds, 18.5)
            publish(dict(status="FEASIBLE", matches=games))
            self.fail("Pomiar miał się skończyć po pierwszym zapisie")

        elapsed, cost = first_plan(publish_once, data, 18.5)
        self.assertGreaterEqual(elapsed, 0)
        self.assertEqual(cost, 42)

    def test_missing_or_unproven_plan_is_a_failure(self):
        from tests.fixtures.optimal_roles import first_plan

        with self.assertRaisesRegex(ValueError, "Brak pierwszego zapisu"):
            first_plan(lambda *args: None, {}, 1)
        with self.assertRaisesRegex(ValueError, "UNKNOWN"):
            first_plan(lambda data, seconds, publish: publish(dict(status="UNKNOWN")), {}, 1)
