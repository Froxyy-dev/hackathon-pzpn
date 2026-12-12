# SPDX-License-Identifier: MIT
"""Obciążenie obu konstrukcji grupowych z ograniczeniami TV, ról i odstępów."""
from random import Random
from time import monotonic

from solver import overfull_conflict, solve, split_schedule
from stress import check_schedule, odd_instance, split_instance
from verify_groups import cases


def mixed(n, seed):
    """Niezależna konstrukcja z generatora stress.py, także z regułami K16 i K17."""
    if n % 2:
        data, games = odd_instance("K4", seed, n)
    else:
        data, games = split_instance("K3", seed, n)
    data["forbidden_match"].extend(cases(n, seed)[0]["forbidden_match"])
    check_schedule(data, games)
    return data


def stadiums(n, seed):
    """Dodatkowe zakazy gry u siebie i transmisje z gospodarzem w obu rundach."""
    data = cases(n, seed)[1]
    blocks = []
    assert not overfull_conflict(data, blocks)
    witness = split_schedule(data, *blocks[0], monotonic()+1)
    rng = Random(seed)
    games = rng.sample(witness, n*2)
    data["home_required"] = [dict(id=f"h{i}", team=m["home"], rounds=[m["round"]])
                             for i, m in enumerate(games[:n//2])]
    data["home_forbidden"] = [dict(id=f"z{i}", team=m["away"], rounds=[m["round"]])
                              for i, m in enumerate(games[n//2:n])]
    data["tv_picks"] = [dict(id=f"v{i}", teams=[m["home"], m["away"]],
                             round=m["round"], home=m["home"])
                        for i, m in enumerate(games[n:])]
    rng.shuffle(data["teams"])
    check_schedule(data, witness)
    return data


if __name__ == "__main__":
    for generate, start, count in [(stadiums, 77000, 100), (stadiums, 78000, 200),
                                   (mixed, 79000, 100)]:
        for seed in range(start, start+count):
            for n in (25, 24):
                data = generate(n, seed)
                t = monotonic()
                result = solve(data, 1)
                elapsed = monotonic()-t
                assert result["status"] == "FEASIBLE", (seed, n, result)
                cost = check_schedule(data, result["matches"])["breaks"]
                print(seed, n, cost, round(elapsed, 4), flush=True)
