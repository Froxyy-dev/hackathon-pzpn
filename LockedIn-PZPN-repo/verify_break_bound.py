# SPDX-License-Identifier: MIT
"""Pełna kontrola dolnej granicy K3 dla czterech klubów."""
from itertools import combinations, product

from solver.bounds import balanced_breaks, break_lower_bound


def enumerate_bounds():
    """Wylicz zbilansowane role i wszystkie sposoby ukrycia części wpisów."""
    clubs = range(4)
    rounds = range(3)
    minimum = {}
    distinct = {}
    columns = list(combinations(clubs, 2))
    for hosts in product(columns, repeat=3):
        home = [tuple(i in row for row in hosts) for i in clubs]
        mirrored = [row + tuple(not bit for bit in row) for row in home]

        def breaks(roles):
            return sum(a == b for row in roles for a, b in zip(row, row[1:]))

        cost = breaks(home)
        both = breaks(mirrored)
        # Zespoły z identycznym ciągiem ról nie mogą rozegrać meczu.
        different = len(set(home)) == 4
        options = [[tuple((t, int(row[t]) ^ (t % 2)) for t in rounds if mask >> t & 1)
                    for mask in range(8)] for row in home]
        for rows in product(*options):
            # Przemianowanie klubów nie zmienia minimum.
            key = tuple(sorted(rows))
            minimum[key] = min(minimum.get(key, cost), cost)
            if different:
                one, two = distinct.get(key, (cost, both))
                distinct[key] = min(one, cost), min(two, both)
    return minimum, distinct


def verify():
    minimum, distinct = enumerate_bounds()
    for phases, optimum in minimum.items():
        actual = balanced_breaks(phases, 3)
        if actual != optimum:
            raise AssertionError((phases, actual, optimum))
    for phases, optima in distinct.items():
        for legs, optimum in enumerate(optima, 1):
            bound = break_lower_bound(phases, 3, legs)
            if bound > optimum:
                raise AssertionError((phases, legs, bound, optimum))
    return len(minimum), len(distinct)


if __name__ == "__main__":
    balanced, distinct = verify()
    print(f"Bilans kolejek: {balanced} układów. Różne role: {distinct} układów × 2 warianty rund.")
