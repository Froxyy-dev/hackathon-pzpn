from time import monotonic

from check import validate
from kolejka import solve
from kolejka.k3 import K3Quality
from kolejka.model import Season
from kolejka.quality import Quality
from tests.helpers import ScheduleTest, case, tv


class BoundsTests(ScheduleTest):
    def test_large_league_break_bound(self):
        data = case(teams=[str(i) for i in range(16)], scored=["K3"])
        games = self.feasible(data, seconds=18)
        self.assertEqual(validate(data, games)["breaks"], 14)

    def test_mirrored_rotation_respects_tv_and_reaches_lower_bound(self):
        from tests.fixtures.stress import instance

        data, _ = instance("K3", 45)
        games = self.feasible(data, seconds=5)
        self.assertEqual(validate(data, games)["breaks"], 66)

    def test_league_rotation_hits_minimum_without_building_full_model(self):
        from unittest.mock import patch

        for legs, category in [(1, "K5"), (2, "L5")]:
            data = case(scored=[category], legs=legs)
            saved = []
            with patch("kolejka.planning.Season", side_effect=AssertionError):
                answer = solve(data, seconds=4, on_result=saved.append)
            self.assertEqual(saved, [answer])
            self.assertEqual(
                validate(data, answer["matches"])["breaks"],
                (len(data["teams"]) - 2) * (1 if legs == 1 else 3),
            )

    def test_rotation_skips_two_forced_breaks_but_full_model_can_solve(self):
        from unittest.mock import patch

        data = case(scored=["K5"], home_required=[dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        with patch("kolejka.planning.rotation", side_effect=AssertionError):
            self.feasible(data, seconds=2)

    def test_rotation_preserves_search_for_bonuses_and_short_streaks(self):
        from unittest.mock import patch

        for options in [dict(scored=["K5", "K6"]), dict(scored=["L5"], legs=2, max_streak=2)]:
            with (
                self.subTest(options=options),
                patch("kolejka.planning.try_rotation", side_effect=AssertionError),
                patch("kolejka.planning.hard_search", return_value=None) as fallback,
            ):
                solve(case(**options), seconds=1)
                fallback.assert_called_once()

    def test_failed_rotation_falls_back_to_full_model(self):
        from unittest.mock import patch

        data = case(teams=[str(i) for i in range(16)], scored=["K3"])
        with patch("kolejka.planning.rotation", return_value=None) as rotation:
            self.feasible(data, seconds=5)
            self.assertTrue(rotation.called)

    def test_odd_positions_preserve_every_valid_rotation(self):
        from itertools import permutations

        from kolejka.circle import odd_positions

        names = list("ABCDE")
        # W kole pięcioklubowym w kolejce t gospodarzami są t-1 i t+2.
        homes = [[int((p - t) % 5 in (4, 2)) for p in range(5)] for t in range(5)]
        for reverse in (False, True):
            for order in permutations(names):
                first, second = order[4], order[1]
                host = second if reverse else first
                data = case(
                    teams=names,
                    legs=2,
                    allow_byes=True,
                    tv_picks=[tv("p", 1, first, second, host), tv("q", 8, second, order[3])],
                    home_forbidden=[dict(team=order[0], rounds=[1, 6])],
                    home_required=[dict(team=second if not reverse else first, rounds=[6])],
                )
                domains = odd_positions(data, homes)
                self.assertIsNotNone(domains)
                for pos, club in enumerate(order):
                    self.assertIn(pos, domains[club])

    def test_odd_positions_reject_only_inconsistent_circle(self):
        from kolejka.circle import odd_positions

        homes = [[int((p - t) % 5 in (4, 2)) for p in range(5)] for t in range(5)]
        data = case(
            teams=list("ABCDE"),
            allow_byes=True,
            tv_picks=[
                tv("p", 1, "A", "B"),
                tv("q", 2, "B", "C"),
                tv("r", 3, "C", "D"),
                tv("s", 4, "D", "A"),
            ],
        )
        # Każde dwa kolejne mecze przesuwają pozycję o dwa modulo pięć.
        # Cykl czterech spotkań wymagałby p(A) = p(A) + 4 modulo pięć.
        self.assertIsNone(odd_positions(data, homes))

    def test_odd_rotation_preserves_byes_under_mirroring(self):
        from tests.fixtures.stress import mixed_instance

        data, _ = mixed_instance("K4", 151)
        data["max_streak"] = 2
        games = self.feasible(data, seconds=3)
        for t in range(1, 26):
            participants = {g[key] for g in games if g["round"] == t for key in ("home", "away")}
            (bye,) = set(data["teams"]) - participants
            self.assertFalse(
                any(g["round"] == t + 25 and bye in (g["home"], g["away"]) for g in games)
            )

    def test_forced_breaks_map_mirror_and_tv_guest(self):
        data = case(
            legs=2,
            tv_picks=[tv("tv", 1, "A", "B", "A")],
            home_forbidden=[dict(id="f", team="A", rounds=[9])],
            home_required=[dict(id="h", team="B", rounds=[9])],
        )
        # Wiosenna kolejka 9 odwraca role w kolejce 2. A ma DD, B ma WW.
        quality = Quality(Season(data), self.fail)
        self.assertEqual(quality.forced_breaks(), [1, 1, 0, 0, 0, 0, 0, 0])

        # Sama para TV wiosną oraz zamknięcie A wystarczą do ustalenia
        # ról obu klubów jesienią. Kolejność drużyn w parze jest dowolna.
        for pair in (("A", "B"), ("B", "A")):
            with self.subTest(pair=pair):
                data = case(
                    legs=2,
                    tv_picks=[tv("tv", 9, *pair)],
                    home_required=[dict(id="h", team="A", rounds=[1])],
                    home_forbidden=[
                        dict(id="f", team="A", rounds=[9]),
                        dict(id="g", team="B", rounds=[1]),
                    ],
                )
                quality = Quality(Season(data), self.fail)
                self.assertEqual(quality.forced_breaks(), [1, 1, 0, 0, 0, 0, 0, 0])

    def test_balanced_rounds_force_opposite_breaks(self):
        from kolejka.bounds import balanced_breaks, break_lower_bound

        # A i B grają u siebie w obu kolejkach. Zatem C i D muszą
        # dwukrotnie zagrać na wyjeździe, choć ich role nie są podane.
        phases = [[(0, 1), (1, 0)], [(0, 1), (1, 0)], [], []]
        self.assertEqual(balanced_breaks(phases, 3), 4)
        self.assertEqual(break_lower_bound(phases, 3, 1), 4)
        data = case(
            teams=list("ABCD"),
            scored=["K3"],
            home_required=[dict(id=club, team=club, rounds=[1, 2]) for club in "AB"],
        )
        quality = Quality(Season(data), self.fail)
        self.assertEqual(quality.minimum + quality.minimum_slack(), 4)

    def test_zero_break_clubs_need_opposite_phases(self):
        from kolejka.bounds import break_lower_bound

        # Tylko dwa kluby mogą uniknąć przerw. Oba mają tę samą fazę,
        # więc przynajmniej jeden z nich musi zmienić ją przed ich meczem.
        phases = [[(0, 1)], [(0, 1)], [(0, 0), (1, 1)], [(0, 0), (2, 1)]]
        self.assertEqual(break_lower_bound(phases, 3, 1), 4)
        self.assertGreaterEqual(break_lower_bound(phases, 3, 2), 10)

    def test_repeated_endpoints_require_even_break_counts(self):
        from kolejka.bounds import break_lower_bound, forced_breaks, repeated_endpoints

        phases = [[(0, 1), (6, 1)]] * 3 + [[] for _ in range(5)]
        self.assertEqual(repeated_endpoints(phases, forced_breaks(phases), 7), (4, {1, 2}))
        self.assertEqual(break_lower_bound(phases, 7, 1), 10)
        self.assertEqual(break_lower_bound(phases, 7, 2), 22)
        # Zmiany wymuszone pośrodku są już uwzględnione. Nie licz ich drugi raz.
        phases[0] = [(0, 1), (2, 0), (6, 1)]
        phases[1] = [(0, 1), (5, 1)]
        self.assertEqual(repeated_endpoints(phases, forced_breaks(phases), 7), (2, set()))

    def test_paired_start_gives_extra_breaks_to_matching_endpoints(self):
        data = case(
            scored=["K3"], home_required=[dict(id=club, team=club, rounds=[1, 7]) for club in "FGH"]
        )
        quality = K3Quality(Season(data), lambda answer: None)
        self.assertFalse(quality.paired_start(monotonic() + 1, flexible_clubs=3))
        self.assertFalse(quality.prepared)
        # Domyślna ćwiartka ligi to dwa kluby. Tu potrzebne są cztery.
        self.assertTrue(quality.paired_start(monotonic() + 2))
        self.assertEqual(validate(data, quality.matches)["breaks"], 10)

    def test_endpoint_generator_has_feasible_witness_above_basic_bound(self):
        from kolejka.bounds import break_lower_bound, fixed_phases
        from tests.fixtures.k3_endpoints import endpoint_case

        for seed in (319000, 319001):
            data, games = endpoint_case(24, seed, 3)
            self.assertEqual(len(data["home_required"]), 3)
            bound = break_lower_bound(fixed_phases(data), 23, data["legs"])
            self.assertEqual(bound, 26 if data["legs"] == 1 else 70)
            self.assertLessEqual(bound, validate(data, games)["breaks"])

    def test_tv_only_endpoint_case_skips_unattainable_minimum(self):
        from unittest.mock import patch

        from kolejka.bounds import break_lower_bound, fixed_phases
        from tests.fixtures.k3_endpoints import endpoint_case

        for seed in (319000, 319001):
            data, games = endpoint_case(24, seed, 3, via_tv=True)
            self.assertNotIn("home_required", data)
            self.assertEqual(sum("home" in p for p in data["tv_picks"]), 6)
            bound = break_lower_bound(fixed_phases(data), 23, data["legs"])
            self.assertGreaterEqual(bound, 26 if data["legs"] == 1 else 70)
            self.assertLessEqual(bound, validate(data, games)["breaks"])
            quality = K3Quality(Season(data), self.fail)
            with patch("kolejka.k3.engine", side_effect=AssertionError):
                self.assertFalse(
                    quality.paired_start(
                        monotonic() + 1, flexible_clubs=0, retry_until=monotonic() + 3
                    )
                )

    def test_break_lower_bound_never_excludes_witness(self):
        from tests.fixtures.stress import mixed_instance, split_instance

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
            self.assertTrue(quality.open_start(monotonic() + 2))
            retry.assert_called_once()
        self.assertEqual(len(answers), 1)
        result = answers[0]
        self.assertEqual(validate(data, result["matches"])["breaks"], result["penalties"]["breaks"])

    def test_shuffled_k3_witness(self):
        from tests.fixtures.stress import check_schedule, shuffled_instance

        for n in (16, 20, 24):
            for seed in (60004, 60009):
                data, games = shuffled_instance("K3", seed, n)
                self.assertEqual(data["legs"], 1 + seed % 2)
                check_schedule(data, games)

    def test_alternation_is_only_a_preference_for_the_first_plan(self):
        from unittest.mock import patch

        from kolejka.quality import cp

        # Dwa odcinki z wymuszonymi przerwami. CP-SAT musi móc wybrać
        # przerwę nawet wtedy, gdy strategia próbuje najpierw wartości 0.
        data = case(scored=["K3"], home_required=[dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        answers = []
        quality = K3Quality(Season(data), answers.append)
        quality.prepare()
        self.assertEqual(quality.forced_breaks()[0], 2)
        probe = cp.CpSolver()
        probe.parameters.num_search_workers = 1
        with patch("kolejka.k3.engine", return_value=probe):
            self.assertTrue(quality.bounded_start(monotonic() + 2))
        self.assertEqual(probe.parameters.search_branching, cp.FIXED_SEARCH)
        self.assertTrue(probe.parameters.stop_after_first_solution)
        validate(data, answers[0]["matches"])
        self.assertEqual(len(quality.x.model.proto.search_strategy), 0)

        retry = cp.CpSolver()
        with (
            patch("kolejka.k3.engine", return_value=retry),
            patch.object(retry, "solve", return_value=cp.UNKNOWN),
        ):
            self.assertFalse(quality.bounded_start(monotonic() + 2))
        self.assertNotEqual(retry.parameters.search_branching, cp.FIXED_SEARCH)
        self.assertEqual(quality.matches, answers[0]["matches"])

    def test_alternation_falls_back_to_automatic_search(self):
        from unittest.mock import patch

        from kolejka.quality import cp

        data = case(scored=["K3"], home_required=[dict(id="h", team="A", rounds=[1, 2, 4, 5])])
        quality = K3Quality(Season(data), self.fail)
        strategies = []

        def timeout(probe, model):
            strategies.append(probe.parameters.search_branching)
            return cp.UNKNOWN

        with patch.object(cp.CpSolver, "solve", timeout):
            self.assertFalse(quality.bounded_start(monotonic() + 3))
            self.assertGreater(len(strategies), 1)
            self.assertEqual(strategies[0], cp.FIXED_SEARCH)
            self.assertNotIn(cp.FIXED_SEARCH, strategies[1:])
            strategies.clear()
            self.assertFalse(quality.bounded_start(monotonic() + 3, short_budget=True))
            self.assertTrue(strategies)
            self.assertNotIn(cp.FIXED_SEARCH, strategies)

    def test_bounded_start_allows_mandatory_breaks(self):
        # Cztery przerwy wymagane przez cztery grupy po dwa mecze w domu.
        data = case(
            teams=[str(i) for i in range(16)],
            scored=["K3"],
            home_required=[dict(id="h", team="0", rounds=[1, 2, 4, 5, 7, 8, 10, 11])],
        )
        quality = K3Quality(Season(data), self.fail)
        self.assertEqual(quality.forced_breaks()[0], 4)
        self.feasible(data, seconds=4)
