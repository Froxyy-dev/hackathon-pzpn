# SPDX-License-Identifier: MIT
"""Porównaj przegląd bitowy z wyliczeniem całych skojarzeń w oknie naprawy."""
from itertools import combinations
from random import Random
from time import monotonic

from solver import round_trade, trade_limits
from verify_dates import allowed, enumerate_plans
from verify_fresh import circle


def main():
    rng = Random(34000)
    for n in (5, 6):
        teams = list("ABCDEF"[:n])
        games = [g for g in circle(teams + [None]*(n%2), 1) if g["home"] and g["away"]]
        old = {frozenset((g["home"], g["away"])): g["round"] for g in games}
        pairs = list(combinations(teams, 2))
        for width in (2, 3, 4):
            rounds = list(range(2, 2+width))
            plans = enumerate_plans(teams, old, rounds)
            movable = [p for p in pairs if old[frozenset(p)] in rounds]
            schedule = {t: [(g["home"], g["away"]) for g in games if g["round"] == t]
                        for t in rounds}
            solved = 0
            for i in range(160):
                first = rng.choice(movable)
                other = rng.choice([pair for pair in pairs if pair != first])
                picks = [dict(teams=rng.choice(movable), round=rng.choice(rounds))
                         for _ in range(1+i%2)]
                data = dict(tv_picks=picks, new_tv_picks=[],
                            forbidden_match=[dict(teams=rng.choice(movable), rounds=[rng.choice(rounds)])],
                            separated_matches=[dict(matches=[first, other], min_gap=rng.randint(1, 3))],
                            home_required=[dict(team=rng.choice(teams), rounds=[rng.choice(rounds)])])
                expected = next((cost for cost, plan in plans if allowed(plan, data)), None)
                cost, rows = round_trade(schedule, picks, rounds, teams, monotonic()+1,
                                         trade_limits(data, old, rounds))
                if (cost if rows else None) != expected:
                    raise RuntimeError((n, width, i, cost, expected))
                if rows:
                    solved += 1
                    plan = old.copy()
                    for a, b, t in rows:
                        if b is not None:
                            plan[frozenset((a, b))] = t
                    if (cost, plan) not in plans or not allowed(plan, data):
                        raise RuntimeError((n, width, i, plan))
            print(n, width, solved, "feasible,", 160-solved, "infeasible")


if __name__ == "__main__":
    main()
