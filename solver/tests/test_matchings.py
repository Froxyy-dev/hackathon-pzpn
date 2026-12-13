from time import monotonic

from tests.helpers import ScheduleTest, tv


class MatchingsTests(ScheduleTest):
    def test_matching_counters_at_power_of_two(self):
        from itertools import combinations

        from kolejka.matching_dp import matching_layers, matching_support

        # Stały mecz i rozłączny cykl długości cztery. Cykl można
        # pokryć na dwa sposoby, a mecz 0–1 należy do obu skojarzeń.
        pairs = list(combinations(range(6), 2))
        allowed = {(0, 1), (2, 3), (3, 4), (4, 5), (2, 5)}
        banned = [set() if pair in allowed else set(range(5)) for pair in pairs]
        layers = matching_layers(5, pairs, banned, monotonic() + 2)
        singles, joint = matching_support(5, pairs, layers, monotonic() + 2)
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

        from kolejka.matching_dp import matching_layers, matching_support

        # Dziesięć wierzchołków wraz z pauzą. Po wskazaniu jednego
        # meczu zostaje 7·5·3 skojarzeń, po dwóch rozłącznych 5·3.
        pairs = list(combinations(range(10), 2))
        layers = matching_layers(9, pairs, [()] * len(pairs), monotonic() + 2)
        singles, joint = matching_support(9, pairs, layers, monotonic() + 2)
        for t in range(9):
            self.assertEqual(singles[t], dict.fromkeys(range(len(pairs)), 105))
            for a, b in combinations(range(len(pairs)), 2):
                disjoint = set(pairs[a]).isdisjoint(pairs[b])
                self.assertEqual(joint[t].get((a, b), 0), 15 if disjoint else 0)

    def test_restricted_dates_with_roles_preserves_original_lists(self):
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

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

        from kolejka.matching_dp import matching_layers
        from kolejka.matchings import supported_dates
        from tests.fixtures.restricted_dates import restricted_dates

        data, _ = restricted_dates(9, 491, 3)
        names = data["teams"] + [None]
        pairs = list(combinations(range(10), 2))
        blocked = {
            frozenset(rule["teams"]): {r - 1 for r in rule["rounds"]}
            for rule in data["forbidden_match"]
        }
        banned = [blocked.get(frozenset((names[a], names[b])), set()) for a, b in pairs]
        layers = matching_layers(9, pairs, banned, monotonic() + 2)
        dates = supported_dates(9, pairs, layers, monotonic() + 2)
        self.assertEqual(len(dates), len(pairs))
        self.assertTrue(all(t not in ban for t, ban in zip(dates, banned)))
        self.assertEqual(
            {(i, t) for pair, t in zip(pairs, dates) for i in pair},
            {(i, t) for i in range(10) for t in range(9)},
        )

    def test_date_search_without_second_thread(self):
        from unittest.mock import patch

        from kolejka.matchings import cp, search_dates

        model = cp.CpModel()
        chosen = model.new_bool_var("")
        model.add(chosen == 1)
        with patch("threading.Thread.start", side_effect=RuntimeError) as start:
            with patch("kolejka.matchings.worker_count", return_value=1):
                self.assertEqual(search_dates(model, monotonic() + 2).value(chosen), 1)
            self.assertIsNone(search_dates(model, monotonic() - 1))
            self.assertEqual(search_dates(model, monotonic() + 0.5).value(chosen), 1)
            start.assert_not_called()
            with patch("kolejka.matchings.worker_count", return_value=2):
                self.assertEqual(search_dates(model, monotonic() + 2).value(chosen), 1)
            start.assert_called_once()

    def test_date_search_preserves_answer_from_either_strategy(self):
        from threading import Event
        from unittest.mock import Mock, patch

        from kolejka.matchings import cp, search_dates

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
                with (
                    patch("kolejka.matchings.worker_count", return_value=2),
                    patch("kolejka.matchings.engine", side_effect=[first, second]),
                ):
                    actual = search_dates(cp.CpModel(), monotonic() + 4)
                self.assertIs(actual, winner)
                self.assertTrue(stopped.is_set())
                self.assertFalse(second.parameters.use_sat_inprocessing)
                self.assertFalse(second.parameters.use_blocking_restart)

    def test_round_marginals_match_weighted_enumeration(self):
        from itertools import combinations

        import numpy as np

        from kolejka.matching_dp import matching_layers, matching_marginals

        # Pięć klubów i pauza. Każda kolejka ma inne wagi i zakaz.
        n = 5
        pairs = list(combinations(range(n + 1), 2))
        banned = [{k} if k < n else set() for k in range(len(pairs))]
        weights = np.arange(1.0, n * len(pairs) + 1).reshape(n, -1)
        layers = matching_layers(n, pairs, banned, monotonic() + 2)
        q = matching_marginals(n, layers, weights.ravel()).reshape(n, -1)
        expected = np.zeros_like(q)
        for t in range(n):
            total = 0.0
            for indices in combinations(range(len(pairs)), 3):
                if any(t in banned[i] for i in indices):
                    continue
                if len({v for i in indices for v in pairs[i]}) != n + 1:
                    continue
                mass = np.prod(weights[t, list(indices)])
                expected[t, list(indices)] += mass
                total += mass
            expected[t] /= total
        np.testing.assert_allclose(q, expected, atol=1e-12)

    def test_round_marginals_preserve_weights_and_team_mass(self):
        from itertools import combinations

        import numpy as np

        from kolejka.matching_dp import matching_layers, matching_marginals

        n = 9
        pairs = list(combinations(range(n + 1), 2))
        banned = [{k % n} for k in range(len(pairs))]
        layers = matching_layers(n, pairs, banned, monotonic() + 2)
        rng = np.random.default_rng(42)
        for _ in range(10):
            weights = rng.choice([1e-10, 1.0, 1e10], size=n * len(pairs))
            weights.setflags(write=False)
            probabilities = matching_marginals(n, layers, weights).reshape(n, -1)
            self.assertTrue(np.isfinite(probabilities).all())
            self.assertTrue((probabilities >= 0).all())
            for k in range(len(pairs)):
                self.assertEqual(probabilities[k % n, k], 0)
            for club in range(n + 1):
                indices = [k for k, pair in enumerate(pairs) if club in pair]
                np.testing.assert_allclose(
                    probabilities[:, indices].sum(axis=1), 1.0, rtol=0, atol=1e-12
                )

    def test_matching_restart_breaks_symmetry(self):
        from itertools import combinations

        from kolejka.matchings import likely_dates, matching_layers

        # Trzy kluby i pauza. Przy równych wagach każda para ma udział
        # 1/3 w każdej kolejce, więc sam pierwszy przebieg nie wybierze dat.
        pairs = list(combinations(range(4), 2))
        layers = matching_layers(3, pairs, [()] * len(pairs), monotonic() + 2)
        dates = likely_dates(3, pairs, layers, monotonic() + 3)
        self.assertIsNotNone(dates)
        self.assertEqual(
            {(i, t) for pair, t in zip(pairs, dates) for i in pair},
            {(i, t) for i in range(4) for t in range(3)},
        )
        self.assertEqual(dates, likely_dates(3, pairs, layers, monotonic() + 3))
        self.assertIsNone(likely_dates(3, pairs, layers, monotonic() - 1))

    def test_matching_restart_targets_one_ambiguous_date_at_a_time(self):
        from itertools import combinations
        from unittest.mock import patch

        import numpy as np

        from kolejka.matchings import likely_dates

        pairs = list(combinations(range(4), 2))
        # Dwa najwyższe udziały są blisko połowy. Zatrzymujemy propagację
        # na tym rozkładzie, aby obserwować początek kolejnych prób.
        q = np.full((3, len(pairs)), 1 / 3)
        q[:, 1] = [0.26, 0.49, 0.25]
        q[:, 3] = [0.48, 0.26, 0.26]
        starts = []

        def observe(n, layers, weights):
            if weights.max() > 1 and np.count_nonzero(weights != 1) == n:
                starts.append(weights.reshape(n, -1).copy())
            return q.ravel()

        with (
            patch("kolejka.matchings.matching_marginals", observe),
            patch("kolejka.matchings.monotonic", return_value=0),
        ):
            self.assertIsNone(likely_dates(3, pairs, None, 10))
        for weights, (t, pair) in zip(starts[:2], [(1, 1), (0, 3)], strict=True):
            self.assertEqual(np.unravel_index(weights.argmax(), weights.shape), (t, pair))
            self.assertTrue(np.all(np.delete(weights[:, pair], t) < 1))
            self.assertTrue(np.all(np.delete(weights, pair, axis=1) == 1))

    def test_large_league_runs_cyclic_weights_before_fixing_dates(self):
        from unittest.mock import patch

        import numpy as np

        from kolejka.matchings import likely_dates

        # Pierwszą próbę wyróżniającą datę
        # rozpoznajemy po skoku wagi, po czym kończymy obserwację.
        pairs = [(0, 1), (2, 3)]
        calls = 0

        def observe(n, layers, weights):
            nonlocal calls
            calls += 1
            q = np.full((n, len(pairs)), 1 / n)
            if changing:
                q[0] += calls * 1e-5
                q[1] -= calls * 1e-5
            if weights.max() > 1e5:
                q[0] = 1
            return q.ravel()

        # Stały rozkład kończy próbę po dwóch cyklach. Jeśli udziały
        # nadal się zmieniają, wykorzystujemy wszystkie 450 kroków.
        for changing, steps in [(False, 100), (True, 450)]:
            calls = 0
            with (
                patch("kolejka.matchings.matching_marginals", observe),
                patch("kolejka.matchings.monotonic", return_value=0),
            ):
                self.assertEqual(likely_dates(25, pairs, None, 10), [0, 0])
            self.assertEqual(calls, 80 + steps + 1)

    def test_large_league_leaves_time_for_date_search(self):
        from unittest.mock import patch

        import numpy as np

        from kolejka.matchings import likely_dates

        # Zegar odmierza 0,01 s za każde przeliczenie udziałów.
        for seconds, expected in [(5, 400), (15, 900)]:
            calls = 0

            def observe(n, layers, weights):
                nonlocal calls
                calls += 1
                # Zmienne udziały pozwalają sprawdzić sam limit czasu.
                q = np.full(n, 1 / n)
                q[0] += calls * 1e-5
                q[1] -= calls * 1e-5
                return q

            with (
                patch("kolejka.matchings.matching_marginals", observe),
                patch("kolejka.matchings.monotonic", side_effect=lambda: calls / 100),
            ):
                self.assertIsNone(likely_dates(25, [(0, 1)], None, seconds))
            self.assertEqual(calls, expected)

    def test_weighted_dates_solve_a_stalled_round_assignment(self):
        from unittest.mock import patch

        from kolejka.matchings import restricted_schedule
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

        # Regresja z generatora. Stałe tłumienie wag nie dawało pełnego
        # pokrycia. Zamrożony zegar izoluje wynik od obciążenia maszyny.
        data, _ = restricted_dates(17, 201013, 4)
        now = monotonic()
        with (
            patch("kolejka.matchings.monotonic", return_value=now),
            patch("kolejka.matchings.supported_dates", side_effect=AssertionError),
        ):
            games = restricted_schedule(data, now + 10)
        self.assertIsNotNone(games)
        measure(data, games)

    def test_restricted_dates_with_different_widths(self):
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

        data, games = restricted_dates(9, 41, 3, 5)
        widths = {9 - len(rule["rounds"]) for rule in data["forbidden_match"]}
        self.assertEqual(widths, {3, 4, 5})
        measure(data, games)
        self.assertEqual(restricted_dates(9, 41, 4), restricted_dates(9, 41, 4, 4))
        for lo, hi in [(0, 3), (3, 2), (3, 9)]:
            with self.assertRaises(ValueError):
                restricted_dates(9, 41, lo, hi)

    def test_stadium_filter_distinguishes_bye_from_away(self):
        from kolejka.matchings import restrict_stadium_dates

        data = dict(
            teams=list("ABCDE"),
            legs=2,
            home_required=[dict(team="A", rounds=[1]), dict(team="B", rounds=[6])],
            home_forbidden=[
                dict(team="C", rounds=[1]),
                dict(team="D", rounds=[6]),
                dict(team="E", rounds=[1, 6]),
            ],
        )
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
        from kolejka.matchings import restrict_stadium_dates
        from tests.fixtures.restricted_dates import restricted_dates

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
                (bye,) = clubs
                self.assertNotIn(t, blocked.get(frozenset((bye, None)), ()))

    def test_restricted_dates_respect_mirror_and_tv(self):
        from kolejka.matchings import restricted_schedule
        from tests.fixtures.leagues import measure
        from tests.fixtures.restricted_dates import restricted_dates

        data, games = restricted_dates(9, 123, 1)
        g = games[-1]
        data["tv_picks"] = [tv("v", g["round"], g["home"], g["away"], g["home"])]
        result = restricted_schedule(data, monotonic() + 2)
        self.assertIsNotNone(result)
        measure(data, result)
        self.assertIsNone(restricted_schedule(data, monotonic() - 1))
        data["tv_picks"][0]["round"] -= 1
        self.assertIsNone(restricted_schedule(data, monotonic() + 2))

    def test_restricted_dates_reject_invalid_gap(self):
        from kolejka.matchings import restricted_schedule
        from tests.fixtures.restricted_dates import restricted_dates

        data, games = restricted_dates(9, 122, 1)
        data["separated_matches"] = [
            dict(id="gap", matches=[[g["home"], g["away"]] for g in games[:2]], min_gap=2)
        ]
        self.assertIsNone(restricted_schedule(data, monotonic() + 2))
