# SPDX-License-Identifier: MIT
"""Porównaj relaksację terminów K23 z pełnym przeglądem małych lig."""
from itertools import combinations
from random import Random
from time import monotonic

from solver import repair_dates
from verify_fresh import circle


def enumerate_plans(teams, old, rounds):
    """Budujemy całe kolejki ze skojarzeń, bez zmiennych i ograniczeń CP-SAT."""
    movable = {pair for pair, t in old.items() if t in rounds}
    plans = []
    assigned = {pair: t for pair, t in old.items() if t not in rounds}
    choices = [set(batch) for batch in combinations(movable, len(teams)//2)
               if len(set().union(*batch)) == 2*len(batch)]

    def visit(left, i):
        if not left:
            plans.append((sum(old[p] != t for p, t in assigned.items()), assigned.copy()))
            return
        for batch in choices:
            if batch <= left:
                for p in batch:
                    assigned[p] = rounds[i]
                visit(left-batch, i+1)

    visit(movable, 0)
    return sorted(plans, key=lambda item: item[0])


def allowed(plan, data):
    for pick in data["tv_picks"] + data["new_tv_picks"]:
        if plan[frozenset(pick["teams"])] != pick["round"]:
            return False
    for ban in data["forbidden_match"]:
        if plan[frozenset(ban["teams"])] in ban["rounds"]:
            return False
    for rule in data["separated_matches"]:
        a, b = [plan[frozenset(pair)] for pair in rule["matches"]]
        if abs(a-b) < rule["min_gap"]:
            return False
    for rule in data["home_required"]:
        if not any(t in rule["rounds"] and rule["team"] in p for p, t in plan.items()):
            return False
    return True


def main():
    rng = Random(27000)
    for n in (5, 6):
        teams = list("ABCDEF"[:n])
        games = [g for g in circle(teams + [None]*(n%2), 1) if g["home"] and g["away"]]
        old = {frozenset((g["home"], g["away"])): g["round"] for g in games}
        rounds = [2, 3, 4, 5]
        plans = enumerate_plans(teams, old, rounds)
        pairs = list(combinations(teams, 2))
        movable = [p for p in pairs if old[frozenset(p)] in rounds]
        feasible = 0
        for i in range(120):
            pair = rng.choice(movable)
            data = dict(teams=teams, previous_schedule=games, played_rounds=1,
                        tv_picks=[dict(teams=pair, round=old[frozenset(pair)])],
                        new_tv_picks=[dict(teams=rng.choice(movable), round=rng.choice(rounds))],
                        forbidden_match=[dict(teams=rng.choice(movable), rounds=[rng.choice(rounds)])],
                        separated_matches=[dict(matches=rng.sample(pairs, 2), min_gap=rng.randint(1, 3))],
                        home_required=[dict(team=rng.choice(teams), rounds=[rng.choice(rounds)])])
            expected = next((cost for cost, plan in plans if allowed(plan, data)), None)
            feasible += expected is not None
            if expected is not None:
                # Limit jest ścisły. Koszt optimum musi się zmieścić dopiero
                # po zwiększeniu limitu co najmniej o jeden.
                for delta in (0, 1):
                    capped = repair_dates(data, set(rounds), monotonic()+1,
                                          allow_feasible=True, ceiling=expected+delta)
                    if bool(capped) != bool(delta):
                        raise RuntimeError((n, i, expected, delta, capped))
            for allow_feasible in (False, True):
                result = repair_dates(data, set(rounds), monotonic()+1, allow_feasible=allow_feasible)
                if (result is None) != (expected is None):
                    raise RuntimeError((n, i, expected, result))
                if result:
                    lower, dates = result
                    plan = old.copy()
                    for a, b, t in dates:
                        plan[frozenset((a, b))] = t
                    cost = sum(old[p] != t for p, t in plan.items())
                    if not lower <= expected <= cost or (not allow_feasible and lower != cost):
                        raise RuntimeError((n, i, lower, expected, cost))
                    if (cost, plan) not in plans or not allowed(plan, data):
                        raise RuntimeError((n, i, plan))
        print(n, len(plans), "plans,", feasible, "feasible,", 120-feasible, "infeasible")


if __name__ == "__main__":
    main()
