# SPDX-License-Identifier: MIT
"""Pary K4. Dwie pełne kolejki wymuszają pauzę raz różnych, raz tych samych drużyn."""
from time import monotonic

from solver import solve
from stress import SIZES, check_schedule, odd_instance


def instances(n, seed):
    data, witness = odd_instance("K4", seed, n)
    teams = data["teams"]

    def row(t):
        return [[g["home"], g["away"]] for g in witness if g["round"] == t]

    def missing(pairs):
        club, = set(teams) - {a for pair in pairs for a in pair}
        return club

    first = row(1)
    idle = missing(first)
    for t in range(2, n + 1):
        second = row(t)
        other = missing(second)
        # Zajmij klub, który miał pauzować w drugiej wybranej kolejce,
        # zostawiając wolny klub z pierwszej. Nie powtarzaj żadnej pary.
        changed = [[other if a == idle else a for a in pair] for pair in second]
        if len(set(map(frozenset, first + changed))) == n - 1:
            break
    else:
        raise ValueError(f"Nie znaleziono zamiany dla {n} klubów")

    def picks(pairs, number):
        return [dict(id=f"tv{number}_{i}", teams=pair, round=number)
                for i, pair in enumerate(pairs)]

    ok = dict(teams=teams, legs=data["legs"], scored=["K4"], allow_byes=True,
              tv_picks=picks(first, 1) + picks(second, t))
    check_schedule(ok, witness)
    return ok, dict(ok, tv_picks=picks(first, 1) + picks(changed, t))


if __name__ == "__main__":
    for n in SIZES["K4"]:
        for seed in range(2):
            ok, bad = instances(n, seed)
            for data, expected in ((ok, "FEASIBLE"), (bad, "INFEASIBLE_PROVEN")):
                start = monotonic()
                result = solve(data, seconds=4)
                if result["status"] != expected:
                    raise ValueError((n, seed, expected, result["status"]))
                if expected == "FEASIBLE":
                    check_schedule(data, result["matches"])
                print(n, seed, expected, round(monotonic() - start, 3), flush=True)
