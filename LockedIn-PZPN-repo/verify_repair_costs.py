# SPDX-License-Identifier: MIT
"""Porównaj koszt wymuszonych zmian K23 z przeglądem wszystkich przydziałów dat."""
from random import Random
from time import monotonic

from solver import repair_dates
from verify_dates import allowed, enumerate_plans
from verify_fresh import circle


def verify(n):
    rng = Random(n + 44444)
    teams = list("ABCDEF"[:n])
    games = [g for g in circle(teams + [None]*(n%2), 1) if g["away"] and g["home"]]
    rounds = [2, 3, 4, 5]
    old = {frozenset((g["home"], g["away"])): g["round"] for g in games}
    plans = enumerate_plans(teams, old, rounds)
    pool = [g for g in games if g["round"] in rounds]
    movable = [pair for pair, t in old.items() if t in rounds]
    for i in range(100):
        closed = {(g["home"], g["round"]) for g in rng.sample(pool, i % (len(pool)+1))}
        required = {(g["away"], g["round"]) for g in rng.sample(pool, i % 3)}
        data = dict(teams=teams, previous_schedule=games, played_rounds=1, tv_picks=[],
                    forbidden_match=[], separated_matches=[],
                    new_tv_picks=[dict(teams=list(p), round=rng.choice(rounds))
                                  for p in rng.sample(movable, 2)],
                    home_forbidden=[dict(team=a, rounds=[t]) for a, t in sorted(closed)],
                    home_required=[dict(team=a, rounds=[t]) for a, t in sorted(required)])

        def evaluate(plan):
            # Sprawdź każdy mecz osobno, bez ograniczeń serii z modelu gospodarzy.
            if not allowed(plan, data):
                return None
            changed = 0
            for g in pool:
                a, b = g["home"], g["away"]
                t = plan[frozenset((a, b))]
                keep = (a, t) not in closed and (b, t) not in required
                flip = (b, t) not in closed and (a, t) not in required
                if not (keep or flip):
                    return None
                if t != g["round"] or not keep:
                    changed += 1
            return changed

        costs = [evaluate(plan) for _, plan in plans]
        expected = min((v for v in costs if v is not None), default=None)
        result = repair_dates(data, set(rounds), monotonic()+1, count_changes=True)
        assert (result[0] if result else None) == expected, (n, i, expected, result)
        if result:
            plan = old.copy()
            plan.update({frozenset((a, b)): t for a, b, t in result[1]})
            assert evaluate(plan) == expected
            for delta in (0, 1):
                capped = repair_dates(data, set(rounds), monotonic()+1, count_changes=True,
                                      ceiling=expected+delta)
                assert bool(capped) == bool(delta)
    print(n, "drużyn,", len(plans), "przydziałów, 100 prób OK")


if __name__ == "__main__":
    for size in (5, 6):
        verify(size)
