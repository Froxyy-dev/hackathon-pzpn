from check import validate
from kolejka import solve
from tests.helpers import ScheduleTest, case, tv


class RulesTests(ScheduleTest):
    def test_example_from_rules(self):
        data = case(
            teams="Legia Polonia Wisla Lech Rakow Jagiellonia Pogon Gornik".split(),
            tv_picks=[tv("TV1", 3, "Legia", "Wisla"), tv("TV2", 5, "Lech", "Rakow", "Lech")],
            security_pairs=[dict(id="B1", teams=["Legia", "Polonia"])],
        )
        matches = self.feasible(data)
        self.assertTrue(
            any(m["round"] == 5 and m["home"] == "Lech" and m["away"] == "Rakow" for m in matches)
        )

    def test_qualification_four_fixed_home_games(self):
        picks = [tv(str(i), i, t, "A", "A") for i, t in enumerate("BCDE", 1)]
        self.impossible(case(tv_picks=picks))
        self.feasible(case(tv_picks=picks[:-1]))

    def test_tv_unsat_core(self):
        # Pierwsza kolejka pozostawia tylko G i H. Ich mecz jest już w piątej.
        picks = [
            tv("01", 1, "A", "B"),
            tv("02", 1, "C", "D"),
            tv("03", 1, "E", "F"),
            tv("04", 5, "G", "H"),
        ]
        self.impossible(case(tv_picks=picks))
        data = case(
            tv_picks=picks, security_pairs=[dict(id="B1", teams=["A", "C"])], scored=["K19", "K20"]
        )
        result = self.impossible(data)
        # W tym przypadku istnieje tylko jeden rdzeń. Dopuszczamy kody H1–H6.
        core = set(result["conflict"]) - {f"H{i}" for i in range(1, 7)}
        self.assertEqual(core, {pick["id"] for pick in picks})
        for key in sorted(core):
            with self.subTest(removed=key):
                self.feasible(case(tv_picks=[p for p in picks if p["id"] != key]))

    def test_security_pair_away_twice(self):
        # Obie strony pary mogą być gośćmi tylko przy jednej rundzie.
        data = case(
            tv_picks=[tv("T1", 3, "A", "C", "C"), tv("T2", 3, "B", "D", "D")],
            security_pairs=[dict(id="B", teams=["A", "B"])],
        )
        self.feasible(data)
        self.impossible(dict(data, legs=2))

    def test_two_security_pairs_sharing_team(self):
        data = case(
            legs=2, security_pairs=[dict(id="W", teams=["A", "B"]), dict(id="K", teams=["B", "C"])]
        )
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
        data = case(
            legs=2,
            tv_picks=[tv("T", 2, "A", "B")],
            home_forbidden=[dict(id="Z", team="A", rounds=[2, 4])],
            home_required=[dict(id="N", team="A", rounds=[9])],
        )
        self.feasible(data)
        self.impossible(dict(data, forbidden_match=[dict(id="M", teams=["B", "A"], rounds=[9])]))
        self.impossible(dict(data, home_required=[dict(id="N", team="A", rounds=[2])]))

    def test_separation_all_occurrences(self):
        # Odległość między 1 i 7 wynosi 6, ale rewanż z 1 wypada w 8.
        gap = dict(id="R", matches=[["B", "A"], ["C", "D"]], min_gap=2)
        data = case(
            legs=2, tv_picks=[tv("T1", 1, "A", "B"), tv("T2", 7, "D", "C")], separated_matches=[gap]
        )
        self.impossible(data)
        self.feasible(dict(data, legs=1))
        # Odległość równa min_gap jest dozwolona.
        self.feasible(dict(data, tv_picks=[tv("T1", 1, "A", "B"), tv("T2", 6, "C", "D")]))

    def test_security_group_mirror(self):
        group = dict(id="G", teams=list("ABC"), max_home=1)
        self.impossible(case(legs=2, security_groups=[group]))
        self.feasible(case(legs=2, security_groups=[dict(group, max_home=2)]))

    def test_max_streak_is_fixed_in_core(self):
        data = case(
            max_streak=2,
            scored=["K18", "K19", "K20"],
            home_required=[
                dict(id="N1", team="A", rounds=[2, 3, 4]),
                dict(id="N2", team="B", rounds=[1]),
            ],
        )
        result = self.impossible(data)
        self.assertIn("N1", result["conflict"])
        self.assertNotIn("N2", result["conflict"])
        self.feasible(dict(data, max_streak=3, scored=[]))

    def test_soft_rules_do_not_change_feasibility(self):
        # Trzy mecze u siebie wymuszają naruszenie K6, K7 i K8 przy legalnej serii.
        data = case(
            scored=["K5", "K6", "K7", "K8"],
            max_breaks_per_team=1,
            home_required=[dict(id="N", team="A", rounds=[1, 2, 3])],
        )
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
        picks = [
            tv(f"T{r}{a}", r, a, b, a) for r, row in enumerate(games, 1) for a, b in row.split()
        ]
        data = case(teams=list("ABCDE"), allow_byes=True, max_streak=2, tv_picks=picks)
        stats = validate(data, self.feasible(data))
        self.assertEqual(stats["breaks"], 7)

    def test_16_teams_multiple_cities(self):
        teams = ["01", "1", "ŁKS", "Pogoń"] + [f"Klub {i}" for i in range(12)]
        data = case(
            teams=teams,
            scored=["L4"],
            security_pairs=[dict(id=str(i), teams=teams[i : i + 2]) for i in (0, 2, 4)],
            security_groups=[dict(id="G", teams=teams[6:9], max_home=2)],
        )
        for legs in (1, 2):
            with self.subTest(legs=legs):
                self.feasible(dict(data, legs=legs), seconds=6.0)

    def test_known_lower_bounds(self):
        # W tych przykładach dolne ograniczenia da się osiągnąć.
        import json
        from pathlib import Path

        for name, count in (("quality", 6), ("mirror", 18), ("league16", 42)):
            with self.subTest(name=name):
                data = json.loads(
                    (Path(__file__).parents[1] / "examples" / (name + ".json")).read_text(
                        encoding="utf8"
                    )
                )
                stats = validate(data, self.feasible(data, seconds=8))
                self.assertEqual(stats["breaks"], count)
                if name == "quality":
                    self.assertTrue(all(stats[k] for k in ("K6", "K7", "K8")))

    def test_timeout_is_unknown(self):
        self.assertEqual(solve(case(), seconds=0)["status"], "UNKNOWN")

    def test_non_tv_conflict_core(self):
        data = case(
            legs=2,
            scored=["K19", "K20"],
            tv_picks=[tv("T", 10, "A", "B", "B")],
            home_forbidden=[dict(id="F", team="A", rounds=[3])],
            home_required=[dict(id="N", team="G", rounds=[1])],
        )
        self.assertEqual(set(self.impossible(data)["conflict"]), {"T", "F"})
