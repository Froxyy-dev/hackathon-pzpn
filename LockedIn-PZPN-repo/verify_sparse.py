# SPDX-License-Identifier: MIT
"""Nowe ligowe przypadki K3 z pojedynczą zamianą kolejek."""
import argparse
from itertools import combinations
from random import Random
from time import monotonic

from solver import sparse_circle
from stress import add_constraints, circle, measure, mixed_instance


def transposed(seed, n):
    rng = Random(seed)
    teams = [f"Club-{x}" for x in rng.sample(range(1000), n)]
    legs = 1 + seed%2
    games = circle(teams, legs)
    if seed%4 >= 2:
        games = [dict(g, home=g["away"], away=g["home"]) for g in games]
    rng.shuffle(teams)
    data = dict(teams=teams, legs=legs, scored=["K3"])
    r = n-1
    swaps = [(i, j) for i, j in combinations(range(r), 2) if 1 < j-i < r-1]
    rng.shuffle(swaps)
    for i, j in swaps:
        order = list(range(r))
        order[i], order[j] = j, i
        plan = [dict(g, round=1+order[(g["round"]-1)%r]+r*((g["round"]-1)//r)) for g in games]
        try:
            measure(data, plan)
        except ValueError:
            continue
        break
    else:
        raise ValueError(seed)
    data["tv_picks"] = []
    for k, g in enumerate(rng.sample(plan, n+seed%4)):
        pair = [g["home"], g["away"]]
        rng.shuffle(pair)
        pick = dict(id=f"tv{k}", teams=pair, round=g["round"])
        if rng.random() < .6:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    data["home_forbidden"] = [dict(id=f"x{k}", team=g["away"], rounds=[g["round"]])
                              for k, g in enumerate(rng.sample(plan, n))]
    return add_constraints(data, plan, seed)


def feed():
    from feed_cases import enqueue

    for seed, n in [(94015, 24), (94007, 24), (94031, 20)]:
        data, games = mixed_instance("K3", seed, n)
        enqueue(data, games, "adjacent", seed,
                "Sąsiednie kolejki zamienione miejscami, transmisje i ograniczenia stadionów.",
                "Pierwszy plan v26 miał więcej przerw niż konstrukcja generatora.")
    for seed in (95025, 95037, 95029, 95030):
        data, games = transposed(seed, 24)
        enqueue(data, games, "transposed", seed,
                "Zamiana odległych kolejek, niepełna lista gospodarzy TV i grupy bezpieczeństwa.",
                "Długie poszukiwanie zamiany w verify_sparse.transposed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed", action="store_true")
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    if args.feed:
        feed()
    else:
        for i in range(args.offset, args.offset+args.count):
            for n in (16, 20, 24):
                for family, seed in (("adjacent", 94002+4*(i//2)+i%2), ("transposed", 95000+i)):
                    data, witness = (mixed_instance("K3", seed, n) if family == "adjacent"
                                     else transposed(seed, n))
                    start = monotonic()
                    games = sparse_circle(data, start+0.1)
                    elapsed = monotonic()-start
                    print(family, seed, n, measure(data, witness), round(elapsed, 4),
                          measure(data, games) if games else -1, flush=True)
