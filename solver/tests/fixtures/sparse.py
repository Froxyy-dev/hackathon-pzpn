# SPDX-License-Identifier: MIT
"""Nowe ligowe przypadki K3 z pojedynczą zamianą kolejek."""

from itertools import combinations
from random import Random

from .leagues import circle, measure
from .stress import add_constraints


def transposed(seed, n):
    rng = Random(seed)
    teams = [f"Club-{x}" for x in rng.sample(range(1000), n)]
    legs = 1 + seed % 2
    games = circle(teams, legs)
    if seed % 4 >= 2:
        games = [dict(g, home=g["away"], away=g["home"]) for g in games]
    rng.shuffle(teams)
    data = dict(teams=teams, legs=legs, scored=["K3"])
    r = n - 1
    swaps = [(i, j) for i, j in combinations(range(r), 2) if 1 < j - i < r - 1]
    rng.shuffle(swaps)
    for i, j in swaps:
        order = list(range(r))
        order[i], order[j] = j, i
        plan = [
            dict(g, round=1 + order[(g["round"] - 1) % r] + r * ((g["round"] - 1) // r))
            for g in games
        ]
        try:
            measure(data, plan)
        except ValueError:
            continue
        break
    else:
        raise ValueError(seed)
    data["tv_picks"] = []
    for k, g in enumerate(rng.sample(plan, n + seed % 4)):
        pair = [g["home"], g["away"]]
        rng.shuffle(pair)
        pick = dict(id=f"tv{k}", teams=pair, round=g["round"])
        if rng.random() < 0.6:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    data["home_forbidden"] = [
        dict(id=f"x{k}", team=g["away"], rounds=[g["round"]])
        for k, g in enumerate(rng.sample(plan, n))
    ]
    return add_constraints(data, plan, seed)
