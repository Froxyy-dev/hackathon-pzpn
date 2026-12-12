"""Testy na podstawie karty zadania oraz własnych przypadków brzegowych.

Uruchomienie z katalogu projektu: python -m unittest -v
"""
import sys
import unittest
from time import monotonic

from check import validate
from solver.k3 import K3Quality
from solver import Quality, Season, repair_hosts, repair_options, round_trade, solve, trade_limits


def case(**kwargs):
    data = dict(schema_version="1.0", teams=list("ABCDEFGH"), legs=1,
                security_pairs=[], tv_picks=[], scored=[])
    data.update(kwargs)
    return data


def tv(key, r, a, b, home=None):
    pick = dict(id=key, round=r, teams=[a, b])
    if home is not None:
        pick["home"] = home
    return pick


class SolverTests(unittest.TestCase):
    def test_date_propagation_preserves_all_small_calendars(self):
        from itertools import combinations, permutations, product
        from solver.forced_dates import propagate_dates

        # Trzy drużyny i pauza. Rozłączne pary mają ten sam termin.
        pairs = list(combinations(range(4), 2))
        calendars = [p + p[::-1] for p in permutations(range(3))]
        for exclusions in product(range(3), repeat=len(pairs)):
            banned = [{t} for t in exclusions]
            possible = [plan for plan in calendars
                        if all(t not in row for t, row in zip(plan, banned))]
            result = propagate_dates(3, pairs, banned, monotonic()+1)
            self.assertEqual(banned, [{t} for t in exclusions])
            if result is None:
                self.assertFalse(possible)
                continue
            self.assertTrue(all(old <= new for old, new in zip(banned, result)))
            kept = [plan for plan in calendars
                    if all(t not in row for t, row in zip(plan, result))]
            self.assertEqual(kept, possible)

    def test_singleton_opponent_forces_the_bye_and_other_rounds(self):
        from itertools import combinations
        from solver.forced_dates import propagate_dates

        pairs = list(combinations(range(4), 2))
        # W kolejce 0 klub 0 może grać wyłącznie z 1. Pauzuje wtedy 2.
        # Para 0–2 po wykluczeniu kolejki 0 i 2 ma tylko kolejkę 1.
        banned = [set(), {0, 2}, {0}, set(), set(), set()]
        result = propagate_dates(3, pairs, banned, monotonic()+1)
        self.assertEqual([set(range(3)) - row for row in result],
                         [{0}, {1}, {2}, {2}, {1}, {0}])
        with self.assertRaises(TimeoutError):
            propagate_dates(3, pairs, banned, monotonic()-1)
        banned[-1] = {0}
        self.assertIsNone(propagate_dates(3, pairs, banned, monotonic()+1))

    def test_resampling_preserves_every_domain_size_and_witness(self):
        from copy import deepcopy
        from verify_restricted_dates import calendar_union, measure, resample_dates

        data, games = calendar_union(9, 107, 4, roles=7, drop=2)
        original = deepcopy(data)
        alternate = resample_dates(data, games, 108)
        self.assertEqual(original, data)
        self.assertNotEqual(data, alternate)
        self.assertEqual(alternate, resample_dates(data, games, 108))
        self.assertEqual(measure(data, games), measure(alternate, games))
        for a, b in zip(data["forbidden_match"], alternate["forbidden_match"], strict=True):
            self.assertEqual(a["teams"], b["teams"])
            self.assertEqual(len(a["rounds"]), len(b["rounds"]))

    def test_stadium_trials_without_an_initial_bye_estimate(self):
        from unittest.mock import patch
        from solver.matchings import restricted_schedule
        from verify_restricted_dates import restricted_dates

        data, _ = restricted_dates(25, 117, 3, 6, roles=55)
        with patch("solver.matchings.balanced_byes", return_value=None), \
                patch("solver.matchings.matching_layers", return_value=[1]), \
                patch("solver.matchings.stadium_preferences", return_value=(1, 2, 3)), \
                patch("solver.matchings.likely_dates", return_value=None) as dates, \
                patch("solver.matchings.supported_dates", return_value=None) as fallback:
            self.assertIsNone(restricted_schedule(data, monotonic()+3))
        self.assertEqual(dates.call_args.kwargs["preferences"], (1, 2))
        fallback.assert_called_once()

    def test_perturbations_reuse_the_first_draw(self):
        from unittest.mock import patch
        import numpy as np
        from solver.matchings import likely_dates

        bias = np.array([2., 1., 1., 1., 1., 0.05])
        observed = []

        def observe(n, layers, weights):
            observed.append(weights.copy())
            return np.full_like(weights, 1/n)

        trials = [("random", None), ("perturbed", bias), ("stronger", bias), ("random", None)]
        with patch("solver.matchings.matching_marginals", observe), \
                patch("solver.matchings.monotonic", return_value=0), \
                patch("solver.matchings.date_trials", return_value=trials):
            self.assertIsNone(likely_dates(3, [(0, 1), (2, 3)], None, 10))
        rng = np.random.default_rng(42)
        first = np.exp(rng.normal(0, 1.25, 6))
        second = np.exp(rng.normal(0, 1.25, 6))
        np.testing.assert_allclose(observed[0], first)
        np.testing.assert_allclose(observed[250], first * bias)
        np.testing.assert_allclose(observed[330], first**2 * bias)
        np.testing.assert_allclose(observed[410], second)

    def test_bye_preferences_choose_distinct_days_and_keep_all_options(self):
        import numpy as np
        from solver.bye_dates import prefer_byes

        n = 9
        pairs = [(0, 1)] + [(i, n) for i in range(n)]
        shares = np.zeros((n, len(pairs)))
        shares[0, 0] = 1  # zwykły mecz
        shares[1, 1] = 0.55
        shares[1, 2] = 0.45  # ten sam dzień, słabsze wskazanie
        shares[2, 3] = 0.4
        shares[3, 4] = 0.3
        bias = np.linspace(0.5, 2, shares.size)
        original = bias.copy()
        variants = list(prefer_byes(pairs, shares, bias))
        np.testing.assert_array_equal(bias, original)
        self.assertEqual(len(variants), 2)
        for weights, expected in zip(variants, [[1, 3], [1, 3, 4]]):
            self.assertTrue(np.all(weights > 0))
            changed = (weights != original).reshape(shares.shape)
            self.assertEqual(np.flatnonzero(changed.any(axis=0)).tolist(), expected)
            for pair in expected:
                column = weights.reshape(shares.shape)[:, pair]
                self.assertEqual(column.argmax(), shares[:, pair].argmax())
                self.assertGreater(column.max(), 1)
        self.assertFalse(list(prefer_byes(pairs, shares * 0, bias)))

    def test_bye_retries_are_collected_during_streak_trials(self):
        from solver.matchings import date_trials

        retries = []
        attempts = date_trials(25, ["stadium"], ["streak"], retries)
        seen = []
        for kind, bias in attempts:
            seen.append((kind, bias))
            if kind == "streaks":
                retries.append("late")
        self.assertEqual(seen[:3], [("initial", None), ("stadiums", "stadium"),
                                    ("streaks", "streak")])
        self.assertEqual(seen[6:8], [("random", None), ("byes", "late")])
        self.assertEqual(seen.count(("random", None)), 5)

    def test_compact_matching_layers_preserve_every_marginal(self):
        from itertools import combinations
        import numpy as np
        from solver.matching_dp import compact_layers, matching_layers, matching_marginals

        n = 7
        pairs = list(combinations(range(n+1), 2))
        banned = [{(a+b) % n, (a+b+1) % n} for a, b in pairs]
        layers = matching_layers(n, pairs, banned, monotonic()+1)
        size = n * len(pairs)
        active, compact = compact_layers(size, layers)
        self.assertLess(len(active), size)
        rng = np.random.default_rng(42)
        for _ in range(10):
            weights = np.exp(rng.normal(size=size))
            full = matching_marginals(n, layers, weights)
            result = np.zeros(size)
            result[active] = matching_marginals(n, compact, weights[active])
            np.testing.assert_array_equal(result, full)

    def test_role_balance_matches_enumeration(self):
        from itertools import product, groupby
        import numpy as np
        from solver.role_weights import role_balance

        # Każda kolumna odpowiada innemu układowi znanych ról jednego klubu.
        roles = np.array(list(product((-1, 0, 1), repeat=5))).T
        for limit in (1, 2, 3):
            legal = np.array([s for s in product((-1, 1), repeat=5)
                              if all(len(list(group)) <= limit for _, group in groupby(s))])
            result = role_balance(roles, limit)
            for column, actual in zip(roles.T, result.T):
                valid = legal[np.all((column == 0) | (legal == column), axis=1)]
                expected = valid.mean(axis=0) if len(valid) else column
                np.testing.assert_allclose(actual, expected)

    def test_streak_weights_keep_every_date_available(self):
        from itertools import combinations
        import numpy as np
        from solver.role_weights import streak_preferences

        data = case(teams=list("ABCDE"), allow_byes=True,
                    home_required=[dict(team="A", rounds=[1, 2, 3])],
                    home_forbidden=[dict(team="B", rounds=[4])])
        pairs = list(combinations(range(6), 2))
        variants = streak_preferences(data, pairs)
        self.assertEqual(len(variants), 3)
        for weights in variants:
            self.assertTrue(np.all(weights > 0))
            row = weights.reshape(5, -1)[3]
            self.assertLess(row[pairs.index((0, 1))], row[pairs.index((0, 2))])
        data["legs"] = 2
        data["home_required"][0]["rounds"] = [6, 7, 8]
        for weights in streak_preferences(data, pairs):
            row = weights.reshape(5, -1)[3]
            self.assertGreater(row[pairs.index((0, 1))], row[pairs.index((0, 2))])

    def test_date_bound_against_every_two_round_repair(self):
        from itertools import combinations, product
        from solver.host_changes import date_change_bound
        from verify_fresh import circle

        for names in ("ABC", "ABCD"):
            old = [g for g in circle(list("ABCD"), 1)
                   if g["home"] in names and g["away"] in names]
            future = [g for g in old if g["round"] > 1]
            data = case(teams=list(names), allow_byes=len(names) == 3,
                        mode="in_season", previous_schedule=old, played_rounds=1,
                        home_forbidden=[dict(id="B", team=future[0]["home"], rounds=[2])])
            bound = date_change_bound(data)
            self.assertEqual(bound, len(future))
            costs = []
            for first in combinations(range(len(future)), len(future)//2):
                for flips in product((False, True), repeat=len(future)):
                    games = [g for g in old if g["round"] == 1]
                    for i, g in enumerate(future):
                        h, a = g["home"], g["away"]
                        if flips[i]:
                            h, a = a, h
                        games.append(dict(round=2 if i in first else 3, home=h, away=a))
                    if first == tuple(range(len(first))):
                        continue
                    try:
                        validate(data, games)
                    except ValueError:
                        continue
                    costs.append(sum(g not in games for g in future))
            self.assertEqual(min(costs), bound)
            g = future[0]
            data["new_tv_picks"] = [tv("T", 2, g["home"], g["away"], g["away"])]
            self.assertEqual(date_change_bound(data), bound + 1)
            data["new_tv_picks"][0]["round"] = 3
            self.assertIsNone(date_change_bound(data))

    def test_host_optimum_can_skip_full_search(self):
        from unittest.mock import patch
        from solver.host_changes import date_change_bound
        from verify_host_changes import generate, measure

        data = generate(16, 381000)
        self.assertIsNone(repair_hosts(data))
        with patch("solver.repairs.Season", side_effect=AssertionError):
            result = solve(data, seconds=2)
        self.assertLessEqual(measure(data, result["matches"]), date_change_bound(data))

    def test_feasible_roles_are_no_proof(self):
        from unittest.mock import patch
        from solver.orientation import cp, orient_plan
        from verify_fresh import circle

        data = case(previous_schedule=circle(list("ABCDEFGH"), 1), played_rounds=1)
        with patch("solver.orientation.engine") as engine:
            engine.return_value.solve.return_value = cp.FEASIBLE
            self.assertIsNone(orient_plan(data, [], monotonic()+1, optimal_only=True))
            engine.return_value.value.assert_not_called()

    def test_in_season_never_rebuilds_an_unsupported_season(self):
        from unittest.mock import patch

        data = case(mode="in_season", legs=2, previous_schedule=[{}])
        with patch("solver.planning.schedule_season") as build, patch("solver.planning.repair") as repair:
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

        with patch("solver.planning.solve_k3", side_effect=no_plan), \
                patch("solver.planning.hard_search", side_effect=check_fallback) as fallback:
            self.assertEqual(solve(data, seconds=5), {"status": "UNKNOWN"})
            fallback.assert_called_once()

    def test_k4_valid_plan_is_published_before_generic_search(self):
        from unittest.mock import patch
        from verify_restricted_dates import restricted_dates, measure

        data, games = restricted_dates(9, 203, 2)
        saved = []
        with patch("solver.planning.construct_schedule", return_value=(games, "restricted_dates")), \
                patch("solver.planning.hard_search") as fallback:
            result = solve(data, seconds=1, on_result=saved.append)
            fallback.assert_not_called()
        self.assertEqual(saved, [result])
        self.assertEqual(result["penalties"]["breaks"], measure(data, games))

    def test_even_calendar_union_finds_valid_plan_without_scores(self):
        from unittest.mock import patch
        from verify_restricted_dates import calendar_union, measure

        for n, seed in ((8, 41), (16, 42)):
            with self.subTest(n=n):
                data, witness = calendar_union(n, seed, 3, drop=3)
                self.assertEqual(data["scored"], [])
                self.assertEqual(len(witness), data["legs"] * n * (n-1) // 2)
                self.assertTrue(all(max(r["rounds"]) < n for r in data["forbidden_match"]))
                with patch("solver.planning.hard_search", side_effect=AssertionError):
                    result = solve(data, seconds=4)
                measure(data, result["matches"])

    def test_even_date_cover_reconstructs_pairs_and_rejects_empty_slot(self):
        from itertools import combinations
        from solver.even_dates import date_cover

        pairs = list(combinations(range(4), 2))
        banned = [{1, 2}, {0, 2}, {0, 1}, {0, 1}, {0, 2}, {1, 2}]
        self.assertEqual(date_cover(3, pairs, banned, monotonic()+1), [0, 1, 2, 2, 1, 0])
        self.assertIsNone(date_cover(3, pairs, banned, monotonic()-1))
        banned[0] = {0, 2}
        self.assertIsNone(date_cover(3, pairs, banned, monotonic()+1))

    def test_even_stadium_dates_use_reversed_roles_after_seven_rounds(self):
        from solver.matchings import restrict_stadium_dates

        data = case(legs=2, home_required=[dict(id="r", team="A", rounds=[1])],
                    home_forbidden=[dict(id="f", team="B", rounds=[8])])
        blocked = {}
        restrict_stadium_dates(data, blocked)
        self.assertEqual(blocked, {frozenset(("A", "B")): {0}})

    def test_k3_restricted_dates_optimize_first_and_retry_feasibility(self):
        from unittest.mock import patch
        from solver.even_dates import even_schedule, orient_dates
        from verify_k3_dates import restricted_k3, measure

        data, _ = restricted_k3(16, 336001, 2, roles=8, broadcasts=12)
        self.assertTrue(any(p["round"] > 15 for p in data["tv_picks"]))
        with patch("solver.even_dates.orient_dates", wraps=orient_dates) as orient:
            measure(data, even_schedule(data, monotonic()+15))
            self.assertTrue(orient.call_args_list[0].kwargs["minimize_breaks"])

        def skip_optimization(*args, minimize_breaks=False):
            if not minimize_breaks:
                return orient_dates(*args)

        with patch("solver.even_dates.orient_dates", side_effect=skip_optimization) as orient:
            measure(data, even_schedule(data, monotonic()+15))
            self.assertEqual(orient.call_count, 2)

    def test_k3_weighted_dates_then_exact_search(self):
        from unittest.mock import patch
        from solver.even_dates import even_schedule
        from verify_k3_dates import restricted_k3, measure

        data, games = restricted_k3(20, 346001, 4, roles=4, broadcasts=5)
        names = data["teams"]
        dates = {frozenset((g["home"], g["away"])): g["round"] - 1
                 for g in games if g["round"] <= 19}
        planned = [dates[frozenset((a, b))]
                   for i, a in enumerate(names) for b in names[i+1:]]
        for result in (planned, None):
            with patch("solver.even_dates.likely_dates", return_value=result) as weighted, \
                    patch("solver.even_dates.supported_dates", return_value=planned) as exact:
                measure(data, even_schedule(data, monotonic()+15))
                weighted.assert_called_once()
                self.assertEqual(exact.call_count, int(result is None))
                if result is None:
                    self.assertEqual(weighted.call_args.args[-1], exact.call_args.args[-1])

    def test_k3_restricted_dates_skip_unhandled_rules(self):
        from unittest.mock import patch
        from solver.even_dates import even_schedule
        from verify_k3_dates import restricted_k3

        data, _ = restricted_k3(16, 336002, 2)
        data["security_pairs"] = [dict(id="s", teams=data["teams"][:2])]
        with patch("solver.even_dates.matching_layers", side_effect=AssertionError):
            self.assertIsNone(even_schedule(data, monotonic()+15))

    def test_even_dates_fall_back_on_conflict_and_other_rules(self):
        from unittest.mock import patch
        from solver.even_dates import even_schedule
        from verify_restricted_dates import calendar_union, measure

        data, _ = calendar_union(8, 55, 2)
        with patch("solver.even_dates.orient_dates", return_value=None):
            answer = solve(data, seconds=2)
            measure(data, answer["matches"])
        data["forbidden_match"].append(dict(id="all", teams=data["teams"][:2],
                                            rounds=list(range(8, 15))))
        self.assertIsNone(even_schedule(data, monotonic()+1))
        result = solve(data, seconds=3)
        self.assertEqual(result["status"], "INFEASIBLE_PROVEN")
        self.assertIn("all", result["conflict"])
        data["tv_picks"] = [tv("pick", 1, *data["teams"][:2])]
        with patch("solver.even_dates.matching_layers", side_effect=AssertionError):
            self.assertIsNone(even_schedule(data, monotonic()+1))

    def test_calendar_union_keeps_all_dates_and_deduplicates_repeats(self):
        from unittest.mock import patch
        from verify_restricted_dates import calendar_union, matchings, measure

        for seed in (101, 102):
            plans = []

            def record(n, rng):
                plans.append(matchings(n, rng))
                return plans[-1]

            with patch("verify_restricted_dates.matchings", side_effect=record):
                data, games = calendar_union(9, seed, 4)
            self.assertEqual(len(plans), 4)
            self.assertEqual(len(data["forbidden_match"]), 36)
            allowed = {}
            for plan in plans:
                for t, i, j in plan:
                    pair = frozenset((f"Klub {i}", f"Klub {j}"))
                    allowed.setdefault(pair, set()).add(t)
            actual = {frozenset(rule["teams"]): set(range(1, 10)) - set(rule["rounds"])
                      for rule in data["forbidden_match"]}
            self.assertEqual(actual, allowed)
            self.assertTrue(any(len(dates) < 4 for dates in actual.values()))
            self.assertEqual(data["legs"], 1 + seed % 2)
            measure(data, games)
            with_roles, witness = calendar_union(9, seed, 4, roles=10)
            self.assertEqual(with_roles["forbidden_match"], data["forbidden_match"])
            self.assertEqual(witness, games)
            measure(with_roles, witness)

    def test_extra_bans_preserve_the_calendar_witness(self):
        from verify_restricted_dates import calendar_union, measure

        data, games = calendar_union(9, 93, 4, roles=10)
        stricter, witness = calendar_union(9, 93, 4, roles=10, drop=7)
        self.assertEqual(games, witness)
        self.assertEqual(data["home_required"], stricter["home_required"])
        self.assertEqual(data["home_forbidden"], stricter["home_forbidden"])
        changed = 0
        for a, b in zip(data["forbidden_match"], stricter["forbidden_match"], strict=True):
            self.assertEqual(a["teams"], b["teams"])
            self.assertLessEqual(set(a["rounds"]), set(b["rounds"]))
            difference = len(b["rounds"]) - len(a["rounds"])
            self.assertIn(difference, (0, 1))
            changed += difference
        self.assertEqual(changed, 7)
        measure(stricter, games)
        with self.assertRaises(ValueError):
            calendar_union(9, 93, 1, drop=1)

    def test_calendar_union_single_schedule_and_invalid_sizes(self):
        from verify_restricted_dates import calendar_union, measure

        data, games = calendar_union(9, 505, 1)
        self.assertTrue(all(len(rule["rounds"]) == 8 for rule in data["forbidden_match"]))
        self.assertEqual(measure(data, games), validate(data, games)["breaks"])
        for count in (0, 9):
            with self.assertRaises(ValueError):
                calendar_union(9, 505, count)

    def test_balanced_byes_match_three_rotations(self):
        from itertools import combinations
        from solver.bye_dates import balanced_byes

        # W kolejce t wolny jest klub t. W dwóch pozostałych planach
        # przesuwamy każdą kolejkę odpowiednio o 1 i 2.
        n = 5
        pairs = list(combinations(range(n + 1), 2))
        banned = []
        for i, j in pairs:
            day = i if j == n else (i + j) * pow(2, -1, n) % n
            allowed = {(day + shift) % n for shift in range(3)}
            banned.append(set(range(n)) - allowed if j != n else set())
        expected = {(i, (i + shift) % n) for i in range(n) for shift in range(3)}
        self.assertEqual(balanced_byes(n, pairs, banned, monotonic() + 2), expected)
        self.assertIsNone(balanced_byes(n, pairs, banned, monotonic() - 1))
        # Para (0, 2) traci termin 1. Na powtórkę pozostaje wspólna
        # wolna data 2. Zastępuje ona potencjalne pauzy obu klubów.
        banned[pairs.index((0, 2))].add(1)
        shifted = (expected | {(0, 1), (2, 1)}) - {(0, 2), (2, 2)}
        self.assertEqual(balanced_byes(n, pairs, banned, monotonic() + 2), shifted)
        # Czterech rywali w tej samej kolejce wyklucza pokrycie trzema planami.
        crowded = [{3, 4} if j != n else set() for i, j in pairs]
        self.assertIsNone(balanced_byes(n, pairs, crowded, monotonic() + 2))

    def test_failed_bye_proposal_keeps_original_dates(self):
        from unittest.mock import patch
        from solver.matchings import restricted_schedule
        from verify_restricted_dates import restricted_dates, measure

        data, _ = restricted_dates(9, 505, 1)
        # Każdy klub miałby pauzę tylko w pierwszej kolejce.
        impossible = {(i, 0) for i in range(9)}
        with patch("solver.matchings.balanced_byes", return_value=impossible) as propose:
            result = restricted_schedule(data, monotonic() + 3)
        propose.assert_called_once()
        self.assertIsNotNone(result)
        measure(data, result)

    def test_bye_proposal_still_respects_stadium_bans(self):
        from itertools import combinations
        from unittest.mock import patch
        from solver.matchings import try_byes

        pairs = list(combinations(range(6), 2))
        banned = [set() for pair in pairs]
        banned[pairs.index((0, 5))].add(1)
        byes = {(i, t) for i in range(5) for t in (0, 1)}
        with patch("solver.matchings.matching_layers", side_effect=TimeoutError) as build:
            self.assertIsNone(try_byes(5, pairs, banned, byes, monotonic() + 1))
        trial = build.call_args.args[2]
        self.assertEqual(trial[pairs.index((0, 5))], {1, 2, 3, 4})
        self.assertEqual(banned[pairs.index((0, 5))], {1})

    def test_stadium_restart_keeps_preferences_local(self):
        from unittest.mock import patch
        import numpy as np
        from solver.matchings import likely_dates

        pairs = [(0, 1), (2, 3)]
        first = np.array([2., 1., 1., 1., 1., 1.])
        second = np.array([1., 1., 1., 1., 1., 0.05])
        observed = []

        def observe(n, layers, weights):
            observed.append(weights.copy())
            q = np.full((n, len(pairs)), 1/n)
            if len(observed) == 161:
                q[0] = 1
            return q.ravel()

        with patch("solver.matchings.matching_marginals", observe), \
                patch("solver.matchings.monotonic", return_value=0):
            dates = likely_dates(3, pairs, None, 10, preferences=(first, second))
        self.assertEqual(dates, [0, 0])
        np.testing.assert_array_equal(observed[0], np.ones(6))
        np.testing.assert_array_equal(observed[80], first)
        np.testing.assert_array_equal(observed[160], second)

    def test_stadium_preferences_fold_return_dates_without_removing_byes(self):
        from itertools import combinations
        import numpy as np
        from solver.matchings import stadium_preferences, matching_layers

        data = case(teams=list("ABCDE"), legs=2, allow_byes=True,
                    home_forbidden=[dict(team="A", rounds=[6])],
                    home_required=[dict(team="B", rounds=[6])])
        pairs = list(combinations(range(6), 2))
        layers = matching_layers(5, pairs, [()] * len(pairs), monotonic()+2)
        variants = stadium_preferences(data, pairs, layers)
        together, away, neutral, mild, closed = [x.reshape(5, -1) for x in variants]
        self.assertTrue(all(np.all(w > 0) for w in variants))
        bye = pairs.index((0, 5))
        match = pairs.index((0, 1))
        self.assertLess(away[0, bye], mild[0, bye])
        self.assertLess(mild[0, bye], 1)
        self.assertEqual(neutral[0, bye], 1)
        self.assertGreater(closed[0, bye], 1)
        self.assertEqual(away[0, match], 1)
        for weights in (together, neutral, mild, closed):
            self.assertGreater(weights[0, match], 1)
            self.assertTrue(np.all(weights[1:] == 1))
        self.assertEqual(stadium_preferences(case(), pairs, layers), ())

    def test_stadium_restarts_skip_unchanged_matching_weights(self):
        from itertools import combinations
        import numpy as np
        from solver.matchings import stadium_preferences

        data = case(teams=list("ABCDE"), allow_byes=True,
                    home_forbidden=[dict(team="A", rounds=[1])],
                    home_required=[dict(team="B", rounds=[1])])
        pairs = list(combinations(range(6), 2))
        # Tylko krawędzie występujące w grafie mają wpływ na obliczenia.
        for pair, count in [((0, 1), 1), ((0, 5), 1), ((2, 5), 0)]:
            edge = pairs.index(pair)
            layers = [(None, None, np.array([edge, edge]))]
            variants = stadium_preferences(data, pairs, layers)
            self.assertEqual(len(variants), count)
            for weights in variants:
                self.assertNotEqual(weights[edge], 1)
                self.assertEqual(np.count_nonzero(weights != 1), 1)

    def test_stadium_preferences_allow_forced_byes_at_closed_stadiums(self):
        from solver.matchings import restricted_schedule
        from verify_restricted_dates import add_bye_bans, calendar_union, measure

        data, games = calendar_union(25, 351001, 1)
        add_bye_bans(data, games, 25)
        plan = restricted_schedule(data, monotonic()+4)
        measure(data, plan)
        for rule in data["home_forbidden"]:
            day = rule["rounds"][0]
            self.assertFalse(any(g["round"] == day and rule["team"] in (g["home"], g["away"])
                                 for g in plan))
        with self.assertRaises(ValueError):
            add_bye_bans(case(), [], 1)

    def test_large_bye_trial_uses_weights_then_exact_search(self):
        from unittest.mock import patch
        from solver.matchings import try_byes

        for weighted in ([0], None):
            with self.subTest(weighted=weighted), \
                    patch("solver.matchings.matching_layers", return_value=[1]), \
                    patch("solver.matchings.likely_dates", return_value=weighted) as weights, \
                    patch("solver.matchings.supported_dates", return_value=[1]) as exact:
                until = monotonic() + 2
                dates = try_byes(25, [(0, 25)], [set()], {(0, 0), (0, 1)}, until)
                weights.assert_called_once_with(25, [(0, 25)], [1], until, preferences=(), streaks=())
                if weighted:
                    exact.assert_not_called()
                    self.assertEqual(dates, weighted)
                else:
                    exact.assert_called_once_with(25, [(0, 25)], [1], until)
                    self.assertEqual(dates, [1])

    def test_round_support_counts_every_matching_and_joint_occurrence(self):
        from collections import Counter
        from itertools import combinations
        from random import Random
        from solver import matching_layers, matching_support

        n = 7
        pairs = list(combinations(range(n+1), 2))
        rng = Random(774)
        # Każda kolejka zachowuje co najmniej jedno skojarzenie.
        banned = [{t for t in range(n) if rng.random() < 0.3 and a//2 != b//2}
                  for a, b in pairs]
        layers = matching_layers(n, pairs, banned, monotonic()+2)
        counts, together = matching_support(n, pairs, layers, monotonic()+2)
        singles = [Counter() for _ in range(n)]
        doubles = [Counter() for _ in range(n)]
        for row in combinations(range(len(pairs)), 4):
            if len({v for k in row for v in pairs[k]}) != n+1:
                continue
            for t in range(n):
                if not any(t in banned[k] for k in row):
                    singles[t].update(row)
                    doubles[t].update(combinations(row, 2))
        self.assertEqual(counts, singles)
        self.assertEqual(together, doubles)
        self.assertIsNone(matching_support(n, pairs, layers, monotonic()-1))

    def test_matching_counters_at_power_of_two(self):
        from itertools import combinations
        from solver import matching_layers, matching_support

        # Stały mecz i rozłączny cykl długości cztery. Cykl można
        # pokryć na dwa sposoby, a mecz 0–1 należy do obu skojarzeń.
        pairs = list(combinations(range(6), 2))
        allowed = {(0, 1), (2, 3), (3, 4), (4, 5), (2, 5)}
        banned = [set() if pair in allowed else set(range(5)) for pair in pairs]
        layers = matching_layers(5, pairs, banned, monotonic()+2)
        singles, joint = matching_support(5, pairs, layers, monotonic()+2)
        for t in range(5):
            self.assertEqual(singles[t][0], 2)
            self.assertEqual(sum(singles[t].values()), 6)
            self.assertEqual(sum(joint[t].values()), 6)
            for pair in allowed - {(0, 1)}:
                k = pairs.index(pair)
                self.assertEqual(singles[t][k], 1)
                self.assertEqual(joint[t][0, k], 1)

    def test_matching_counters_for_complete_graph(self):
        from itertools import combinations
        from solver import matching_layers, matching_support

        # Dziesięć wierzchołków wraz z pauzą. Po wskazaniu jednego
        # meczu zostaje 7·5·3 skojarzeń, po dwóch rozłącznych 5·3.
        pairs = list(combinations(range(10), 2))
        layers = matching_layers(9, pairs, [()] * len(pairs), monotonic()+2)
        singles, joint = matching_support(9, pairs, layers, monotonic()+2)
        for t in range(9):
            self.assertEqual(singles[t], dict.fromkeys(range(len(pairs)), 105))
            for a, b in combinations(range(len(pairs)), 2):
                disjoint = set(pairs[a]).isdisjoint(pairs[b])
                self.assertEqual(joint[t].get((a, b), 0), 15 if disjoint else 0)

    def test_restricted_dates_with_roles_preserves_original_lists(self):
        from verify_restricted_dates import restricted_dates, measure

        for seed in (120, 121):
            plain, _ = restricted_dates(9, seed, 3, 5)
            data, games = restricted_dates(9, seed, 3, 5, roles=12)
            measure(data, games)
            for field in ("home_required", "home_forbidden"):
                self.assertEqual(len(data.pop(field)), 12)
            self.assertEqual(plain, data)
        with self.assertRaises(ValueError):
            restricted_dates(9, 120, 4, roles=37)

    def test_supported_dates_cover_pairs_and_byes(self):
        from itertools import combinations
        from solver import matching_layers, supported_dates
        from verify_restricted_dates import restricted_dates

        data, _ = restricted_dates(9, 491, 3)
        names = data["teams"] + [None]
        pairs = list(combinations(range(10), 2))
        blocked = {frozenset(rule["teams"]): {r-1 for r in rule["rounds"]}
                   for rule in data["forbidden_match"]}
        banned = [blocked.get(frozenset((names[a], names[b])), set()) for a, b in pairs]
        layers = matching_layers(9, pairs, banned, monotonic()+2)
        dates = supported_dates(9, pairs, layers, monotonic()+2)
        self.assertEqual(len(dates), len(pairs))
        self.assertTrue(all(t not in ban for t, ban in zip(dates, banned)))
        self.assertEqual({(i, t) for pair, t in zip(pairs, dates) for i in pair},
                         {(i, t) for i in range(10) for t in range(9)})

    def test_date_search_without_second_thread(self):
        from unittest.mock import patch
        from solver.matchings import search_dates, cp

        model = cp.CpModel()
        chosen = model.new_bool_var("")
        model.add(chosen == 1)
        with patch("threading.Thread.start", side_effect=RuntimeError) as start:
            with patch("solver.matchings.worker_count", return_value=1):
                self.assertEqual(search_dates(model, monotonic()+2).value(chosen), 1)
            self.assertIsNone(search_dates(model, monotonic()-1))
            self.assertEqual(search_dates(model, monotonic()+0.5).value(chosen), 1)
            start.assert_not_called()
            with patch("solver.matchings.worker_count", return_value=2):
                self.assertEqual(search_dates(model, monotonic()+2).value(chosen), 1)
            start.assert_called_once()

    def test_date_search_preserves_answer_from_either_strategy(self):
        from threading import Event
        from unittest.mock import Mock, patch
        from solver.matchings import search_dates, cp

        for first_wins in (False, True):
            with self.subTest(first_wins=first_wins):
                first, second = Mock(), Mock()
                winner, other = (first, second) if first_wins else (second, first)
                ready, stopped = Event(), Event()

                def wait_for_stop(model):
                    ready.set()
                    stopped.wait(2)
                    return cp.UNKNOWN

                def find_solution(model):
                    ready.wait(2)
                    return cp.FEASIBLE

                other.solve.side_effect = wait_for_stop
                other.stop_search.side_effect = stopped.set
                winner.solve.side_effect = find_solution
                with patch("solver.matchings.worker_count", return_value=2), \
                     patch("solver.matchings.engine", side_effect=[first, second]):
                    actual = search_dates(cp.CpModel(), monotonic()+4)
                self.assertIs(actual, winner)
                self.assertTrue(stopped.is_set())
                self.assertFalse(second.parameters.use_sat_inprocessing)
                self.assertFalse(second.parameters.use_blocking_restart)

    def test_round_marginals_match_weighted_enumeration(self):
        import numpy as np
        from itertools import combinations
        from solver import matching_layers, matching_marginals

        # Pięć klubów i pauza. Każda kolejka ma inne wagi i zakaz.
        n = 5
        pairs = list(combinations(range(n+1), 2))
        banned = [{k} if k < n else set() for k in range(len(pairs))]
        weights = np.arange(1., n*len(pairs)+1).reshape(n, -1)
        layers = matching_layers(n, pairs, banned, monotonic()+2)
        q = matching_marginals(n, layers, weights.ravel()).reshape(n, -1)
        expected = np.zeros_like(q)
        for t in range(n):
            total = 0.
            for indices in combinations(range(len(pairs)), 3):
                if any(t in banned[i] for i in indices):
                    continue
                if len({v for i in indices for v in pairs[i]}) != n+1:
                    continue
                mass = np.prod(weights[t, list(indices)])
                expected[t, list(indices)] += mass
                total += mass
            expected[t] /= total
        np.testing.assert_allclose(q, expected, atol=1e-12)

    def test_round_marginals_preserve_weights_and_team_mass(self):
        from itertools import combinations
        import numpy as np
        from solver import matching_layers, matching_marginals

        n = 9
        pairs = list(combinations(range(n+1), 2))
        banned = [{k % n} for k in range(len(pairs))]
        layers = matching_layers(n, pairs, banned, monotonic()+2)
        rng = np.random.default_rng(42)
        for _ in range(10):
            weights = rng.choice([1e-10, 1., 1e10], size=n*len(pairs))
            weights.setflags(write=False)
            probabilities = matching_marginals(n, layers, weights).reshape(n, -1)
            self.assertTrue(np.isfinite(probabilities).all())
            self.assertTrue((probabilities >= 0).all())
            for k in range(len(pairs)):
                self.assertEqual(probabilities[k % n, k], 0)
            for club in range(n+1):
                indices = [k for k, pair in enumerate(pairs) if club in pair]
                np.testing.assert_allclose(probabilities[:, indices].sum(axis=1),
                                           1., rtol=0, atol=1e-12)

    def test_matching_restart_breaks_symmetry(self):
        from itertools import combinations
        from solver.matchings import likely_dates, matching_layers

        # Trzy kluby i pauza. Przy równych wagach każda para ma udział
        # 1/3 w każdej kolejce, więc sam pierwszy przebieg nie wybierze dat.
        pairs = list(combinations(range(4), 2))
        layers = matching_layers(3, pairs, [()] * len(pairs), monotonic()+2)
        dates = likely_dates(3, pairs, layers, monotonic()+3)
        self.assertIsNotNone(dates)
        self.assertEqual({(i, t) for pair, t in zip(pairs, dates) for i in pair},
                         {(i, t) for i in range(4) for t in range(3)})
        self.assertEqual(dates, likely_dates(3, pairs, layers, monotonic()+3))
        self.assertIsNone(likely_dates(3, pairs, layers, monotonic()-1))

    def test_matching_restart_targets_one_ambiguous_date_at_a_time(self):
        from itertools import combinations
        from unittest.mock import patch
        import numpy as np
        from solver.matchings import likely_dates

        pairs = list(combinations(range(4), 2))
        # Dwa najwyższe udziały są blisko połowy. Zatrzymujemy propagację
        # na tym rozkładzie, aby obserwować początek kolejnych prób.
        q = np.full((3, len(pairs)), 1/3)
        q[:, 1] = [0.26, 0.49, 0.25]
        q[:, 3] = [0.48, 0.26, 0.26]
        starts = []

        def observe(n, layers, weights):
            if weights.max() > 1 and np.count_nonzero(weights != 1) == n:
                starts.append(weights.reshape(n, -1).copy())
            return q.ravel()

        with patch("solver.matchings.matching_marginals", observe), \
                patch("solver.matchings.monotonic", return_value=0):
            self.assertIsNone(likely_dates(3, pairs, None, 10))
        for weights, (t, pair) in zip(starts[:2], [(1, 1), (0, 3)], strict=True):
            self.assertEqual(np.unravel_index(weights.argmax(), weights.shape), (t, pair))
            self.assertTrue(np.all(np.delete(weights[:, pair], t) < 1))
            self.assertTrue(np.all(np.delete(weights, pair, axis=1) == 1))

    def test_large_league_runs_cyclic_weights_before_fixing_dates(self):
        from unittest.mock import patch
        import numpy as np
        from solver.matchings import likely_dates

        # Nierozstrzygnięte wagi. Pierwszą próbę wyróżniającą datę
        # rozpoznajemy po skoku wagi, po czym kończymy obserwację.
        pairs = [(0, 1), (2, 3)]
        calls = 0

        def observe(n, layers, weights):
            nonlocal calls
            calls += 1
            q = np.full((n, len(pairs)), 1/n)
            if weights.max() > 1e5:
                q[0] = 1
            return q.ravel()

        with patch("solver.matchings.matching_marginals", observe), \
             patch("solver.matchings.monotonic", return_value=0):
            self.assertEqual(likely_dates(25, pairs, None, 10), [0, 0])
        self.assertEqual(calls, 80 + 450 + 1)

    def test_large_league_leaves_time_for_date_search(self):
        from unittest.mock import patch
        import numpy as np
        from solver.matchings import likely_dates

        # Zegar odmierza 0,01 s za każde przeliczenie udziałów.
        for seconds, expected in [(5, 400), (15, 900)]:
            calls = 0

            def observe(n, layers, weights):
                nonlocal calls
                calls += 1
                return np.full(n, 1/n)

            with patch("solver.matchings.matching_marginals", observe), \
                 patch("solver.matchings.monotonic", side_effect=lambda: calls/100):
                self.assertIsNone(likely_dates(25, [(0, 1)], None, seconds))
            self.assertEqual(calls, expected)

    def test_weighted_dates_solve_a_stalled_round_assignment(self):
        from unittest.mock import patch
        from solver.matchings import restricted_schedule
        from verify_restricted_dates import restricted_dates, measure

        # Regresja z generatora. Stałe tłumienie wag nie dawało pełnego
        # pokrycia. Zamrożony zegar izoluje wynik od obciążenia maszyny.
        data, _ = restricted_dates(17, 201013, 4)
        now = monotonic()
        with patch("solver.matchings.monotonic", return_value=now), \
                patch("solver.matchings.supported_dates", side_effect=AssertionError):
            games = restricted_schedule(data, now + 10)
        self.assertIsNotNone(games)
        measure(data, games)

    def test_restricted_dates_with_different_widths(self):
        from verify_restricted_dates import restricted_dates, measure

        data, games = restricted_dates(9, 41, 3, 5)
        widths = {9 - len(rule["rounds"]) for rule in data["forbidden_match"]}
        self.assertEqual(widths, {3, 4, 5})
        measure(data, games)
        self.assertEqual(restricted_dates(9, 41, 4), restricted_dates(9, 41, 4, 4))
        for lo, hi in [(0, 3), (3, 2), (3, 9)]:
            with self.assertRaises(ValueError):
                restricted_dates(9, 41, lo, hi)

    def test_stadium_filter_distinguishes_bye_from_away(self):
        from solver.matchings import restrict_stadium_dates

        data = dict(teams=list("ABCDE"), legs=2, home_required=[
            dict(team="A", rounds=[1]), dict(team="B", rounds=[6])],
            home_forbidden=[dict(team="C", rounds=[1]), dict(team="D", rounds=[6]),
                            dict(team="E", rounds=[1, 6])])
        blocked = {frozenset("AD"): {2}}
        restrict_stadium_dates(data, blocked)
        # Jesienią A i D mogą grać tylko u siebie, B i C tylko na wyjeździe.
        self.assertEqual(blocked[frozenset("AD")], {0, 2})
        self.assertEqual(blocked[frozenset("BC")], {0})
        self.assertNotIn(frozenset("AB"), blocked)
        self.assertNotIn(frozenset("CD"), blocked)
        for club in "AB":
            self.assertEqual(blocked[frozenset((club, None))], {0})
        for club in "CDE":
            self.assertNotIn(frozenset((club, None)), blocked)
        # Dwa zakazy na tę samą datę lustrzaną wymuszają pauzę E.
        for club in "ABCD":
            self.assertEqual(blocked[frozenset((club, "E"))], {0})

    def test_stadium_filter_preserves_independent_schedule(self):
        from solver.matchings import restrict_stadium_dates
        from verify_restricted_dates import restricted_dates

        for seed in (51, 52):
            data, games = restricted_dates(9, seed, 4, 5, roles=32)
            blocked = {}
            restrict_stadium_dates(data, blocked)
            free = [set(data["teams"]) for _ in range(9)]
            for game in games:
                pair = frozenset((game["home"], game["away"]))
                t = (game["round"] - 1) % 9
                self.assertNotIn(t, blocked.get(pair, ()))
                free[t].difference_update(pair)
            for t, clubs in enumerate(free):
                bye, = clubs
                self.assertNotIn(t, blocked.get(frozenset((bye, None)), ()))

    def test_restricted_dates_respect_mirror_and_tv(self):
        from solver import restricted_schedule
        from verify_restricted_dates import restricted_dates, measure

        data, games = restricted_dates(9, 123, 1)
        g = games[-1]
        data["tv_picks"] = [tv("v", g["round"], g["home"], g["away"], g["home"])]
        result = restricted_schedule(data, monotonic()+2)
        self.assertIsNotNone(result)
        measure(data, result)
        self.assertIsNone(restricted_schedule(data, monotonic()-1))
        data["tv_picks"][0]["round"] -= 1
        self.assertIsNone(restricted_schedule(data, monotonic()+2))

    def test_restricted_dates_reject_invalid_gap(self):
        from solver import restricted_schedule
        from verify_restricted_dates import restricted_dates

        data, games = restricted_dates(9, 122, 1)
        data["separated_matches"] = [
            dict(id="gap", matches=[[g["home"], g["away"]] for g in games[:2]], min_gap=2)]
        self.assertIsNone(restricted_schedule(data, monotonic()+2))

    def test_break_windows_match_all_admissible_phases(self):
        from itertools import product
        from ortools.sat.python import cp_model as cp

        for known in ([], [(2, 1)], [(0, 0), (5, 1)],
                      [(1, 0), (3, 0), (4, 1)], [(0, 0), (2, 1), (5, 0)]):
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
                expected = {p for p in product((0, 1), repeat=6)
                            if all(p[t] == v for t, v in known)
                            and sum(a != b for a, b in zip(p, p[1:])) <= max(bound, limit)}
                self.assertEqual(seen, expected, (known, limit))

    def test_unresolved_lower_limit_keeps_optimization_open(self):
        from unittest.mock import patch
        from solver import cp

        for first, can_stop in ((cp.UNKNOWN, False), (cp.INFEASIBLE, True)):
            with self.subTest(first=first):
                quality = Quality(Season(case(scored=["K3"])), self.fail)
                quality.best = (6, 12)
                with patch.object(quality, "target", side_effect=[first, cp.FEASIBLE]) as target, \
                        patch.object(quality, "retry_order", return_value=cp.UNKNOWN) as retry:
                    self.assertEqual(quality.try_break_limits(0, monotonic() + 10), can_stop)
                    self.assertEqual([call.kwargs["slack"] for call in target.call_args_list], [0, 2])
                    self.assertEqual(retry.call_count, 2 if first == cp.UNKNOWN else 0)

    def test_break_limit_retry_stops_at_first_decision(self):
        from unittest.mock import patch
        from solver import cp

        quality = Quality(Season(case(scored=["K3"])), self.fail)
        with patch.object(quality, "retry_order", return_value=cp.FEASIBLE) as retry:
            self.assertEqual(quality.retry_break_limit(2, monotonic() + 10), cp.FEASIBLE)
            retry.assert_called_once()
            self.assertEqual(quality.retry_break_limit(2, monotonic()), cp.UNKNOWN)
            retry.assert_called_once()

    def test_k3_role_search_keeps_dates_and_improves_first_plan(self):
        from unittest.mock import patch
        from verify_fresh import circle

        data = case(teams=list("ABCDEFGHIJKLMNOP"), scored=["K3"])
        optimum = circle(data["teams"], 1)
        first = [g.copy() for g in optimum]
        game = first[10]
        game["home"], game["away"] = game["away"], game["home"]
        answers = []
        quality = Quality(Season(data), answers.append)
        quality.consider(first)
        with patch.object(quality, "reorient", return_value=optimum) as orient:
            quality.improve(monotonic()+4)
            orient.assert_called_once()
            self.assertEqual(orient.call_args.args[0], first)
        quality.consider(first)
        self.assertEqual([a["penalties"]["breaks"] for a in answers], [18, 14])

        def dates(games):
            return {frozenset((g["home"], g["away"])): g["round"] for g in games}

        actual = quality.reorient(first, monotonic()+2)
        self.assertIsNotNone(actual)
        self.assertEqual(dates(actual), dates(first))
        validate(data, actual)

    def test_k3_club_limits_include_slack_for_forced_breaks(self):
        data = case(teams=list("ABCDEFGHIJKLMNOPQRST"), scored=["K3"])
        quality = K3Quality(Season(data), self.fail)
        bounds = [0, 1, 2, 4] + [0]*16
        limits = quality.start_limits(bounds, monotonic()+3, False, set())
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
        self.assertFalse(quality.bounded_start(monotonic()+1))
        self.assertTrue(quality.forced_start(monotonic()+1))
        self.assertEqual(len(answers), 1)
        validate(data, answers[0]["matches"])

    def test_failed_forced_start_does_not_report_league_conflict(self):
        data = case(scored=["K3"])
        season = Season(data)
        for t, role in enumerate("HHHAAAH"):
            season.model.add(season.h[0][t] == int(role == "H"))
        answers = []
        quality = K3Quality(season, answers.append)
        self.assertFalse(quality.forced_start(monotonic()+1))
        self.assertFalse(answers)
        self.assertTrue(quality.open_start(monotonic()+2))
        validate(data, answers[0]["matches"])

    def test_paired_second_attempt_preserves_base_model(self):
        from verify_fresh import circle

        # Zamiana pierwszych dwóch kolejek koła daje D, E, F i G po dwie
        # przerwy. Ustal role w samym modelu, aby sprawdzić oba limity.
        data = case(teams=list("DEFGABCH"), scored=["K3"])
        season = Season(data)
        for g in circle(list("ABCDEFGH"), 1):
            t = g["round"]
            index = 2-t if t <= 2 else t-1
            season.model.add(season.h[season.idx[g["home"]]][index] == 1)
        answers = []
        quality = K3Quality(season, answers.append)
        self.assertFalse(quality.paired_start(monotonic()+1, flexible_clubs=0))
        self.assertFalse(quality.paired_start(monotonic()+1))
        self.assertEqual(answers, [])
        self.assertTrue(quality.paired_start(monotonic()+1, flexible_clubs=quality.x.n // 2))
        self.assertEqual(validate(data, answers[0]["matches"])["breaks"], 10)

    def test_paired_start_handles_both_ends_and_mirror(self):
        from verify_fresh import circle

        teams = list("ABCDEFGH")
        for legs in (1, 2):
            for reverse in (False, True):
                games = circle(teams, legs)
                if reverse:
                    for g in games:
                        g["round"] = 7*legs+1-g["round"]
                picks = [tv(str(i), g["round"], g["home"], g["away"], g["home"])
                         for i, g in enumerate(games)]
                data = case(scored=["K3"], legs=legs, tv_picks=picks)
                answers = []
                quality = K3Quality(Season(data), answers.append)
                self.assertTrue(quality.paired_start(monotonic()+1))
                self.assertEqual(len(answers), 1)
                cost = validate(data, answers[0]["matches"])["breaks"]
                self.assertEqual(cost, 6 if legs == 1 else 18)

    def test_exact_paired_start_attains_bound_in_both_directions(self):
        from verify_optimal_roles import optimal, measure

        for legs in (1, 2):
            for reverse in (False, True):
                with self.subTest(legs=legs, reverse=reverse):
                    data, witness = optimal(16, 24, legs, 64, reverse=reverse)
                    answers = []
                    quality = K3Quality(Season(data), answers.append)
                    self.assertTrue(quality.paired_start(monotonic()+2, flexible_clubs=0))
                    self.assertEqual(len(answers), 1)
                    self.assertEqual(measure(data, answers[0]["matches"]),
                                     measure(data, witness))

    def test_phase_order_preserves_fixed_optimal_schedules(self):
        from verify_optimal_roles import optimal

        # Nie zostawiamy możliwości wybrania innego dobrego rozwiązania.
        # Każda para, jej termin i gospodarz pochodzą z planu generatora.
        for n in (16, 20, 24):
            for reverse in (False, True):
                with self.subTest(n=n, reverse=reverse):
                    data, witness = optimal(n, 200+n, 2, n, reverse=reverse)
                    data["tv_picks"] = [
                        tv(str(i), g["round"], g["home"], g["away"], g["home"])
                        for i, g in enumerate(witness) if g["round"] < n
                    ]
                    quality = K3Quality(Season(data), lambda answer: None)
                    self.assertTrue(quality.paired_start(monotonic()+3, flexible_clubs=0))
                    self.assertCountEqual(quality.matches, witness)

    def test_phase_order_only_applies_to_the_minimum_attempt(self):
        from unittest.mock import patch
        from solver.k3 import constrain_phase_order

        with patch("solver.k3.constrain_phase_order", wraps=constrain_phase_order) as order:
            for flexible in (2, 0):
                quality = K3Quality(Season(case(scored=["K3"])), lambda answer: None)
                self.assertTrue(quality.paired_start(monotonic()+2, flexible_clubs=flexible))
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
                with patch("solver.k3.monotonic", side_effect=[0, 0, 4.5, 4.5]), \
                        patch("solver.k3.engine") as engine:
                    engine.return_value.solve.return_value = status
                    self.assertFalse(quality.paired_start(4.5, flexible_clubs=flexible,
                                                          retry_until=retry_until))
                    self.assertEqual(engine.call_count, attempts)
                    if attempts == 2:
                        self.assertAlmostEqual(engine.call_args.args[0], 2.8)

    def test_exact_start_budget_counts_distinct_opponents(self):
        from verify_fresh import circle
        from unittest.mock import patch
        from solver.planning import solve_k3

        for n, count, seconds, bans, budget, retry in [
            (24, 35, 18.5, True, 1.45, None), (24, 35, 18.5, False, 4.5, 107.3),
            (24, 36, 18.5, True, 4.5, None), (24, 36, 8, False, 2, None),
            (20, 36, 18.5, False, 2.5, 104), (24, 35, 15, False, 3.75, 106),
            (20, 40, 15, False, 2.5, 104), (20, 41, 18.5, False, 1.45, None),
            (20, 36, 14, False, 1.45, None), (20, 36, 18.5, True, 1.45, None),
            (24, 49, 18.5, False, 4.5, None),
        ]:
            with self.subTest(n=n, count=count, seconds=seconds):
                names = [str(i) for i in range(n)]
                picks = [tv(str(i), g["round"], g["home"], g["away"])
                         for i, g in enumerate(circle(names, 1)[:count])]
                # Rewanż pierwszej pary nie zwiększa liczby ustalonych rywali.
                picks.append(tv("return", n, names[-1], names[0]))
                data = case(scored=["K3"], teams=names, legs=2, tv_picks=picks)
                if bans:
                    data["forbidden_match"] = [dict(id="ban", teams=names[:2], rounds=[7])]
                with patch("solver.planning.monotonic", return_value=100), \
                     patch.object(K3Quality, "paired_start", return_value=True) as start:
                    self.assertTrue(solve_k3(Season(data), None, None, 100+seconds, self.fail))
                    start.assert_called_once_with(100+budget, flexible_clubs=0, retry_until=retry)

    def test_k3_relaxes_limits_only_after_unsuccessful_attempts(self):
        from unittest.mock import patch
        from solver.planning import solve_k3
        from verify_fresh import circle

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
                picks = [tv(str(i), g["round"], g["home"], g["away"])
                         for i, g in enumerate(circle(names, 1)[:count])]
                season = Season(case(scored=["K3"], teams=names, tv_picks=picks,
                                     forbidden_match=forbidden))
                with patch("solver.planning.monotonic", return_value=100), \
                     patch("solver.planning.K3Quality") as factory:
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
        from solver.planning import solve_k3

        season = Season(case(scored=["K3"], teams=[str(i) for i in range(24)]))
        with patch("solver.planning.monotonic", return_value=100), \
                patch("solver.planning.K3Quality") as factory:
            quality = factory.return_value
            quality.paired_start.side_effect = [False, True]
            self.assertTrue(solve_k3(season, None, None, 118.5, self.fail))
            quality.paired_start.assert_called_with(101.45, flexible_clubs=4)
            quality.improve.assert_called_once_with(118.5)

    def test_exact_paired_start_skips_improvement_at_the_lower_bound(self):
        from unittest.mock import patch
        from solver.planning import solve_k3
        from verify_optimal_roles import optimal, measure

        data, _ = optimal(16, 29, 2, 64, reverse=True)
        answers = []
        with patch.object(Quality, "improve", side_effect=AssertionError):
            self.assertTrue(solve_k3(Season(data), None, None, monotonic()+10, answers.append))
        self.assertEqual(len(answers), 1)
        self.assertEqual(measure(data, answers[0]["matches"]), 42)

    def test_paired_failure_leaves_unrestricted_season_available(self):
        # A ma dwie kolejki u siebie, a B dwie następne z przesunięciem
        # o jeden. Żaden z dwóch podziałów na pary nie może się udać.
        data = case(scored=["K3"], home_required=[
            dict(id="a", team="A", rounds=[1, 2]),
            dict(id="b", team="B", rounds=[2, 3])])
        answers = []
        quality = K3Quality(Season(data), answers.append)
        self.assertFalse(quality.paired_start(monotonic()+1, flexible_clubs=0))
        self.assertFalse(quality.paired_start(monotonic()+1))
        self.assertEqual(answers, [])
        self.assertTrue(quality.bounded_start(monotonic()+2))
        validate(data, answers[0]["matches"])

    def test_repair_after_home_streak_needs_different_opponent(self):
        from solver import repair_rounds, trade_limits

        # A po trzech domowych meczach nie może przyjąć B.
        # B również nie może być gospodarzem z powodu zamknięcia.
        games = [dict(round=i, home="A", away=x) for i, x in enumerate("CDEB", 1)]
        data = case(previous_schedule=games, played_rounds=3,
                    home_forbidden=[dict(team="B", rounds=[4])])
        self.assertEqual(repair_rounds(data), {4})
        blocked, _ = trade_limits(data, {}, [4])
        self.assertIn(4, blocked[frozenset("AB")])
        self.assertNotIn(frozenset(("A", None)), blocked)
        data["max_streak"] = 4
        self.assertEqual(repair_rounds(data), set())

    def test_closed_stadium_forces_away_only_after_bye(self):
        from solver import excluded_roles

        games = [dict(round=i, home=x, away="A") for i, x in enumerate("BC", 2)]
        data = case(teams=list("ABCDEFGHI"), previous_schedule=games,
                    played_rounds=3, home_forbidden=[dict(team="A", rounds=[4])])
        self.assertIn("A", excluded_roles(data)[5, False])
        # Przy wolnej pauzie A może nie zagrać w czwartej kolejce.
        games.append(dict(round=1, home="A", away="D"))
        self.assertNotIn("A", excluded_roles(data).get((5, False), set()))

    def test_streak_uses_broadcast_roles_on_both_sides_of_gap(self):
        from solver import excluded_roles

        data = case(previous_schedule=[dict(round=1, home="A", away="D")],
                    played_rounds=1, new_tv_picks=[tv("v", 3, "A", "B", "A"),
                                                 tv("w", 4, "A", "C", "A")])
        self.assertIn("A", excluded_roles(data)[2, True])
        data["new_tv_picks"][1].pop("home")
        self.assertNotIn("A", excluded_roles(data).get((2, True), set()))

    def test_repair_includes_unplayable_dates_outside_tv(self):
        from solver import repair_rounds
        from verify_fresh import circle

        teams = list("ABCDEFGH")
        games = circle(teams, 1)
        pair = {g["round"]: [g["home"], g["away"]] for g in games}
        data = case(previous_schedule=games, played_rounds=1,
                    new_tv_picks=[tv("T", 3, *pair[2])],
                    home_forbidden=[dict(team=a, rounds=[4]) for a in pair[4]],
                    home_required=[dict(team=a, rounds=[5]) for a in pair[5]],
                    forbidden_match=[dict(teams=pair[6], rounds=[6])])
        data["home_forbidden"].append(dict(team=pair[7][0], rounds=[7]))
        self.assertEqual(repair_rounds(data), {2, 3, 4, 5, 6})

    def test_forced_change_counts_once_even_if_date_moves(self):
        from solver import repair_dates
        from verify_fresh import circle

        old = circle(list("ABCD"), 1)
        g = next(m for m in old if m["round"] == 2)
        # Zmiana daty jednej pary zamienia obie pełne kolejki.
        data = case(teams=list("ABCD"), previous_schedule=old, played_rounds=1,
                    home_forbidden=[dict(team=g["home"], rounds=[2])],
                    home_required=[dict(team=g["away"], rounds=[2])])
        def cost():
            return repair_dates(data, {2, 3}, monotonic()+1, count_changes=True)[0]

        self.assertEqual(cost(), 1)
        data["new_tv_picks"] = [tv("T", 3, g["home"], g["away"])]
        self.assertEqual(cost(), 4)

    def test_all_hosts_forced_to_flip(self):
        from solver import repair_dates
        from verify_fresh import circle

        teams = list("ABCDEFGHIJKL")
        games = circle(teams, 1)
        data = case(teams=teams, previous_schedule=games, played_rounds=1,
                    home_forbidden=[dict(team=g["home"], rounds=[g["round"]])
                                    for g in games if g["round"] > 1])
        result = repair_dates(data, set(range(2, 12)), monotonic()+2,
                              allow_feasible=True, count_changes=True)
        self.assertEqual(result[0], 60)

    def test_exact_repair_cost_when_float_rounds_down(self):
        from unittest.mock import patch
        from solver import cp, orient_plan
        from verify_fresh import circle

        old = circle(list("ABCD"), 1)
        picks = [tv(str(i), 2, g["home"], g["away"], g["away"])
                 for i, g in enumerate(old) if g["round"] == 2]
        data = case(teams=list("ABCD"), previous_schedule=old, played_rounds=1,
                    mode="in_season", scored=["K23"], new_tv_picks=picks)
        with patch.object(cp.CpSolver, "objective_value", 1.9999999999999996):
            cost, result = orient_plan(data, [], monotonic()+1)
        self.assertEqual(cost, 2)
        self.assertEqual(cost, sum(g not in old for g in result["matches"]))
        validate(data, result["matches"])

    def test_forced_runs_allow_bye_and_reject_four_hosts(self):
        from solver import cp, restrict_forced_runs

        # A gra trzy razy u siebie. Spotkanie z B przy zamkniętym
        # stadionie B wymusiłoby czwartą taką kolejkę. Pauza jest legalna.
        data = case(teams=list("ABCDE"), allow_byes=True,
                    previous_schedule=[], played_rounds=0,
                    tv_picks=[tv(str(t), t, "A", b, "A") for t, b in enumerate("CDE", 1)],
                    home_forbidden=[dict(id="z", team="B", rounds=[4])])
        for play in (0, 1):
            model = cp.CpModel()
            meeting = model.new_bool_var("AB")
            model.add(meeting == play)
            restrict_forced_runs(model, data, {frozenset("AB"): {4: meeting}}, [4])
            expected = cp.INFEASIBLE if play else cp.OPTIMAL
            self.assertEqual(cp.CpSolver().solve(model), expected)

    def feasible(self, data, seconds=2.0):
        result = solve(data, seconds=seconds)
        self.assertEqual(result["status"], "FEASIBLE", result)
        matches = result["matches"]
        stats = validate(data, matches)
        if "breaks" in result.get("penalties", {}):
            self.assertEqual(stats["breaks"], result["penalties"]["breaks"])
        n = len(data["teams"])
        self.assertEqual(len(matches), data["legs"] * n * (n - 1) // 2)
        return matches

    def test_repair_generator_checks_original_and_repaired_schedules(self):
        from stress import mixed_instance, check_schedule

        data, witness = mixed_instance("K23", 94)
        check_schedule(data, witness)
        # Przeniesienie nowego wyboru do starych narusza historię transmisji.
        data["tv_picks"].extend(data.pop("new_tv_picks"))
        with self.assertRaises(ValueError):
            check_schedule(data, witness)

    @unittest.skipUnless(sys.platform == "linux", "Limity stosu pthread w Linuksie")
    def test_worker_count_respects_address_space(self):
        import resource
        from unittest.mock import patch
        from solver import engine

        for space, stack, expected in [(2**30, 2**31, 1), (2**30, 2**23, 2),
                                       (resource.RLIM_INFINITY, 2**31, 2),
                                       (2**30, resource.RLIM_INFINITY, 2)]:
            limits = {resource.RLIMIT_AS: (space, space), resource.RLIMIT_STACK: (stack, stack)}
            with patch.object(resource, "getrlimit", side_effect=limits.__getitem__):
                self.assertEqual(engine(1, workers=2).parameters.num_search_workers, expected)

    def test_repair_block_generator(self):
        from stress import repair_block, measure

        for n, length in [(16, 9), (25, 8), (25, 12), (25, 19)]:
            data, witness = repair_block(51000, n, length)
            picks = data["new_tv_picks"]
            self.assertEqual(len({p["round"] for p in picks}), length)
            self.assertGreater(min(p["round"] for p in picks), data["played_rounds"])
            self.assertEqual(measure(data, witness), length * (n//2))
        with self.assertRaises(ValueError):
            repair_block(51000, 16, 10)

    def test_repair_keeps_prefix_and_changes_only_required_host(self):
        data = case(teams=list("ABCD"))
        previous = self.feasible(data)
        last = previous[-1]
        data.update(mode="in_season", scored=["K23"], played_rounds=1,
                    previous_schedule=previous,
                    new_tv_picks=[tv("new", 3, last["away"], last["home"], last["away"])])
        repaired = self.feasible(data)
        self.assertEqual(sum(game not in previous for game in repaired), 1)
        self.assertTrue(all(g in repaired for g in previous if g["round"] == 1))

    def test_trade_counts_matches_and_ignores_byes(self):
        games = {1: [("A", "B")], 2: [("A", "C")], 3: [("B", "C")]}
        picks = [tv("move", 2, "A", "B")]
        for teams, expected in (("ABC", 2), ("ABCD", 4)):
            with self.subTest(teams=teams):
                if len(teams) == 4:
                    games = {1: [("A", "B"), ("C", "D")], 2: [("A", "C"), ("B", "D")],
                             3: [("B", "C"), ("A", "D")]}
                cost, plan = round_trade(games, picks, [1, 2, 3], teams, monotonic()+1)
                self.assertEqual(cost, expected)
                self.assertIn(("A", "B", 2), plan)
                for number in games:
                    clubs = [team for a, b, t in plan if t == number for team in (a, b)
                             if team is not None]
                    self.assertCountEqual(clubs, teams)

        # Dwie transmisje w trzech terminach. Czwarta kolejka pozwala
        # przenieść tylko osiem par, w tym przynajmniej jedną z czwartej.
        from verify_fresh import circle
        data = case(played_rounds=0, previous_schedule=circle(list("ABCDEFGH"), 1),
                    tv_picks=[tv("a", 2, "D", "E"), tv("b", 3, "E", "F")])
        _, plans = repair_options(data, {1, 2, 3}, [4], monotonic() + 1)
        self.assertEqual(len(plans), 1)
        cost, extra, plan = plans[0]
        self.assertEqual(cost, 8)
        self.assertEqual(extra, 4)
        dates = {frozenset((a, b)): t for a, b, t in plan}
        self.assertEqual(dates[frozenset("DE")], 2)
        self.assertEqual(dates[frozenset("EF")], 3)
        moved = [g for g in data["previous_schedule"] if g["round"] <= 4
                 and dates[frozenset((g["home"], g["away"]))] != g["round"]]
        self.assertEqual(len(moved), 8)
        self.assertTrue(any(g["round"] == 4 for g in moved))
        for t in range(1, 5):
            self.assertCountEqual([c for a, b, r in plan if r == t for c in (a, b)], data["teams"])

    def test_trade_filters_mandatory_bye_and_fixed_partner(self):
        pair = frozenset("AB")
        fixed = frozenset("CD")
        data = case(home_required=[dict(team="A", rounds=[2]), dict(team="B", rounds=[2])],
                    forbidden_match=[dict(teams=["A", "B"], rounds=[3])],
                    separated_matches=[dict(matches=[list(fixed), list(pair)], min_gap=3)])
        forbidden, gaps = trade_limits(data, {pair: 1, fixed: 7}, [1, 2, 5])
        self.assertEqual(forbidden[pair], {2, 3, 5})
        self.assertEqual(forbidden[frozenset(("A", None))], {2})
        self.assertEqual(gaps, [])

    def test_trade_gap_with_both_matches_moving(self):
        games = {1: [("A", "B")], 2: [("A", "C")], 3: [("B", "C")]}
        picks = [tv("move", 2, "A", "B")]
        previous = {frozenset(pair): t for t, pairs in games.items() for pair in pairs}
        data = case(separated_matches=[dict(matches=[list("AC"), list("BC")], min_gap=2)])
        limits = trade_limits(data, previous, [1, 2, 3])
        cost, plan = round_trade(games, picks, [1, 2, 3], "ABC", monotonic()+1, limits)
        self.assertEqual(cost, 2)
        self.assertIn(("A", "C", 1), plan)
        data["separated_matches"][0]["matches"] = [list("AB"), list("BC")]
        limits = trade_limits(data, previous, [1, 2, 3])
        _, plan = round_trade(games, picks, [1, 2, 3], "ABC", monotonic()+1, limits)
        self.assertIsNone(plan)

    def test_closure_and_tv_force_only_one_change(self):
        data = case(teams=list("ABCD"))
        previous = self.feasible(data)
        game = previous[-1]
        data.update(mode="in_season", scored=["K23"], played_rounds=1,
                    previous_schedule=previous,
                    home_forbidden=[dict(id="closed", team=game["home"], rounds=[3])],
                    new_tv_picks=[tv("new", 3, game["home"], game["away"], game["away"])])
        answer = repair_hosts(data)
        self.assertIsNotNone(answer)
        self.assertEqual(sum(g not in previous for g in answer["matches"]), 1)
        self.assertEqual(answer, solve(data))

    def test_new_tv_cannot_reverse_played_match(self):
        data = case()
        previous = self.feasible(data)
        first = previous[0]
        data.update(mode="in_season", scored=["K23"], played_rounds=1,
                    previous_schedule=previous,
                    new_tv_picks=[tv("new", 1, first["away"], first["home"], first["away"])])
        self.impossible(data)

    def test_large_league_break_bound(self):
        data = case(teams=[str(i) for i in range(16)], scored=["K3"])
        games = self.feasible(data, seconds=18)
        self.assertEqual(validate(data, games)["breaks"], 14)

    def test_mirrored_rotation_respects_tv_and_reaches_lower_bound(self):
        from stress import instance

        data, _ = instance("K3", 45)
        games = self.feasible(data, seconds=5)
        self.assertEqual(validate(data, games)["breaks"], 66)

    def test_league_rotation_hits_minimum_without_building_full_model(self):
        from unittest.mock import patch

        for legs, category in [(1, "K5"), (2, "L5")]:
            data = case(scored=[category], legs=legs)
            saved = []
            with patch("solver.planning.Season", side_effect=AssertionError):
                answer = solve(data, seconds=4, on_result=saved.append)
            self.assertEqual(saved, [answer])
            self.assertEqual(validate(data, answer["matches"])["breaks"],
                             (len(data["teams"])-2) * (1 if legs == 1 else 3))

    def test_rotation_skips_two_forced_breaks_but_full_model_can_solve(self):
        from unittest.mock import patch

        data = case(scored=["K5"], home_required=[
            dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        with patch("solver.planning.rotation", side_effect=AssertionError):
            self.feasible(data, seconds=2)

    def test_rotation_preserves_search_for_bonuses_and_short_streaks(self):
        from unittest.mock import patch

        for options in [dict(scored=["K5", "K6"]),
                        dict(scored=["L5"], legs=2, max_streak=2)]:
            with self.subTest(options=options), \
                    patch("solver.planning.try_rotation", side_effect=AssertionError), \
                    patch("solver.planning.hard_search", return_value=None) as fallback:
                solve(case(**options), seconds=1)
                fallback.assert_called_once()

    def test_failed_rotation_falls_back_to_full_model(self):
        from unittest.mock import patch

        data = case(teams=[str(i) for i in range(16)], scored=["K3"])
        with patch("solver.planning.rotation", return_value=None) as rotation:
            self.feasible(data, seconds=5)
            self.assertTrue(rotation.called)

    def test_odd_positions_preserve_every_valid_rotation(self):
        from itertools import permutations
        from solver.circle import odd_positions

        names = list("ABCDE")
        # W kole pięcioklubowym w kolejce t gospodarzami są t-1 i t+2.
        homes = [[int((p-t) % 5 in (4, 2)) for p in range(5)] for t in range(5)]
        for reverse in (False, True):
            for order in permutations(names):
                first, second = order[4], order[1]
                host = second if reverse else first
                data = case(teams=names, legs=2, allow_byes=True,
                            tv_picks=[tv("p", 1, first, second, host),
                                      tv("q", 8, second, order[3])],
                            home_forbidden=[dict(team=order[0], rounds=[1, 6])],
                            home_required=[dict(team=second if not reverse else first, rounds=[6])])
                domains = odd_positions(data, homes)
                self.assertIsNotNone(domains)
                for pos, club in enumerate(order):
                    self.assertIn(pos, domains[club])

    def test_odd_positions_reject_only_inconsistent_circle(self):
        from solver.circle import odd_positions

        homes = [[int((p-t) % 5 in (4, 2)) for p in range(5)] for t in range(5)]
        data = case(teams=list("ABCDE"), allow_byes=True,
                    tv_picks=[tv("p", 1, "A", "B"), tv("q", 2, "B", "C"),
                              tv("r", 3, "C", "D"), tv("s", 4, "D", "A")])
        # Każde dwa kolejne mecze przesuwają pozycję o dwa modulo pięć.
        # Cykl czterech spotkań wymagałby p(A) = p(A) + 4 modulo pięć.
        self.assertIsNone(odd_positions(data, homes))

    def test_odd_rotation_preserves_byes_under_mirroring(self):
        from stress import mixed_instance

        data, _ = mixed_instance("K4", 151)
        data["max_streak"] = 2
        games = self.feasible(data, seconds=3)
        for t in range(1, 26):
            participants = {g[key] for g in games if g["round"] == t for key in ("home", "away")}
            bye, = set(data["teams"]) - participants
            self.assertFalse(any(g["round"] == t + 25 and bye in (g["home"], g["away"])
                                 for g in games))

    def test_forced_breaks_map_mirror_and_tv_guest(self):
        data = case(legs=2, tv_picks=[tv("tv", 1, "A", "B", "A")],
                    home_forbidden=[dict(id="f", team="A", rounds=[9])],
                    home_required=[dict(id="h", team="B", rounds=[9])])
        # Wiosenna kolejka 9 odwraca role w kolejce 2. A ma DD, B ma WW.
        quality = Quality(Season(data), self.fail)
        self.assertEqual(quality.forced_breaks(), [1, 1, 0, 0, 0, 0, 0, 0])

        # Sama para TV wiosną oraz zamknięcie A wystarczą do ustalenia
        # ról obu klubów jesienią. Kolejność drużyn w parze jest dowolna.
        for pair in (("A", "B"), ("B", "A")):
            with self.subTest(pair=pair):
                data = case(legs=2, tv_picks=[tv("tv", 9, *pair)],
                            home_required=[dict(id="h", team="A", rounds=[1])],
                            home_forbidden=[dict(id="f", team="A", rounds=[9]),
                                            dict(id="g", team="B", rounds=[1])])
                quality = Quality(Season(data), self.fail)
                self.assertEqual(quality.forced_breaks(), [1, 1, 0, 0, 0, 0, 0, 0])

    def test_balanced_rounds_force_opposite_breaks(self):
        from solver.bounds import balanced_breaks, break_lower_bound

        # A i B grają u siebie w obu kolejkach. Zatem C i D muszą
        # dwukrotnie zagrać na wyjeździe, choć ich role nie są podane.
        phases = [[(0, 1), (1, 0)], [(0, 1), (1, 0)], [], []]
        self.assertEqual(balanced_breaks(phases, 3), 4)
        self.assertEqual(break_lower_bound(phases, 3, 1), 4)
        data = case(teams=list("ABCD"), scored=["K3"], home_required=[
            dict(id=club, team=club, rounds=[1, 2]) for club in "AB"])
        quality = Quality(Season(data), self.fail)
        self.assertEqual(quality.minimum + quality.minimum_slack(), 4)

    def test_zero_break_clubs_need_opposite_phases(self):
        from solver.bounds import break_lower_bound

        # Tylko dwa kluby mogą uniknąć przerw. Oba mają tę samą fazę,
        # więc przynajmniej jeden z nich musi zmienić ją przed ich meczem.
        phases = [[(0, 1)], [(0, 1)], [(0, 0), (1, 1)], [(0, 0), (2, 1)]]
        self.assertEqual(break_lower_bound(phases, 3, 1), 4)
        self.assertGreaterEqual(break_lower_bound(phases, 3, 2), 10)

    def test_repeated_endpoints_require_even_break_counts(self):
        from solver.bounds import break_lower_bound, forced_breaks, repeated_endpoints

        phases = [[(0, 1), (6, 1)]] * 3 + [[] for _ in range(5)]
        self.assertEqual(repeated_endpoints(phases, forced_breaks(phases), 7), (4, {1, 2}))
        self.assertEqual(break_lower_bound(phases, 7, 1), 10)
        self.assertEqual(break_lower_bound(phases, 7, 2), 22)
        # Zmiany wymuszone pośrodku są już uwzględnione. Nie licz ich drugi raz.
        phases[0] = [(0, 1), (2, 0), (6, 1)]
        phases[1] = [(0, 1), (5, 1)]
        self.assertEqual(repeated_endpoints(phases, forced_breaks(phases), 7), (2, set()))

    def test_paired_start_gives_extra_breaks_to_matching_endpoints(self):
        data = case(scored=["K3"], home_required=[
            dict(id=club, team=club, rounds=[1, 7]) for club in "FGH"
        ])
        quality = K3Quality(Season(data), lambda answer: None)
        self.assertFalse(quality.paired_start(monotonic()+1, flexible_clubs=3))
        self.assertFalse(quality.prepared)
        # Domyślna ćwiartka ligi to dwa kluby. Tu potrzebne są cztery.
        self.assertTrue(quality.paired_start(monotonic()+2))
        self.assertEqual(validate(data, quality.matches)["breaks"], 10)

    def test_endpoint_generator_has_feasible_witness_above_basic_bound(self):
        from verify_k3_endpoints import endpoint_case
        from solver.bounds import break_lower_bound, fixed_phases

        for seed in (319000, 319001):
            data, games = endpoint_case(24, seed, 3)
            self.assertEqual(len(data["home_required"]), 3)
            bound = break_lower_bound(fixed_phases(data), 23, data["legs"])
            self.assertEqual(bound, 26 if data["legs"] == 1 else 70)
            self.assertLessEqual(bound, validate(data, games)["breaks"])

    def test_tv_only_endpoint_case_skips_unattainable_minimum(self):
        from unittest.mock import patch
        from verify_k3_endpoints import endpoint_case
        from solver.bounds import break_lower_bound, fixed_phases

        for seed in (319000, 319001):
            data, games = endpoint_case(24, seed, 3, via_tv=True)
            self.assertNotIn("home_required", data)
            self.assertEqual(sum("home" in p for p in data["tv_picks"]), 6)
            bound = break_lower_bound(fixed_phases(data), 23, data["legs"])
            self.assertGreaterEqual(bound, 26 if data["legs"] == 1 else 70)
            self.assertLessEqual(bound, validate(data, games)["breaks"])
            quality = K3Quality(Season(data), self.fail)
            with patch("solver.k3.engine", side_effect=AssertionError):
                self.assertFalse(quality.paired_start(monotonic()+1, flexible_clubs=0,
                                                      retry_until=monotonic()+3))

    def test_break_lower_bound_never_excludes_witness(self):
        from stress import mixed_instance, split_instance

        for generator in (mixed_instance, split_instance):
            for seed in range(42, 48):
                with self.subTest(seed=seed, generator=generator.__name__):
                    data, witness = generator("K3", seed)
                    quality = Quality(Season(data), self.fail)
                    bound = quality.minimum + quality.minimum_slack()
                    self.assertLessEqual(bound, validate(data, witness)["breaks"])
                    self.assertEqual(bound % 2, 0)

    def test_open_start_preserves_candidate_when_roles_time_out(self):
        from unittest.mock import patch

        data = case(legs=2, scored=["K3"], tv_picks=[tv("spring", 10, "A", "B", "B")])
        answers = []
        quality = K3Quality(Season(data), answers.append)
        quality.prepare()
        with patch.object(quality, "reorient", return_value=None) as retry:
            self.assertTrue(quality.open_start(monotonic()+2))
            retry.assert_called_once()
        self.assertEqual(len(answers), 1)
        result = answers[0]
        self.assertEqual(validate(data, result["matches"])["breaks"], result["penalties"]["breaks"])

    def test_shuffled_k3_witness(self):
        from stress import shuffled_instance, check_schedule

        for n in (16, 20, 24):
            for seed in (60004, 60009):
                data, games = shuffled_instance("K3", seed, n)
                self.assertEqual(data["legs"], 1 + seed % 2)
                check_schedule(data, games)

    def test_alternation_is_only_a_preference_for_the_first_plan(self):
        from unittest.mock import patch
        from solver.quality import cp

        # Dwa odcinki z wymuszonymi przerwami. CP-SAT musi móc wybrać
        # przerwę nawet wtedy, gdy strategia próbuje najpierw wartości 0.
        data = case(scored=["K3"], home_required=[
            dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        answers = []
        quality = K3Quality(Season(data), answers.append)
        quality.prepare()
        self.assertEqual(quality.forced_breaks()[0], 2)
        probe = cp.CpSolver()
        probe.parameters.num_search_workers = 1
        with patch("solver.k3.engine", return_value=probe):
            self.assertTrue(quality.bounded_start(monotonic()+2))
        self.assertEqual(probe.parameters.search_branching, cp.FIXED_SEARCH)
        self.assertTrue(probe.parameters.stop_after_first_solution)
        validate(data, answers[0]["matches"])
        self.assertEqual(len(quality.x.model.proto.search_strategy), 0)

        retry = cp.CpSolver()
        with patch("solver.k3.engine", return_value=retry), patch.object(
                retry, "solve", return_value=cp.UNKNOWN):
            self.assertFalse(quality.bounded_start(monotonic()+2))
        self.assertNotEqual(retry.parameters.search_branching, cp.FIXED_SEARCH)
        self.assertEqual(quality.matches, answers[0]["matches"])

    def test_alternation_falls_back_to_automatic_search(self):
        from unittest.mock import patch
        from solver.quality import cp

        data = case(scored=["K3"], home_required=[
            dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        quality = K3Quality(Season(data), self.fail)
        strategies = []

        def timeout(probe, model):
            strategies.append(probe.parameters.search_branching)
            return cp.UNKNOWN

        with patch.object(cp.CpSolver, "solve", timeout):
            self.assertFalse(quality.bounded_start(monotonic()+3))
            self.assertGreater(len(strategies), 1)
            self.assertEqual(strategies[0], cp.FIXED_SEARCH)
            self.assertNotIn(cp.FIXED_SEARCH, strategies[1:])
            strategies.clear()
            self.assertFalse(quality.bounded_start(monotonic()+3, short_budget=True))
            self.assertTrue(strategies)
            self.assertNotIn(cp.FIXED_SEARCH, strategies)

    def test_bounded_start_allows_mandatory_breaks(self):
        # Cztery przerwy wymagane przez cztery grupy po dwa mecze w domu.
        data = case(teams=[str(i) for i in range(16)], scored=["K3"],
                    home_required=[dict(id="h", team="0", rounds=[1, 2, 4, 5, 7, 8, 10, 11])])
        quality = K3Quality(Season(data), self.fail)
        self.assertEqual(quality.forced_breaks()[0], 4)
        self.feasible(data, seconds=4)

    def impossible(self, data):
        result = solve(data, seconds=2.0)
        self.assertEqual(result["status"], "INFEASIBLE_PROVEN", result)
        return result

    def test_example_from_rules(self):
        data = case(
            teams="Legia Polonia Wisla Lech Rakow Jagiellonia Pogon Gornik".split(),
            tv_picks=[tv("TV1", 3, "Legia", "Wisla"), tv("TV2", 5, "Lech", "Rakow", "Lech")],
            security_pairs=[dict(id="B1", teams=["Legia", "Polonia"])],
        )
        matches = self.feasible(data)
        self.assertTrue(any(m["round"] == 5 and m["home"] == "Lech" and
                            m["away"] == "Rakow" for m in matches))

    def test_qualification_four_fixed_home_games(self):
        picks = [tv(str(i), i, t, "A", "A") for i, t in enumerate("BCDE", 1)]
        self.impossible(case(tv_picks=picks))
        self.feasible(case(tv_picks=picks[:-1]))

    def test_tv_unsat_core(self):
        # Pierwsza kolejka pozostawia tylko G i H. Ich mecz jest już w piątej.
        picks = [tv("01", 1, "A", "B"), tv("02", 1, "C", "D"),
                 tv("03", 1, "E", "F"), tv("04", 5, "G", "H")]
        self.impossible(case(tv_picks=picks))
        data = case(tv_picks=picks, security_pairs=[dict(id="B1", teams=["A", "C"])],
                    scored=["K19", "K20"])
        result = self.impossible(data)
        # W tym przypadku istnieje tylko jeden rdzeń. Dopuszczamy kody H1–H6.
        core = set(result["conflict"]) - {f"H{i}" for i in range(1, 7)}
        self.assertEqual(core, {pick["id"] for pick in picks})
        for key in sorted(core):
            with self.subTest(removed=key):
                self.feasible(case(tv_picks=[p for p in picks if p["id"] != key]))

    def test_security_pair_away_twice(self):
        # Obie strony pary mogą być gośćmi tylko przy jednej rundzie.
        data = case(tv_picks=[tv("T1", 3, "A", "C", "C"), tv("T2", 3, "B", "D", "D")],
                    security_pairs=[dict(id="B", teams=["A", "B"])])
        self.feasible(data)
        self.impossible(dict(data, legs=2))

    def test_two_security_pairs_sharing_team(self):
        data = case(legs=2, security_pairs=[dict(id="W", teams=["A", "B"]),
                                            dict(id="K", teams=["B", "C"])])
        self.impossible(data)

    def test_mirror_preserves_order_and_swaps_venues(self):
        data = case(legs=2, tv_picks=[tv("T", 10, "A", "B", "B")])
        fixtures = {(m["round"], m["home"], m["away"]) for m in self.feasible(data)}
        self.assertIn((3, "A", "B"), fixtures)
        for r, h, a in fixtures:
            if r <= 7:
                self.assertIn((r + 7, a, h), fixtures)

    def test_streak_across_legs(self):
        # Jesienią 6, 7 oraz wiosną 8, 9 to jedna seria czterech spotkań.
        self.impossible(case(legs=2, home_required=[dict(id="R", team="A", rounds=[6, 7, 8, 9])]))

    def test_mirror_home_forbidden_and_match_ban(self):
        data = case(legs=2, tv_picks=[tv("T", 2, "A", "B")],
                    home_forbidden=[dict(id="Z", team="A", rounds=[2, 4])],
                    home_required=[dict(id="N", team="A", rounds=[9])])
        self.feasible(data)
        self.impossible(dict(data, forbidden_match=[dict(id="M", teams=["B", "A"], rounds=[9])]))
        self.impossible(dict(data, home_required=[dict(id="N", team="A", rounds=[2])]))

    def test_separation_all_occurrences(self):
        # Odległość między 1 i 7 wynosi 6, ale rewanż z 1 wypada w 8.
        gap = dict(id="R", matches=[["B", "A"], ["C", "D"]], min_gap=2)
        data = case(legs=2, tv_picks=[tv("T1", 1, "A", "B"), tv("T2", 7, "D", "C")],
                    separated_matches=[gap])
        self.impossible(data)
        self.feasible(dict(data, legs=1))
        # Odległość równa min_gap jest dozwolona.
        self.feasible(dict(data, tv_picks=[tv("T1", 1, "A", "B"), tv("T2", 6, "C", "D")]))

    def test_security_group_mirror(self):
        group = dict(id="G", teams=list("ABC"), max_home=1)
        self.impossible(case(legs=2, security_groups=[group]))
        self.feasible(case(legs=2, security_groups=[dict(group, max_home=2)]))

    def test_max_streak_is_fixed_in_core(self):
        data = case(max_streak=2, scored=["K18", "K19", "K20"],
                    home_required=[dict(id="N1", team="A", rounds=[2, 3, 4]),
                                   dict(id="N2", team="B", rounds=[1])])
        result = self.impossible(data)
        self.assertIn("N1", result["conflict"])
        self.assertNotIn("N2", result["conflict"])
        self.feasible(dict(data, max_streak=3, scored=[]))

    def test_soft_rules_do_not_change_feasibility(self):
        # Trzy mecze u siebie wymuszają naruszenie K6, K7 i K8 przy legalnej serii.
        data = case(scored=["K5", "K6", "K7", "K8"], max_breaks_per_team=1,
                    home_required=[dict(id="N", team="A", rounds=[1, 2, 3])])
        stats = validate(data, self.feasible(data))
        for code in ("K6", "K7", "K8"):
            self.assertFalse(stats[code])

    def test_odd_without_byes(self):
        result = solve(case(teams=list("ABCDEFG")), seconds=2.0)
        self.assertEqual(result["status"], "INVALID_INPUT")
        self.assertTrue(result["reason"])

    def test_bye_interrupts_streak_and_breaks(self):
        # A ma dwa mecze domowe, pauzę i znowu dwa mecze domowe.
        games = ["AC DB", "AB ED", "BE CD", "AE BC", "AD EC"]
        picks = [tv(f"T{r}{a}", r, a, b, a) for r, row in enumerate(games, 1)
                 for a, b in row.split()]
        data = case(teams=list("ABCDE"), allow_byes=True, max_streak=2, tv_picks=picks)
        stats = validate(data, self.feasible(data))
        self.assertEqual(stats["breaks"], 7)

    def test_16_teams_multiple_cities(self):
        teams = ["01", "1", "ŁKS", "Pogoń"] + [f"Klub {i}" for i in range(12)]
        data = case(teams=teams, scored=["L4"],
                    security_pairs=[dict(id=str(i), teams=teams[i:i+2]) for i in (0, 2, 4)],
                    security_groups=[dict(id="G", teams=teams[6:9], max_home=2)])
        for legs in (1, 2):
            with self.subTest(legs=legs):
                self.feasible(dict(data, legs=legs), seconds=6.0)


    def test_known_lower_bounds(self):
        # W tych przykładach dolne ograniczenia da się osiągnąć.
        from pathlib import Path
        import json
        for name, count in (("quality", 6), ("mirror", 18), ("league16", 42)):
            with self.subTest(name=name):
                data = json.loads((Path(__file__).parent / "examples" / (name+".json")).read_text(encoding="utf8"))
                stats = validate(data, self.feasible(data, seconds=8))
                self.assertEqual(stats["breaks"], count)
                if name == "quality":
                    self.assertTrue(all(stats[k] for k in ("K6", "K7", "K8")))

    def test_timeout_is_unknown(self):
        self.assertEqual(solve(case(), seconds=0)["status"], "UNKNOWN")

    def test_non_tv_conflict_core(self):
        data = case(legs=2, scored=["K19", "K20"],
                    tv_picks=[tv("T", 10, "A", "B", "B")],
                    home_forbidden=[dict(id="F", team="A", rounds=[3])],
                    home_required=[dict(id="N", team="G", rounds=[1])])
        self.assertEqual(set(self.impossible(data)["conflict"]), {"T", "F"})


if __name__ == "__main__":
    unittest.main()
