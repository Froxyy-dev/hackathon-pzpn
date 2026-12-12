# SPDX-License-Identifier: MIT
"""Pary K4. Dwie pełne kolejki wymuszają pauzę raz różnych, raz tych samych drużyn."""
from itertools import permutations, product
from random import Random
from time import monotonic

from solver import bye_conflict, solve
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


def verify_graph(teams, blocked):
    """Niezależna kontrola permutacjami, także dla samych ID z dowodu."""
    rules = [dict(id=f"h{i}", team=club, rounds=[number])
             for i, (club, number) in enumerate(blocked)]
    n = len(teams)
    data = dict(teams=teams, home_required=rules, legs=2)
    conflict = bye_conflict(data)

    def exists(active):
        forbidden = {(rule["team"], (rule["rounds"][0] - 1) % n) for rule in active}
        return any(all((team, t) not in forbidden for t, team in enumerate(order))
                   for order in permutations(teams))

    if (conflict is None) != exists(rules):
        raise AssertionError((teams, blocked, conflict))
    if conflict and exists([rule for rule in rules if rule["id"] in conflict]):
        raise AssertionError(("Niewystarczający dowód", conflict, blocked))


def verify_matching():
    teams = list("ABC")
    edges = list(product(teams, range(1, 4)))
    for mask in range(1 << len(edges)):
        verify_graph(teams, [edge for i, edge in enumerate(edges) if mask & (1 << i)])

    rng = Random(10500)
    teams = list("ABCDE")
    for _ in range(1000):
        blocked = [(a, t + 5 * rng.randrange(2)) for a in teams for t in range(1, 6)
                   if rng.random() < 0.6]
        verify_graph(teams, blocked)

    # Trzy kolejki konkurują o dwie pauzy. Żadna z nich nie ma
    # pojedynczego wymuszonego klubu. Jeden zakaz pochodzi z rewanżu.
    picks = [dict(id=f"tv{pair}", round=t, teams=list(pair))
             for t, pairs in enumerate(("CD EF GH", "CE DG FH", "CF DH EG"), 1)
             for pair in pairs.split()]
    rules = [dict(id="host", team="I", rounds=[1, 2, 12])]
    data = dict(teams=list("ABCDEFGHI"), legs=2, allow_byes=True,
                scored=["K4"], tv_picks=picks, home_required=rules)
    if set(bye_conflict(data) or []) != {r["id"] for r in picks + rules}:
        raise AssertionError("Brak dowodu dla trzech kolejek i dwóch pauz")
    for drop in picks:
        if bye_conflict(dict(data, tv_picks=[p for p in picks if p != drop])):
            raise AssertionError("Po zwolnieniu jednej pary można przydzielić pauzy")
    if bye_conflict(dict(data, home_required=[])):
        raise AssertionError("Klub I może pauzować")
    print("Zgodne z permutacjami: 512 grafów 3×3 i 1000 grafów 5×5.")


if __name__ == "__main__":
    verify_matching()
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
                print(n, seed, expected, round(monotonic() - start, 6), flush=True)
