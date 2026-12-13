from time import monotonic

from check import validate
from tests.helpers import ScheduleTest, case, tv


class PropagationTests(ScheduleTest):
    def test_date_propagation_preserves_all_small_calendars(self):
        from itertools import combinations, permutations, product

        from kolejka.forced_dates import propagate_dates

        # Trzy drużyny i pauza. Rozłączne pary mają ten sam termin.
        pairs = list(combinations(range(4), 2))
        calendars = [p + p[::-1] for p in permutations(range(3))]
        for exclusions in product(range(3), repeat=len(pairs)):
            banned = [{t} for t in exclusions]
            possible = [
                plan for plan in calendars if all(t not in row for t, row in zip(plan, banned))
            ]
            result = propagate_dates(3, pairs, banned, monotonic() + 1)
            self.assertEqual(banned, [{t} for t in exclusions])
            if result is None:
                self.assertFalse(possible)
                continue
            self.assertTrue(all(old <= new for old, new in zip(banned, result)))
            kept = [plan for plan in calendars if all(t not in row for t, row in zip(plan, result))]
            self.assertEqual(kept, possible)

    def test_singleton_opponent_forces_the_bye_and_other_rounds(self):
        from itertools import combinations

        from kolejka.forced_dates import propagate_dates

        pairs = list(combinations(range(4), 2))
        # W kolejce 0 klub 0 może grać wyłącznie z 1. Pauzuje wtedy 2.
        # Para 0–2 po wykluczeniu kolejki 0 i 2 ma tylko kolejkę 1.
        banned = [set(), {0, 2}, {0}, set(), set(), set()]
        result = propagate_dates(3, pairs, banned, monotonic() + 1)
        self.assertEqual([set(range(3)) - row for row in result], [{0}, {1}, {2}, {2}, {1}, {0}])
        with self.assertRaises(TimeoutError):
            propagate_dates(3, pairs, banned, monotonic() - 1)
        banned[-1] = {0}
        self.assertIsNone(propagate_dates(3, pairs, banned, monotonic() + 1))

    def test_resampling_preserves_every_domain_size_and_witness(self):
        from copy import deepcopy

        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import calendar_union, resample_dates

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

        from kolejka.matchings import restricted_schedule
        from tests.fixtures.restricted_dates import restricted_dates

        data, _ = restricted_dates(25, 117, 3, 6, roles=55)
        with (
            patch("kolejka.matchings.balanced_byes", return_value=None),
            patch("kolejka.matchings.matching_layers", return_value=[1]),
            patch("kolejka.matchings.stadium_preferences", return_value=(1, 2, 3)),
            patch("kolejka.matchings.streak_preferences", return_value=(4, 5, 6)),
            patch("kolejka.matchings.likely_dates", return_value=None) as dates,
            patch("kolejka.matchings.supported_dates", return_value=None) as fallback,
        ):
            self.assertIsNone(restricted_schedule(data, monotonic() + 3))
        self.assertEqual(dates.call_args.kwargs["preferences"], (1, 2))
        self.assertEqual(dates.call_args.kwargs["streaks"], (4,))
        fallback.assert_called_once()

    def test_perturbations_reuse_the_first_draw(self):
        from unittest.mock import patch

        import numpy as np

        from kolejka.matchings import likely_dates

        bias = np.array([2.0, 1.0, 1.0, 1.0, 1.0, 0.05])
        observed = []

        def observe(n, layers, weights):
            observed.append(weights.copy())
            return np.full_like(weights, 1 / n)

        trials = [("random", None), ("perturbed", bias), ("stronger", bias), ("random", None)]
        with (
            patch("kolejka.matchings.matching_marginals", observe),
            patch("kolejka.matchings.monotonic", return_value=0),
            patch("kolejka.matchings.date_trials", return_value=trials),
        ):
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

        from kolejka.bye_dates import prefer_byes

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
        from kolejka.matchings import date_trials

        retries = []
        attempts = date_trials(25, ["stadium"], ["streak"], retries)
        seen = []
        for kind, bias in attempts:
            seen.append((kind, bias))
            if kind == "streaks":
                retries.append("late")
        self.assertEqual(
            seen[:3], [("initial", None), ("stadiums", "stadium"), ("streaks", "streak")]
        )
        self.assertEqual(seen[6:8], [("random", None), ("byes", "late")])
        self.assertEqual(seen.count(("random", None)), 5)

    def test_compact_matching_layers_preserve_every_marginal(self):
        from itertools import combinations

        import numpy as np

        from kolejka.matching_dp import (
            compact_layers,
            matching_layers,
            matching_marginals,
        )

        n = 7
        pairs = list(combinations(range(n + 1), 2))
        banned = [{(a + b) % n, (a + b + 1) % n} for a, b in pairs]
        layers = matching_layers(n, pairs, banned, monotonic() + 1)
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
        from itertools import groupby, product

        import numpy as np

        from kolejka.role_weights import role_balance

        # Każda kolumna odpowiada innemu układowi znanych ról jednego klubu.
        roles = np.array(list(product((-1, 0, 1), repeat=5))).T
        for limit in (1, 2, 3):
            legal = np.array(
                [
                    s
                    for s in product((-1, 1), repeat=5)
                    if all(len(list(group)) <= limit for _, group in groupby(s))
                ]
            )
            result = role_balance(roles, limit)
            for column, actual in zip(roles.T, result.T):
                valid = legal[np.all((column == 0) | (legal == column), axis=1)]
                expected = valid.mean(axis=0) if len(valid) else column
                np.testing.assert_allclose(actual, expected)

    def test_streak_weights_keep_every_date_available(self):
        from itertools import combinations

        import numpy as np

        from kolejka.role_weights import streak_preferences

        data = case(
            teams=list("ABCDE"),
            allow_byes=True,
            home_required=[dict(team="A", rounds=[1, 2, 3])],
            home_forbidden=[dict(team="B", rounds=[4])],
        )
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

        from kolejka.host_changes import date_change_bound
        from tests.fixtures.leagues import circle

        for names in ("ABC", "ABCD"):
            old = [g for g in circle(list("ABCD"), 1) if g["home"] in names and g["away"] in names]
            future = [g for g in old if g["round"] > 1]
            data = case(
                teams=list(names),
                allow_byes=len(names) == 3,
                mode="in_season",
                previous_schedule=old,
                played_rounds=1,
                home_forbidden=[dict(id="B", team=future[0]["home"], rounds=[2])],
            )
            bound = date_change_bound(data)
            self.assertEqual(bound, len(future))
            costs = []
            for first in combinations(range(len(future)), len(future) // 2):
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
