# SPDX-License-Identifier: MIT
"""Porównaj programowanie dynamiczne z pełnym przeglądem w tej samej rodzinie."""
from itertools import product
from random import Random

from solver import paired_roles
from stress import check_schedule
from verify_fresh import circle


def exhaustive(teams, games, legs):
    rows = []
    clubs = set(teams)
    for t in range(1, len(teams)):
        pairs = [(g["home"], g["away"]) for g in games if g["round"] == t]
        rows.append([set(p) for p in product(*pairs)])
    blocks = [[(h, clubs-h) for h in first if clubs-h in second]
              for first, second in zip(rows[::2], rows[1::2])]
    best = float("inf")
    for groups in product(*blocks, [(h,) for h in rows[-1]]):
        hosts = [h for pair in groups for h in pair]
        if legs == 2:
            hosts += [clubs-h for h in hosts]
        cost = sum(len(a & b) + len(clubs - a - b) for a, b in zip(hosts, hosts[1:]))
        best = min(best, cost)
    return best


if __name__ == "__main__":
    rng = Random(74900)
    for n in (4, 6, 8, 10):
        teams = list("ABCDEFGHIJ"[:n])
        for seed in range(20):
            legs = 1 + seed % 2
            data = dict(teams=teams, legs=legs, scored=["K3"])
            games = circle(teams, legs)
            order = rng.sample(range(1, n), n-1)
            for g in games:
                leg, t = divmod(g["round"]-1, n-1)
                g["round"] = order[t] + leg*(n-1)
            rng.shuffle(games)
            result = paired_roles(data, games)
            actual = check_schedule(data, result)["breaks"]
            expected = exhaustive(teams, games, legs)
            assert actual == expected, (n, seed, actual, expected)
        print(n, "klubów, 20 zgodnych wyników")
