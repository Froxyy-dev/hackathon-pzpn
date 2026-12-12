# SPDX-License-Identifier: MIT
"""Sprawdź dokładność modelu ról K3 na małych ligach przy ustalonych terminach."""
from itertools import product
from random import Random
from time import monotonic

from check import validate
from solver import orient_dates
from verify_fresh import circle


def reverse(g, delta=0):
    return dict(round=g["round"]+delta, home=g["away"], away=g["home"])


def verify(n, legs):
    rng = Random(n*100 + legs)
    teams = list("ABCDEF"[:n])
    games = circle(teams, legs)
    autumn = circle(teams, 1)
    rng.shuffle(autumn)
    # TV ustala wszystkie pary oprócz najwyżej ośmiu, by pełny przegląd
    # gospodarzy mieścił się w 256 wariantach również dla sześciu klubów.
    fixed, free = autumn[:-8], autumn[-8:]
    picks = []
    for i, g in enumerate(fixed):
        if legs == 2 and i%2:
            g = reverse(g, n-1)
        picks.append(dict(id=f"tv{i}", teams=[g["home"], g["away"]],
                          round=g["round"], home=g["home"]))
    plans = []
    for flags in product((False, True), repeat=len(free)):
        plan = fixed + [reverse(g) if flag else g for flag, g in zip(flags, free)]
        if legs == 2:
            plan += [reverse(g, n-1) for g in plan]
        plans.append(plan)
    good = 0
    for i in range(40):
        a, b = rng.sample(games, 2)
        data = dict(teams=teams, legs=legs, scored=["K3"], tv_picks=picks,
                    home_required=[dict(id="r", team=a["home"], rounds=[a["round"]])],
                    home_forbidden=[dict(id="f", team=b["away"], rounds=[b["round"]])])
        if i%3 == 1:
            data["security_pairs"] = [dict(id="p", teams=rng.sample(teams, 2))]
        elif i%3 == 2:
            data["security_groups"] = [dict(id="g", teams=rng.sample(teams, 3), max_home=2)]
        best = None
        for plan in plans:
            try:
                cost = validate(data, plan)["breaks"]
            except ValueError:
                continue
            if best is None or cost < best:
                best = cost
        found = orient_dates(data, games, monotonic()+1, minimize_breaks=True)
        actual = validate(data, found)["breaks"] if found else None
        if actual != best:
            raise AssertionError((n, legs, i, best, actual))
        good += found is not None
    print(n, legs, "minima", good, "niewykonalne", 40-good, flush=True)


if __name__ == "__main__":
    for size in (4, 6):
        for rounds in (1, 2):
            verify(size, rounds)
