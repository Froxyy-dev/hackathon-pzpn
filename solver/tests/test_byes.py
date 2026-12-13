from time import monotonic

from check import validate
from tests.helpers import ScheduleTest, case


class ByesTests(ScheduleTest):
    def test_extra_bans_preserve_the_calendar_witness(self):
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import calendar_union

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
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import calendar_union

        data, games = calendar_union(9, 505, 1)
        self.assertTrue(all(len(rule["rounds"]) == 8 for rule in data["forbidden_match"]))
        self.assertEqual(measure(data, games), validate(data, games)["breaks"])
        for count in (0, 9):
            with self.assertRaises(ValueError):
                calendar_union(9, 505, count)

    def test_balanced_byes_match_three_rotations(self):
        from itertools import combinations

        from kolejka.bye_dates import balanced_byes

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

        from kolejka.matchings import restricted_schedule
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

        data, _ = restricted_dates(9, 505, 1)
        # Każdy klub miałby pauzę tylko w pierwszej kolejce.
        impossible = {(i, 0) for i in range(9)}
        with patch("kolejka.matchings.balanced_byes", return_value=impossible) as propose:
            result = restricted_schedule(data, monotonic() + 3)
        propose.assert_called_once()
        self.assertIsNotNone(result)
        measure(data, result)

    def test_bye_proposal_still_respects_stadium_bans(self):
        from itertools import combinations
        from unittest.mock import patch

        from kolejka.matchings import try_byes

        pairs = list(combinations(range(6), 2))
        banned = [set() for pair in pairs]
        banned[pairs.index((0, 5))].add(1)
        byes = {(i, t) for i in range(5) for t in (0, 1)}
        with patch("kolejka.matchings.matching_layers", side_effect=TimeoutError) as build:
            self.assertIsNone(try_byes(5, pairs, banned, byes, monotonic() + 1))
        trial = build.call_args.args[2]
        self.assertEqual(trial[pairs.index((0, 5))], {1, 2, 3, 4})
        self.assertEqual(banned[pairs.index((0, 5))], {1})

    def test_stadium_restart_keeps_preferences_local(self):
        from unittest.mock import patch

        import numpy as np

        from kolejka.matchings import likely_dates

        pairs = [(0, 1), (2, 3)]
        first = np.array([2.0, 1.0, 1.0, 1.0, 1.0, 1.0])
        second = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 0.05])
        observed = []

        def observe(n, layers, weights):
            observed.append(weights.copy())
            q = np.full((n, len(pairs)), 1 / n)
            if len(observed) == 161:
                q[0] = 1
            return q.ravel()

        with (
            patch("kolejka.matchings.matching_marginals", observe),
            patch("kolejka.matchings.monotonic", return_value=0),
        ):
            dates = likely_dates(3, pairs, None, 10, preferences=(first, second))
        self.assertEqual(dates, [0, 0])
        np.testing.assert_array_equal(observed[0], np.ones(6))
        np.testing.assert_array_equal(observed[80], first)
        np.testing.assert_array_equal(observed[160], second)

    def test_stadium_preferences_fold_return_dates_without_removing_byes(self):
        from itertools import combinations

        import numpy as np

        from kolejka.matchings import matching_layers, stadium_preferences

        data = case(
            teams=list("ABCDE"),
            legs=2,
            allow_byes=True,
            home_forbidden=[dict(team="A", rounds=[6])],
            home_required=[dict(team="B", rounds=[6])],
        )
        pairs = list(combinations(range(6), 2))
        layers = matching_layers(5, pairs, [()] * len(pairs), monotonic() + 2)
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

        from kolejka.matchings import stadium_preferences

        data = case(
            teams=list("ABCDE"),
            allow_byes=True,
            home_forbidden=[dict(team="A", rounds=[1])],
            home_required=[dict(team="B", rounds=[1])],
        )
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
        from kolejka.matchings import restricted_schedule
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import add_bye_bans, calendar_union

        data, games = calendar_union(25, 351001, 1)
        add_bye_bans(data, games, 25)
        plan = restricted_schedule(data, monotonic() + 4)
        measure(data, plan)
        for rule in data["home_forbidden"]:
            day = rule["rounds"][0]
            self.assertFalse(
                any(g["round"] == day and rule["team"] in (g["home"], g["away"]) for g in plan)
            )
        with self.assertRaises(ValueError):
            add_bye_bans(case(), [], 1)

    def test_large_bye_trial_uses_weights_then_exact_search(self):
        from unittest.mock import patch

        from kolejka.matchings import try_byes

        for weighted in ([0], None):
            with (
                self.subTest(weighted=weighted),
                patch("kolejka.matchings.matching_layers", return_value=[1]),
                patch("kolejka.matchings.likely_dates", return_value=weighted) as weights,
                patch("kolejka.matchings.supported_dates", return_value=[1]) as exact,
            ):
                until = monotonic() + 2
                dates = try_byes(25, [(0, 25)], [set()], {(0, 0), (0, 1)}, until)
                weights.assert_called_once_with(
                    25, [(0, 25)], [1], until, preferences=(), streaks=()
                )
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

        from kolejka.matching_dp import matching_layers, matching_support

        n = 7
        pairs = list(combinations(range(n + 1), 2))
        rng = Random(774)
        # Każda kolejka zachowuje co najmniej jedno skojarzenie.
        banned = [
            {t for t in range(n) if rng.random() < 0.3 and a // 2 != b // 2} for a, b in pairs
        ]
        layers = matching_layers(n, pairs, banned, monotonic() + 2)
        counts, together = matching_support(n, pairs, layers, monotonic() + 2)
        singles = [Counter() for _ in range(n)]
        doubles = [Counter() for _ in range(n)]
        for row in combinations(range(len(pairs)), 4):
            if len({v for k in row for v in pairs[k]}) != n + 1:
                continue
            for t in range(n):
                if not any(t in banned[k] for k in row):
                    singles[t].update(row)
                    doubles[t].update(combinations(row, 2))
        self.assertEqual(counts, singles)
        self.assertEqual(together, doubles)
        self.assertIsNone(matching_support(n, pairs, layers, monotonic() - 1))
