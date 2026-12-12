# SPDX-License-Identifier: MIT
"""Kontrola pojemności grup i terminarza złożonego z dwóch grup."""
from itertools import combinations
from random import Random
from time import monotonic

from solver import opponent_conflict, overfull_conflict, solve, split_schedule
from stress import check_schedule, odd_instance, split_instance
from verify_opponents import verify_small


def cases(n, seed):
    rng = Random(seed)
    if n % 2:
        base, witness = odd_instance("K4", seed, n)
        k = (n+1)//2
    else:
        base, witness = split_instance("K3", seed, n)
        k = n//2-1
    teams = [f"T{i}" for i in range(k)]
    rounds = n-1+n%2

    def make(dates, extra=False):
        rules = []
        for i, pair in enumerate(combinations(teams, 2)):
            days = [t+rng.randrange(base["legs"])*rounds for t in range(1, rounds+1)
                    if t not in dates]
            if extra:
                days.append(rng.choice(dates))
            rules.append(dict(id=f"b{i}", teams=list(pair), rounds=days))
        return dict(teams=base["teams"], legs=base["legs"], scored=base["scored"],
                    allow_byes=bool(n%2), forbidden_match=rules)

    good = make(range(1, k+1))
    check_schedule(good, witness)
    shuffled = rng.sample(range(1, rounds+1), k)
    return good, make(shuffled), make(shuffled[:-1]), make(shuffled[:-1], True)


def verify_group(n, seed):
    good, shuffled, bad, varied = cases(n, seed)
    assert not opponent_conflict(bad)
    for data in (bad, varied):
        assert overfull_conflict(data), (n, seed)
        assert solve(data, 0.5)["status"] == "INFEASIBLE_PROVEN"
    for data in (good, shuffled):
        blocks = []
        assert not overfull_conflict(data, blocks) and blocks
        games = split_schedule(data, *blocks[0], monotonic()+0.3)
        assert games, (n, seed, data is shuffled)
        check_schedule(data, games)
        # Zamiana ról we wszystkich meczach daje świadka po zamknięciu stadionu.
        closed = dict(data, home_forbidden=[dict(id="z", team=games[0]["home"],
                                                 rounds=[games[0]["round"]])])
        check_schedule(closed, [dict(round=g["round"], home=g["away"], away=g["home"])
                                for g in games])
        revised = split_schedule(closed, *blocks[0], monotonic()+0.3)
        assert revised, (n, seed, "stadion")
        check_schedule(closed, revised)


if __name__ == "__main__":
    for n in (4, 5):
        verify_small(n, overfull_conflict)
    for n in (9, 16, 17, 20, 24, 25):
        for seed in range(68000, 68004):
            verify_group(n, seed)
        print(n, "klubów, 8 sprzeczności i 16 poprawnych terminarzy")
