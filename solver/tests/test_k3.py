from time import monotonic

from check import validate
from kolejka.k3 import K3Quality
from kolejka.model import Season
from kolejka.quality import Quality
from tests.helpers import ScheduleTest, case, tv


class K3Tests(ScheduleTest):
    def test_break_windows_match_all_admissible_phases(self):
        from itertools import product

        from ortools.sat.python import cp_model as cp

        for known in (
            [],
            [(2, 1)],
            [(0, 0), (5, 1)],
            [(1, 0), (3, 0), (4, 1)],
            [(0, 0), (2, 1), (5, 0)],
        ):
            bound = sum(a != b for (_, a), (_, b) in zip(known, known[1:]))
            for limit in range(5):
                model = cp.CpModel()
                phase = [model.new_bool_var("") for _ in range(6)]
                flags = [model.new_bool_var("") for _ in range(5)]
                for t, val in known:
                    model.add(phase[t] == val)
                for a, b, change in zip(phase, phase[1:], flags):
                    model.add_bool_xor([a, b, ~change])
                K3Quality.limit_breaks(model, flags, known, bound, limit)
                seen = set()

                class Collect(cp.CpSolverSolutionCallback):
                    def on_solution_callback(self):
                        seen.add(tuple(self.value(v) for v in phase))

                solver = cp.CpSolver()
                solver.parameters.enumerate_all_solutions = True
                solver.parameters.num_search_workers = 1
                solver.solve(model, Collect())
                expected = {
                    p
                    for p in product((0, 1), repeat=6)
                    if all(p[t] == v for t, v in known)
                    and sum(a != b for a, b in zip(p, p[1:])) <= max(bound, limit)
                }
                self.assertEqual(seen, expected, (known, limit))

    def test_unresolved_lower_limit_keeps_optimization_open(self):
        from unittest.mock import patch

        from ortools.sat.python import cp_model as cp

        for first, can_stop in ((cp.UNKNOWN, False), (cp.INFEASIBLE, True)):
            with self.subTest(first=first):
                quality = Quality(Season(case(scored=["K3"])), self.fail)
                quality.best = (6, 12)
                with (
                    patch.object(quality, "target", side_effect=[first, cp.FEASIBLE]) as target,
                    patch.object(quality, "retry_order", return_value=cp.UNKNOWN) as retry,
                ):
                    self.assertEqual(quality.try_break_limits(0, monotonic() + 10), can_stop)
                    self.assertEqual(
                        [call.kwargs["slack"] for call in target.call_args_list], [0, 2]
                    )
                    self.assertEqual(retry.call_count, 2 if first == cp.UNKNOWN else 0)

    def test_break_limit_retry_stops_at_first_decision(self):
        from unittest.mock import patch

        from ortools.sat.python import cp_model as cp

        quality = Quality(Season(case(scored=["K3"])), self.fail)
        with patch.object(quality, "retry_order", return_value=cp.FEASIBLE) as retry:
            self.assertEqual(quality.retry_break_limit(2, monotonic() + 10), cp.FEASIBLE)
            retry.assert_called_once()
            self.assertEqual(quality.retry_break_limit(2, monotonic()), cp.UNKNOWN)
            retry.assert_called_once()

    def test_k3_role_search_keeps_dates_and_improves_first_plan(self):
        from unittest.mock import patch

        from tests.fixtures.leagues import circle

        data = case(teams=list("ABCDEFGHIJKLMNOP"), scored=["K3"])
        optimum = circle(data["teams"], 1)
        first = [g.copy() for g in optimum]
        game = first[10]
        game["home"], game["away"] = game["away"], game["home"]
        answers = []
        quality = Quality(Season(data), answers.append)
        quality.consider(first)
        with patch.object(quality, "reorient", return_value=optimum) as orient:
            quality.improve(monotonic() + 4)
            orient.assert_called_once()
            self.assertEqual(orient.call_args.args[0], first)
        quality.consider(first)
        self.assertEqual([a["penalties"]["breaks"] for a in answers], [18, 14])

        def dates(games):
            return {frozenset((g["home"], g["away"])): g["round"] for g in games}

        actual = quality.reorient(first, monotonic() + 2)
        self.assertIsNotNone(actual)
        self.assertEqual(dates(actual), dates(first))
        validate(data, actual)

    def test_k3_club_limits_include_slack_for_forced_breaks(self):
        data = case(teams=list("ABCDEFGHIJKLMNOPQRST"), scored=["K3"])
        quality = K3Quality(Season(data), self.fail)
        bounds = [0, 1, 2, 4] + [0] * 16
        limits = quality.start_limits(bounds, monotonic() + 3, False, set())
        self.assertEqual(limits[-1][0][:4], [2, 2, 3, 5])
        self.assertLess(limits[-2][1], 1)

    def test_forced_start_can_return_to_previous_phase(self):
        # Pierwsze trzy mecze u siebie wymuszają dwie przerwy. Ustalony
        # ciąg HHHAAAH zawiera jeszcze dwie, ponad limit trzech.
        data = case(scored=["K3"], home_required=[dict(id="h", team="A", rounds=[1, 2, 3])])
        season = Season(data)
        for t, role in enumerate("HHHAAAH"):
            season.model.add(season.h[0][t] == int(role == "H"))
        answers = []
        quality = K3Quality(season, answers.append)
        self.assertEqual(quality.forced_breaks()[0], 2)
        self.assertFalse(quality.bounded_start(monotonic() + 1))
        self.assertTrue(quality.forced_start(monotonic() + 1))
        self.assertEqual(len(answers), 1)
        validate(data, answers[0]["matches"])

    def test_failed_forced_start_does_not_report_league_conflict(self):
        data = case(scored=["K3"])
        season = Season(data)
        for t, role in enumerate("HHHAAAH"):
            season.model.add(season.h[0][t] == int(role == "H"))
        answers = []
        quality = K3Quality(season, answers.append)
        self.assertFalse(quality.forced_start(monotonic() + 1))
        self.assertFalse(answers)
        self.assertTrue(quality.open_start(monotonic() + 2))
        validate(data, answers[0]["matches"])

    def test_paired_second_attempt_preserves_base_model(self):
        from tests.fixtures.leagues import circle

        # Zamiana pierwszych dwóch kolejek koła daje D, E, F i G po dwie
        # przerwy. Ustal role w samym modelu, aby sprawdzić oba limity.
        data = case(teams=list("DEFGABCH"), scored=["K3"])
        season = Season(data)
        for g in circle(list("ABCDEFGH"), 1):
            t = g["round"]
            index = 2 - t if t <= 2 else t - 1
            season.model.add(season.h[season.idx[g["home"]]][index] == 1)
        answers = []
        quality = K3Quality(season, answers.append)
        self.assertFalse(quality.paired_start(monotonic() + 1, flexible_clubs=0))
        self.assertFalse(quality.paired_start(monotonic() + 1))
        self.assertEqual(answers, [])
        self.assertTrue(quality.paired_start(monotonic() + 1, flexible_clubs=quality.x.n // 2))
        self.assertEqual(validate(data, answers[0]["matches"])["breaks"], 10)

    def test_paired_start_handles_both_ends_and_mirror(self):
        from tests.fixtures.leagues import circle

        teams = list("ABCDEFGH")
        for legs in (1, 2):
            for reverse in (False, True):
                games = circle(teams, legs)
                if reverse:
                    for g in games:
                        g["round"] = 7 * legs + 1 - g["round"]
                picks = [
                    tv(str(i), g["round"], g["home"], g["away"], g["home"])
                    for i, g in enumerate(games)
                ]
                data = case(scored=["K3"], legs=legs, tv_picks=picks)
                answers = []
                quality = K3Quality(Season(data), answers.append)
                self.assertTrue(quality.paired_start(monotonic() + 1))
                self.assertEqual(len(answers), 1)
                cost = validate(data, answers[0]["matches"])["breaks"]
                self.assertEqual(cost, 6 if legs == 1 else 18)

    def test_exact_paired_start_attains_bound_in_both_directions(self):
        from tests.fixtures.leagues import measure
        from tests.fixtures.optimal_roles import optimal

        for legs in (1, 2):
            for reverse in (False, True):
                with self.subTest(legs=legs, reverse=reverse):
                    data, witness = optimal(16, 24, legs, 64, reverse=reverse)
                    answers = []
                    quality = K3Quality(Season(data), answers.append)
                    self.assertTrue(quality.paired_start(monotonic() + 2, flexible_clubs=0))
                    self.assertEqual(len(answers), 1)
                    self.assertEqual(measure(data, answers[0]["matches"]), measure(data, witness))

    def test_phase_order_preserves_fixed_optimal_schedules(self):
        from tests.fixtures.optimal_roles import optimal

        # Nie zostawiamy możliwości wybrania innego dobrego rozwiązania.
        # Każda para, jej termin i gospodarz pochodzą z planu generatora.
        for n in (16, 20, 24):
            for reverse in (False, True):
                with self.subTest(n=n, reverse=reverse):
                    data, witness = optimal(n, 200 + n, 2, n, reverse=reverse)
                    data["tv_picks"] = [
                        tv(str(i), g["round"], g["home"], g["away"], g["home"])
                        for i, g in enumerate(witness)
                        if g["round"] < n
                    ]
                    quality = K3Quality(Season(data), lambda answer: None)
                    self.assertTrue(quality.paired_start(monotonic() + 3, flexible_clubs=0))
                    self.assertCountEqual(quality.matches, witness)

    def test_phase_order_only_applies_to_the_minimum_attempt(self):
        from unittest.mock import patch

        from kolejka.k3 import constrain_phase_order

        with patch("kolejka.k3.constrain_phase_order", wraps=constrain_phase_order) as order:
            for flexible in (2, 0):
                quality = K3Quality(Season(case(scored=["K3"])), lambda answer: None)
                self.assertTrue(quality.paired_start(monotonic() + 2, flexible_clubs=flexible))
                self.assertEqual(order.called, flexible == 0)

    def test_exact_start_retries_other_offset_only_after_timeout(self):
        from unittest.mock import patch

        from ortools.sat.python import cp_model as cp

        for status, retry_until, flexible, attempts in [
            (cp.UNKNOWN, 7.3, 0, 2),
            (cp.UNKNOWN, None, 0, 1),
            (cp.INFEASIBLE, 7.3, 0, 1),
            (cp.UNKNOWN, 7.3, 2, 1),
        ]:
            with self.subTest(status=status, retry=retry_until, flexible=flexible):
                quality = K3Quality(Season(case(scored=["K3"])), self.fail)
                with (
                    patch("kolejka.k3.monotonic", side_effect=[0, 0, 4.5, 4.5]),
                    patch("kolejka.k3.engine") as engine,
                ):
                    engine.return_value.solve.return_value = status
                    self.assertFalse(
                        quality.paired_start(4.5, flexible_clubs=flexible, retry_until=retry_until)
                    )
                    self.assertEqual(engine.call_count, attempts)
                    if attempts == 2:
                        self.assertAlmostEqual(engine.call_args.args[0], 2.8)

    def test_exact_start_budget_counts_distinct_opponents(self):
        from unittest.mock import patch

        from kolejka.planning import solve_k3
        from tests.fixtures.leagues import circle

        for n, count, seconds, bans, budget, retry in [
            (24, 35, 18.5, True, 1.45, None),
            (24, 35, 18.5, False, 4.5, 107.3),
            (24, 36, 18.5, True, 4.5, None),
            (24, 36, 8, False, 2, None),
            (20, 36, 18.5, False, 2.5, 104),
            (24, 35, 15, False, 3.75, 106),
            (20, 40, 15, False, 2.5, 104),
            (20, 41, 18.5, False, 1.45, None),
            (20, 36, 14, False, 1.45, None),
            (20, 36, 18.5, True, 1.45, None),
            (24, 49, 18.5, False, 4.5, None),
        ]:
            with self.subTest(n=n, count=count, seconds=seconds):
                names = [str(i) for i in range(n)]
                picks = [
                    tv(str(i), g["round"], g["home"], g["away"])
                    for i, g in enumerate(circle(names, 1)[:count])
                ]
                # Rewanż pierwszej pary nie zwiększa liczby ustalonych rywali.
                picks.append(tv("return", n, names[-1], names[0]))
                data = case(scored=["K3"], teams=names, legs=2, tv_picks=picks)
                if bans:
                    data["forbidden_match"] = [dict(id="ban", teams=names[:2], rounds=[7])]
                with (
                    patch("kolejka.planning.monotonic", return_value=100),
                    patch.object(K3Quality, "paired_start", return_value=True) as start,
                ):
                    self.assertTrue(solve_k3(Season(data), None, None, 100 + seconds, self.fail))
                    start.assert_called_once_with(100 + budget, flexible_clubs=0, retry_until=retry)

    def test_k3_relaxes_limits_only_after_unsuccessful_attempts(self):
        from unittest.mock import patch

        from kolejka.planning import solve_k3
        from tests.fixtures.leagues import circle

        bans = [dict(id="ban", teams=["0", "1"], rounds=[7])]
        for n, count, seconds, forbidden, attempts in [
            (24, 35, 18.5, [], [0, 4, None, 12]),
            (24, 35, 18.5, bans, [0, None, 12]),
            (24, 36, 18.5, [], [0, None, 12]),
            (20, 20, 18.5, [], [0, None, 10]),
            (24, 24, 7, [], [None]),
        ]:
            with self.subTest(n=n, count=count, seconds=seconds):
                names = [str(i) for i in range(n)]
                picks = [
                    tv(str(i), g["round"], g["home"], g["away"])
                    for i, g in enumerate(circle(names, 1)[:count])
                ]
                season = Season(
                    case(scored=["K3"], teams=names, tv_picks=picks, forbidden_match=forbidden)
                )
                with (
                    patch("kolejka.planning.monotonic", return_value=100),
                    patch("kolejka.planning.K3Quality") as factory,
                ):
                    quality = factory.return_value
                    quality.prepared = True
                    quality.paired_start.side_effect = [False] * (len(attempts) - 1) + [True]
                    self.assertTrue(solve_k3(season, None, None, 100 + seconds, self.fail))
                    calls = quality.paired_start.call_args_list
                    self.assertEqual([c.kwargs.get("flexible_clubs") for c in calls], attempts)
                    quality.improve.assert_called_once_with(100 + seconds)
                    quality.bounded_start.assert_not_called()

    def test_k3_tighter_plan_stops_before_wider_attempt(self):
        from unittest.mock import patch

        from kolejka.planning import solve_k3

        season = Season(case(scored=["K3"], teams=[str(i) for i in range(24)]))
        with (
            patch("kolejka.planning.monotonic", return_value=100),
            patch("kolejka.planning.K3Quality") as factory,
        ):
            quality = factory.return_value
            quality.paired_start.side_effect = [False, True]
            self.assertTrue(solve_k3(season, None, None, 118.5, self.fail))
            quality.paired_start.assert_called_with(101.45, flexible_clubs=4)
            quality.improve.assert_called_once_with(118.5)

    def test_exact_paired_start_skips_improvement_at_the_lower_bound(self):
        from unittest.mock import patch

        from kolejka.planning import solve_k3
        from tests.fixtures.leagues import measure
        from tests.fixtures.optimal_roles import optimal

        data, _ = optimal(16, 29, 2, 64, reverse=True)
        answers = []
        with patch.object(Quality, "improve", side_effect=AssertionError):
            self.assertTrue(solve_k3(Season(data), None, None, monotonic() + 10, answers.append))
        self.assertEqual(len(answers), 1)
        self.assertEqual(measure(data, answers[0]["matches"]), 42)

    def test_paired_failure_leaves_unrestricted_season_available(self):
        # A ma dwie kolejki u siebie, a B dwie następne z przesunięciem
        # o jeden. Żaden z dwóch podziałów na pary nie może się udać.
        data = case(
            scored=["K3"],
            home_required=[
                dict(id="a", team="A", rounds=[1, 2]),
                dict(id="b", team="B", rounds=[2, 3]),
            ],
        )
        answers = []
        quality = K3Quality(Season(data), answers.append)
        self.assertFalse(quality.paired_start(monotonic() + 1, flexible_clubs=0))
        self.assertFalse(quality.paired_start(monotonic() + 1))
        self.assertEqual(answers, [])
        self.assertTrue(quality.bounded_start(monotonic() + 2))
        validate(data, answers[0]["matches"])
