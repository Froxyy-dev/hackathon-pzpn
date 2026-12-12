# SPDX-License-Identifier: MIT
"""Pełny przegląd dat i gospodarzy dla K3 z dużą liczbą transmisji."""
from itertools import combinations, product
from random import Random
from time import monotonic

from check import validate
from solver.k3 import K3Quality
from solver import Season, cp
from verify_dates import enumerate_plans
from verify_fresh import circle


def exhaustive(data, plans):
    r = len(data["teams"])-1
    dates = {}
    fixed = {}
    for pick in data["tv_picks"]:
        pair = frozenset(pick["teams"])
        leg, t = divmod(pick["round"]-1, r)
        dates[pair] = t+1
        if "home" in pick:
            host = pick["home"]
            fixed[pair] = next(iter(pair-{host})) if leg else host
    best = None
    for _, plan in plans:
        if any(plan[pair] != t for pair, t in dates.items()):
            continue
        free = [p for p in plan if p not in fixed]
        for choice in product(*free):
            hosts = fixed | dict(zip(free, choice))
            games = [dict(round=t, home=hosts[p], away=next(iter(p-{hosts[p]})))
                     for p, t in plan.items()]
            if data["legs"] == 2:
                games += [dict(round=g["round"]+r, home=g["away"], away=g["home"])
                          for g in games]
            try:
                cost = validate(data, games)["breaks"]
            except ValueError:
                continue
            if best is None or cost < best:
                best = cost
    return best


def verify(n):
    rng = Random(88000+n)
    teams = list("ABCDEF"[:n])
    r = n-1
    pairs = {frozenset(p): 1 for p in combinations(teams, 2)}
    plans = enumerate_plans(teams, pairs, list(range(1, n)))
    feasible = 0
    for seed in range(80):
        legs = 1+seed%2
        picks = []
        sample = rng.sample(circle(teams, 1), len(pairs)*2//3)
        for i, g in enumerate(sample):
            a, b = g["home"], g["away"]
            leg = rng.randrange(legs)
            pick = dict(id=f"tv{i}", teams=[a, b], round=g["round"]+leg*r)
            if i < len(sample)-2:
                pick["home"] = (a, b)[leg]
            picks.append(pick)
        data = dict(teams=teams, legs=legs, scored=["K3"], tv_picks=picks,
                    max_streak=rng.choice([2, 3]),
                    home_forbidden=[dict(id="z", team=rng.choice(teams),
                                         rounds=[rng.randint(1, r*legs)])],
                    security_pairs=[dict(id="b", teams=rng.sample(teams, 2))])
        expected = exhaustive(data, plans)
        answers = []
        status = K3Quality(Season(data), answers.append).dense_start(monotonic()+1)
        if expected is None:
            assert status == cp.INFEASIBLE and not answers, (seed, data)
        else:
            assert status == cp.OPTIMAL, (seed, data)
            assert validate(data, answers[0]["matches"])["breaks"] == expected
            feasible += 1
    assert 0 < feasible < 80
    print(n, "klubów,", len(plans), "planów,", feasible, "optimów,", 80-feasible, "sprzeczności")


if __name__ == "__main__":
    verify(4)
    verify(6)
