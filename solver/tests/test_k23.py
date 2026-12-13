import sys
import unittest
from time import monotonic

from check import validate
from kolejka import solve
from kolejka.repairs import repair_hosts
from kolejka.trades import repair_options, round_trade, trade_limits
from tests.helpers import ScheduleTest, case, tv


class K23Tests(ScheduleTest):
    def test_repair_after_home_streak_needs_different_opponent(self):
        from kolejka.repairs import repair_rounds
        from kolejka.trades import trade_limits

        # A po trzech domowych meczach nie może przyjąć B.
        # B również nie może być gospodarzem z powodu zamknięcia.
        games = [dict(round=i, home="A", away=x) for i, x in enumerate("CDEB", 1)]
        data = case(
            previous_schedule=games, played_rounds=3, home_forbidden=[dict(team="B", rounds=[4])]
        )
        self.assertEqual(repair_rounds(data), {4})
        blocked, _ = trade_limits(data, {}, [4])
        self.assertIn(4, blocked[frozenset("AB")])
        self.assertNotIn(frozenset(("A", None)), blocked)
        data["max_streak"] = 4
        self.assertEqual(repair_rounds(data), set())

    def test_closed_stadium_forces_away_only_after_bye(self):
        from kolejka.trades import excluded_roles

        games = [dict(round=i, home=x, away="A") for i, x in enumerate("BC", 2)]
        data = case(
            teams=list("ABCDEFGHI"),
            previous_schedule=games,
            played_rounds=3,
            home_forbidden=[dict(team="A", rounds=[4])],
        )
        self.assertIn("A", excluded_roles(data)[5, False])
        # Przy wolnej pauzie A może nie zagrać w czwartej kolejce.
        games.append(dict(round=1, home="A", away="D"))
        self.assertNotIn("A", excluded_roles(data).get((5, False), set()))

    def test_streak_uses_broadcast_roles_on_both_sides_of_gap(self):
        from kolejka.trades import excluded_roles

        data = case(
            previous_schedule=[dict(round=1, home="A", away="D")],
            played_rounds=1,
            new_tv_picks=[tv("v", 3, "A", "B", "A"), tv("w", 4, "A", "C", "A")],
        )
        self.assertIn("A", excluded_roles(data)[2, True])
        data["new_tv_picks"][1].pop("home")
        self.assertNotIn("A", excluded_roles(data).get((2, True), set()))

    def test_repair_includes_unplayable_dates_outside_tv(self):
        from kolejka.repairs import repair_rounds
        from tests.fixtures.leagues import circle

        teams = list("ABCDEFGH")
        games = circle(teams, 1)
        pair = {g["round"]: [g["home"], g["away"]] for g in games}
        data = case(
            previous_schedule=games,
            played_rounds=1,
            new_tv_picks=[tv("T", 3, *pair[2])],
            home_forbidden=[dict(team=a, rounds=[4]) for a in pair[4]],
            home_required=[dict(team=a, rounds=[5]) for a in pair[5]],
            forbidden_match=[dict(teams=pair[6], rounds=[6])],
        )
        data["home_forbidden"].append(dict(team=pair[7][0], rounds=[7]))
        self.assertEqual(repair_rounds(data), {2, 3, 4, 5, 6})

    def test_forced_change_counts_once_even_if_date_moves(self):
        from kolejka.repairs import repair_dates
        from tests.fixtures.leagues import circle

        old = circle(list("ABCD"), 1)
        g = next(m for m in old if m["round"] == 2)
        # Zmiana daty jednej pary zamienia obie pełne kolejki.
        data = case(
            teams=list("ABCD"),
            previous_schedule=old,
            played_rounds=1,
            home_forbidden=[dict(team=g["home"], rounds=[2])],
            home_required=[dict(team=g["away"], rounds=[2])],
        )

        def cost():
            return repair_dates(data, {2, 3}, monotonic() + 1, count_changes=True)[0]

        self.assertEqual(cost(), 1)
        data["new_tv_picks"] = [tv("T", 3, g["home"], g["away"])]
        self.assertEqual(cost(), 4)

    def test_all_hosts_forced_to_flip(self):
        from kolejka.repairs import repair_dates
        from tests.fixtures.leagues import circle

        teams = list("ABCDEFGHIJKL")
        games = circle(teams, 1)
        data = case(
            teams=teams,
            previous_schedule=games,
            played_rounds=1,
            home_forbidden=[
                dict(team=g["home"], rounds=[g["round"]]) for g in games if g["round"] > 1
            ],
        )
        result = repair_dates(
            data, set(range(2, 12)), monotonic() + 2, allow_feasible=True, count_changes=True
        )
        self.assertEqual(result[0], 60)

    def test_exact_repair_cost_when_float_rounds_down(self):
        from unittest.mock import patch

        from ortools.sat.python import cp_model as cp

        from kolejka.orientation import orient_plan
        from tests.fixtures.leagues import circle

        old = circle(list("ABCD"), 1)
        picks = [
            tv(str(i), 2, g["home"], g["away"], g["away"])
            for i, g in enumerate(old)
            if g["round"] == 2
        ]
        data = case(
            teams=list("ABCD"),
            previous_schedule=old,
            played_rounds=1,
            mode="in_season",
            scored=["K23"],
            new_tv_picks=picks,
        )
        with patch.object(cp.CpSolver, "objective_value", 1.9999999999999996):
            cost, result = orient_plan(data, [], monotonic() + 1)
        self.assertEqual(cost, 2)
        self.assertEqual(cost, sum(g not in old for g in result["matches"]))
        validate(data, result["matches"])

    def test_forced_runs_allow_bye_and_reject_four_hosts(self):
        from ortools.sat.python import cp_model as cp

        from kolejka.repairs import restrict_forced_runs

        # A gra trzy razy u siebie. Spotkanie z B przy zamkniętym
        # stadionie B wymusiłoby czwartą taką kolejkę. Pauza jest legalna.
        data = case(
            teams=list("ABCDE"),
            allow_byes=True,
            previous_schedule=[],
            played_rounds=0,
            tv_picks=[tv(str(t), t, "A", b, "A") for t, b in enumerate("CDE", 1)],
            home_forbidden=[dict(id="z", team="B", rounds=[4])],
        )
        for play in (0, 1):
            model = cp.CpModel()
            meeting = model.new_bool_var("AB")
            model.add(meeting == play)
            restrict_forced_runs(model, data, {frozenset("AB"): {4: meeting}}, [4])
            expected = cp.INFEASIBLE if play else cp.OPTIMAL
            self.assertEqual(cp.CpSolver().solve(model), expected)

    def test_repair_generator_checks_original_and_repaired_schedules(self):
        from tests.fixtures.stress import check_schedule, mixed_instance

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

        from kolejka.model import engine

        for space, stack, expected in [
            (2**30, 2**31, 1),
            (2**30, 2**23, 2),
            (resource.RLIM_INFINITY, 2**31, 2),
            (2**30, resource.RLIM_INFINITY, 2),
        ]:
            limits = {resource.RLIMIT_AS: (space, space), resource.RLIMIT_STACK: (stack, stack)}
            with patch.object(resource, "getrlimit", side_effect=limits.__getitem__):
                self.assertEqual(engine(1, workers=2).parameters.num_search_workers, expected)

    def test_repair_block_generator(self):
        from tests.fixtures.leagues import measure
        from tests.fixtures.stress import repair_block

        for n, length in [(16, 9), (25, 8), (25, 12), (25, 19)]:
            data, witness = repair_block(51000, n, length)
            picks = data["new_tv_picks"]
            self.assertEqual(len({p["round"] for p in picks}), length)
            self.assertGreater(min(p["round"] for p in picks), data["played_rounds"])
            self.assertEqual(measure(data, witness), length * (n // 2))
        with self.assertRaises(ValueError):
            repair_block(51000, 16, 10)

    def test_repair_keeps_prefix_and_changes_only_required_host(self):
        data = case(teams=list("ABCD"))
        previous = self.feasible(data)
        last = previous[-1]
        data.update(
            mode="in_season",
            scored=["K23"],
            played_rounds=1,
            previous_schedule=previous,
            new_tv_picks=[tv("new", 3, last["away"], last["home"], last["away"])],
        )
        repaired = self.feasible(data)
        self.assertEqual(sum(game not in previous for game in repaired), 1)
        self.assertTrue(all(g in repaired for g in previous if g["round"] == 1))

    def test_trade_counts_matches_and_ignores_byes(self):
        games = {1: [("A", "B")], 2: [("A", "C")], 3: [("B", "C")]}
        picks = [tv("move", 2, "A", "B")]
        for teams, expected in (("ABC", 2), ("ABCD", 4)):
            with self.subTest(teams=teams):
                if len(teams) == 4:
                    games = {
                        1: [("A", "B"), ("C", "D")],
                        2: [("A", "C"), ("B", "D")],
                        3: [("B", "C"), ("A", "D")],
                    }
                cost, plan = round_trade(games, picks, [1, 2, 3], teams, monotonic() + 1)
                self.assertEqual(cost, expected)
                self.assertIn(("A", "B", 2), plan)
                for number in games:
                    clubs = [
                        team
                        for a, b, t in plan
                        if t == number
                        for team in (a, b)
                        if team is not None
                    ]
                    self.assertCountEqual(clubs, teams)

        # Dwie transmisje w trzech terminach. Czwarta kolejka pozwala
        # przenieść tylko osiem par, w tym przynajmniej jedną z czwartej.
        from tests.fixtures.leagues import circle

        data = case(
            played_rounds=0,
            previous_schedule=circle(list("ABCDEFGH"), 1),
            tv_picks=[tv("a", 2, "D", "E"), tv("b", 3, "E", "F")],
        )
        _, plans = repair_options(data, {1, 2, 3}, [4], monotonic() + 1)
        self.assertEqual(len(plans), 1)
        cost, extra, plan = plans[0]
        self.assertEqual(cost, 8)
        self.assertEqual(extra, 4)
        dates = {frozenset((a, b)): t for a, b, t in plan}
        self.assertEqual(dates[frozenset("DE")], 2)
        self.assertEqual(dates[frozenset("EF")], 3)
        moved = [
            g
            for g in data["previous_schedule"]
            if g["round"] <= 4 and dates[frozenset((g["home"], g["away"]))] != g["round"]
        ]
        self.assertEqual(len(moved), 8)
        self.assertTrue(any(g["round"] == 4 for g in moved))
        for t in range(1, 5):
            self.assertCountEqual([c for a, b, r in plan if r == t for c in (a, b)], data["teams"])

    def test_trade_filters_mandatory_bye_and_fixed_partner(self):
        pair = frozenset("AB")
        fixed = frozenset("CD")
        data = case(
            home_required=[dict(team="A", rounds=[2]), dict(team="B", rounds=[2])],
            forbidden_match=[dict(teams=["A", "B"], rounds=[3])],
            separated_matches=[dict(matches=[list(fixed), list(pair)], min_gap=3)],
        )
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
        cost, plan = round_trade(games, picks, [1, 2, 3], "ABC", monotonic() + 1, limits)
        self.assertEqual(cost, 2)
        self.assertIn(("A", "C", 1), plan)
        data["separated_matches"][0]["matches"] = [list("AB"), list("BC")]
        limits = trade_limits(data, previous, [1, 2, 3])
        _, plan = round_trade(games, picks, [1, 2, 3], "ABC", monotonic() + 1, limits)
        self.assertIsNone(plan)

    def test_closure_and_tv_force_only_one_change(self):
        data = case(teams=list("ABCD"))
        previous = self.feasible(data)
        game = previous[-1]
        data.update(
            mode="in_season",
            scored=["K23"],
            played_rounds=1,
            previous_schedule=previous,
            home_forbidden=[dict(id="closed", team=game["home"], rounds=[3])],
            new_tv_picks=[tv("new", 3, game["home"], game["away"], game["away"])],
        )
        answer = repair_hosts(data)
        self.assertIsNotNone(answer)
        self.assertEqual(sum(g not in previous for g in answer["matches"]), 1)
        self.assertEqual(answer, solve(data))

    def test_new_tv_cannot_reverse_played_match(self):
        data = case()
        previous = self.feasible(data)
        first = previous[0]
        data.update(
            mode="in_season",
            scored=["K23"],
            played_rounds=1,
            previous_schedule=previous,
            new_tv_picks=[tv("new", 1, first["away"], first["home"], first["away"])],
        )
        self.impossible(data)
