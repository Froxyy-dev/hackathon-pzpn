# SPDX-License-Identifier: MIT
"""Przetasowanie nazw w szablonie z transmisjami i obowiązkiem gry u siebie."""
from random import Random
from time import monotonic

from solver import overfull_conflict, solve, split_schedule
from stress import check_schedule
from verify_groups import cases


def instance(n, seed):
    data = cases(n, seed)[1]
    blocks = []
    assert not overfull_conflict(data, blocks)
    witness = split_schedule(data, *blocks[0], monotonic()+1)
    rng = Random(seed)
    games = rng.sample([g for g in witness if g["round"] <= n-1+n%2], n)
    data["home_required"] = [dict(id=f"h{i}", team=m["home"], rounds=[m["round"]])
                             for i, m in enumerate(games[:n//2])]
    data["tv_picks"] = [dict(id=f"v{i}", teams=[m["home"], m["away"]], round=m["round"])
                        for i, m in enumerate(games[n//2:])]
    rng.shuffle(data["teams"])
    check_schedule(data, witness)
    return data


if __name__ == "__main__":
    for seed in range(76000, 76100):
        for n in (24, 25):
            data = instance(n, seed)
            start = monotonic()
            result = solve(data, 0.5)
            assert result["status"] == "FEASIBLE", (seed, n, result)
            cost = check_schedule(data, result["matches"])["breaks"]
            print(seed, n, cost, round(monotonic()-start, 4), flush=True)
