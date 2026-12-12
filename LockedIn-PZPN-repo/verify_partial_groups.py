# SPDX-License-Identifier: MIT
"""Sprawdź rozpoznawanie części grupy po usunięciu części zakazów par."""
from random import Random
from time import monotonic

from solver import solve
from stress import check_schedule
from verify_group_constraints import mixed


def partial(n, seed, fraction):
    data = mixed(n, seed)
    rng = Random(seed)
    # Reguły b0, b1, … ograniczają kluby do wspólnego zbioru dat.
    # Pozostałe warunki generatora, w tym ban0, ban1, …, zostają.
    data["forbidden_match"] = [rule for rule in data["forbidden_match"]
                               if not rule["id"].startswith("b") or not rule["id"][1:].isdigit()
                               or rng.random() < fraction]
    return data


if __name__ == "__main__":
    for start, fraction in [(80000, .8), (81000, .5), (82000, .35), (83000, .2)]:
        for seed in range(start, start+100):
            for n in (25, 24):
                data = partial(n, seed, fraction)
                t = monotonic()
                result = solve(data, 1)
                elapsed = monotonic()-t
                assert result["status"] == "FEASIBLE", (seed, n, result)
                cost = check_schedule(data, result["matches"])["breaks"]
                print(seed, n, cost, round(elapsed, 4), flush=True)
