# SPDX-License-Identifier: MIT
"""Weryfikacja pierwszego wyniku bez jawnego wskazania grup."""
from time import monotonic
from unittest.mock import patch

from solver import group_from_roles, solve
from stress import check_schedule, odd_instance, split_instance


def instance(n, seed):
    if n % 2:
        return odd_instance("K4", seed, n)[0]
    return split_instance("K3", seed, n)[0]


def verify(n, seed):
    data = instance(n, seed)
    published = []
    start = monotonic()
    with patch("solver.planning.Season", side_effect=AssertionError("Pełny model przed publikacją")):
        result = solve(data, 1, published.append)
    elapsed = monotonic() - start
    assert published == [result] and result["status"] == "FEASIBLE", (seed, n, result)
    cost = check_schedule(data, result["matches"])["breaks"]
    assert cost == result["penalties"]["breaks"]
    print(seed, n, cost, round(elapsed, 4), flush=True)


def check_mirror():
    # W pierwszej kolejce międzygrupowej jesienny gospodarz gra rewanż na wyjeździe.
    teams = list("ABCDEFGH")
    data = dict(teams=teams, legs=2,
                tv_picks=[dict(id="tv", teams=["A", "B"], round=11, home="B")])
    assert group_from_roles(data) == ({"A"}, 7)
    data["home_required"] = [dict(id="h", team="B", rounds=[4])]
    assert group_from_roles(data) is None


if __name__ == "__main__":
    check_mirror()
    for seed in range(84000, 84100):
        for size in (25, 24, 17, 20, 16, 9):
            verify(size, seed)
