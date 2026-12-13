from time import monotonic

from kolejka import solve
from kolejka.model import Season
from kolejka.quality import Quality
from kolejka.repairs import repair_hosts
from tests.helpers import ScheduleTest, case, tv


class ConstructionTests(ScheduleTest):
    def test_host_optimum_can_skip_full_search(self):
        from unittest.mock import patch

        from kolejka.host_changes import date_change_bound
        from tests.fixtures.host_changes import generate
        from tests.fixtures.leagues import measure

        data = generate(16, 381000)
        self.assertIsNone(repair_hosts(data))
        with patch("kolejka.repairs.Season", side_effect=AssertionError):
            result = solve(data, seconds=2)
        self.assertLessEqual(measure(data, result["matches"]), date_change_bound(data))

    def test_feasible_roles_are_no_proof(self):
        from unittest.mock import patch

        from kolejka.orientation import cp, orient_plan
        from tests.fixtures.leagues import circle

        data = case(previous_schedule=circle(list("ABCDEFGH"), 1), played_rounds=1)
        with patch("kolejka.orientation.engine") as engine:
            engine.return_value.solve.return_value = cp.FEASIBLE
            self.assertIsNone(orient_plan(data, [], monotonic() + 1, optimal_only=True))
            engine.return_value.value.assert_not_called()

    def test_in_season_never_rebuilds_an_unsupported_season(self):
        from unittest.mock import patch

        data = case(mode="in_season", legs=2, previous_schedule=[{}])
        with (
            patch("kolejka.planning.schedule_season") as build,
            patch("kolejka.planning.repair") as repair,
        ):
            self.assertEqual(solve(data, seconds=1), {"status": "UNKNOWN"})
            build.assert_not_called()
            repair.assert_not_called()

    def test_failed_k3_attempt_restores_rule_switches(self):
        from unittest.mock import patch

        data = case(scored=["K3"], tv_picks=[tv("TV1", 1, "A", "B")])
        models = []

        def no_plan(season, initial, strategy, end, publish):
            models.append(season)
            Quality(season, publish).prepare()
            return False

        def check_fallback(season, end, publish):
            self.assertIsNot(season, models[0])
            self.assertEqual(list(season.gates), ["TV1"])
            self.assertEqual(str(season.model.proto), str(Season(data).model.proto))

        with (
            patch("kolejka.planning.solve_k3", side_effect=no_plan),
            patch("kolejka.planning.hard_search", side_effect=check_fallback) as fallback,
        ):
            self.assertEqual(solve(data, seconds=5), {"status": "UNKNOWN"})
            fallback.assert_called_once()

    def test_k4_valid_plan_is_published_before_generic_search(self):
        from unittest.mock import patch

        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

        data, games = restricted_dates(9, 203, 2)
        saved = []
        with (
            patch("kolejka.planning.construct_schedule", return_value=(games, "restricted_dates")),
            patch("kolejka.planning.hard_search") as fallback,
        ):
            result = solve(data, seconds=1, on_result=saved.append)
            fallback.assert_not_called()
        self.assertEqual(saved, [result])
        self.assertEqual(result["penalties"]["breaks"], measure(data, games))

    def test_even_calendar_union_finds_valid_plan_without_scores(self):
        from unittest.mock import patch

        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import calendar_union

        for n, seed in ((8, 41), (16, 42)):
            with self.subTest(n=n):
                data, witness = calendar_union(n, seed, 3, drop=3)
                self.assertEqual(data["scored"], [])
                self.assertEqual(len(witness), data["legs"] * n * (n - 1) // 2)
                self.assertTrue(all(max(r["rounds"]) < n for r in data["forbidden_match"]))
                with patch("kolejka.planning.hard_search", side_effect=AssertionError):
                    result = solve(data, seconds=4)
                measure(data, result["matches"])

    def test_even_date_cover_reconstructs_pairs_and_rejects_empty_slot(self):
        from itertools import combinations

        from kolejka.even_dates import date_cover

        pairs = list(combinations(range(4), 2))
        banned = [{1, 2}, {0, 2}, {0, 1}, {0, 1}, {0, 2}, {1, 2}]
        self.assertEqual(date_cover(3, pairs, banned, monotonic() + 1), [0, 1, 2, 2, 1, 0])
        self.assertIsNone(date_cover(3, pairs, banned, monotonic() - 1))
        banned[0] = {0, 2}
        self.assertIsNone(date_cover(3, pairs, banned, monotonic() + 1))

    def test_even_stadium_dates_use_reversed_roles_after_seven_rounds(self):
        from kolejka.matchings import restrict_stadium_dates

        data = case(
            legs=2,
            home_required=[dict(id="r", team="A", rounds=[1])],
            home_forbidden=[dict(id="f", team="B", rounds=[8])],
        )
        blocked = {}
        restrict_stadium_dates(data, blocked)
        self.assertEqual(blocked, {frozenset(("A", "B")): {0}})

    def test_k3_restricted_dates_optimize_first_and_retry_feasibility(self):
        from unittest.mock import patch

        from kolejka.even_dates import even_schedule, orient_dates
        from tests.fixtures.k3_dates import restricted_k3
        from tests.fixtures.leagues import measure

        data, _ = restricted_k3(16, 336001, 2, roles=8, broadcasts=12)
        self.assertTrue(any(p["round"] > 15 for p in data["tv_picks"]))
        with patch("kolejka.even_dates.orient_dates", wraps=orient_dates) as orient:
            measure(data, even_schedule(data, monotonic() + 15))
            self.assertTrue(orient.call_args_list[0].kwargs["minimize_breaks"])

        def skip_optimization(*args, minimize_breaks=False):
            if not minimize_breaks:
                return orient_dates(*args)

        with patch("kolejka.even_dates.orient_dates", side_effect=skip_optimization) as orient:
            measure(data, even_schedule(data, monotonic() + 15))
            self.assertEqual(orient.call_count, 2)

    def test_k3_weighted_dates_then_exact_search(self):
        from unittest.mock import patch

        from kolejka.even_dates import even_schedule
        from tests.fixtures.k3_dates import restricted_k3
        from tests.fixtures.leagues import measure

        data, games = restricted_k3(20, 346001, 4, roles=4, broadcasts=5)
        names = data["teams"]
        dates = {
            frozenset((g["home"], g["away"])): g["round"] - 1 for g in games if g["round"] <= 19
        }
        planned = [dates[frozenset((a, b))] for i, a in enumerate(names) for b in names[i + 1 :]]
        for result in (planned, None):
            with (
                patch("kolejka.even_dates.likely_dates", return_value=result) as weighted,
                patch("kolejka.even_dates.supported_dates", return_value=planned) as exact,
            ):
                measure(data, even_schedule(data, monotonic() + 15))
                weighted.assert_called_once()
                self.assertEqual(exact.call_count, int(result is None))
                if result is None:
                    self.assertEqual(weighted.call_args.args[-1], exact.call_args.args[-1])

    def test_k3_restricted_dates_skip_unhandled_rules(self):
        from unittest.mock import patch

        from kolejka.even_dates import even_schedule
        from tests.fixtures.k3_dates import restricted_k3

        data, _ = restricted_k3(16, 336002, 2)
        data["security_pairs"] = [dict(id="s", teams=data["teams"][:2])]
        with patch("kolejka.even_dates.matching_layers", side_effect=AssertionError):
            self.assertIsNone(even_schedule(data, monotonic() + 15))

    def test_even_dates_fall_back_on_conflict_and_other_rules(self):
        from unittest.mock import patch

        from kolejka.even_dates import even_schedule
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import calendar_union

        data, _ = calendar_union(8, 55, 2)
        with patch("kolejka.even_dates.orient_dates", return_value=None):
            answer = solve(data, seconds=2)
            measure(data, answer["matches"])
        data["forbidden_match"].append(
            dict(id="all", teams=data["teams"][:2], rounds=list(range(8, 15)))
        )
        self.assertIsNone(even_schedule(data, monotonic() + 1))
        result = solve(data, seconds=3)
        self.assertEqual(result["status"], "INFEASIBLE_PROVEN")
        self.assertIn("all", result["conflict"])
        data["tv_picks"] = [tv("pick", 1, *data["teams"][:2])]
        with patch("kolejka.even_dates.matching_layers", side_effect=AssertionError):
            self.assertIsNone(even_schedule(data, monotonic() + 1))

    def test_calendar_union_keeps_all_dates_and_deduplicates_repeats(self):
        from unittest.mock import patch

        from tests.fixtures.leagues import matchings, measure
        from tests.fixtures.restricted_dates import calendar_union

        for seed in (101, 102):
            plans = []

            def record(n, rng):
                plans.append(matchings(n, rng))
                return plans[-1]

            with patch("tests.fixtures.restricted_dates.matchings", side_effect=record):
                data, games = calendar_union(9, seed, 4)
            self.assertEqual(len(plans), 4)
            self.assertEqual(len(data["forbidden_match"]), 36)
            allowed = {}
            for plan in plans:
                for t, i, j in plan:
                    pair = frozenset((f"Klub {i}", f"Klub {j}"))
                    allowed.setdefault(pair, set()).add(t)
            actual = {
                frozenset(rule["teams"]): set(range(1, 10)) - set(rule["rounds"])
                for rule in data["forbidden_match"]
            }
            self.assertEqual(actual, allowed)
            self.assertTrue(any(len(dates) < 4 for dates in actual.values()))
            self.assertEqual(data["legs"], 1 + seed % 2)
            measure(data, games)
            with_roles, witness = calendar_union(9, seed, 4, roles=10)
            self.assertEqual(with_roles["forbidden_match"], data["forbidden_match"])
            self.assertEqual(witness, games)
            measure(with_roles, witness)
