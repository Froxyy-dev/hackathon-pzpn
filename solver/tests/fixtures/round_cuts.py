# SPDX-License-Identifier: MIT
"""Liga z wąskim gardłem w jednej kolejce oraz kontrola po odblokowaniu jednej pary."""

from itertools import combinations
from random import Random

from ortools.sat.python import cp_model as cp

from .leagues import matchings, measure, orient


def cut_pair(n, seed, hubs=0, extra=False):
    rng = Random(seed)
    names = [f"Klub-{v}" for v in rng.sample(range(10000), n)]
    legs = 1 + seed % 2
    games = orient(matchings(n, rng), names, legs, rng)
    r = n - 1 + n % 2
    t = rng.randrange(1, r + 1)
    pairs = [(g["home"], g["away"]) for g in games if g["round"] == t]
    rng.shuffle(pairs)
    bridge = pairs.pop()
    groups = [{a} for a in bridge]
    if n % 2:
        groups.append(set(names) - set(bridge) - {a for p in pairs for a in p})
    for _ in range(hubs):
        _, a = pairs.pop()
        groups.append({a})
    for i, pair in enumerate(pairs):
        groups[i % len(groups)].update(pair)
    # Każda nieparzysta grupa potrzebuje rywala spoza grupy lub pauzy.
    # Po zamknięciu mostu potrzeba o dwie takie możliwości za dużo.
    assert len(groups) == hubs + n % 2 + 2 and all(len(g) % 2 for g in groups)
    rules = []
    for left, right in combinations(groups, 2):
        for a in sorted(left):
            for b in sorted(right):
                date = t + r * rng.randrange(legs)
                rules.append(dict(id=f"ban{len(rules)}", teams=[a, b], rounds=[date]))
    if extra:
        # Usuń losowo też krawędzie wewnątrz grup i przy łącznikach.
        # Zachowaj wszystkie pary rozgrywane w poprawnym wariancie.
        keep = {frozenset((g["home"], g["away"])) for g in games if g["round"] == t}
        banned = {frozenset(p["teams"]) for p in rules}
        skip = keep | banned
        for pair in combinations(names, 2):
            if frozenset(pair) not in skip and rng.random() < 0.35:
                rules.append(dict(id=f"ban{len(rules)}", teams=list(pair), rounds=[t]))
    rng.shuffle(rules)
    rng.shuffle(names)
    data = dict(
        schema_version="1.0",
        teams=names,
        legs=legs,
        allow_byes=bool(n % 2),
        scored=["K4" if n % 2 else "K3"],
        forbidden_match=rules,
    )
    positive = dict(data, forbidden_match=[p for p in rules if set(p["teams"]) != set(bridge)])
    measure(positive, games)
    return data, positive, games


def verify_proof(data, conflict):
    """Niezależny model jednej kolejki, używa tylko ID z podanego dowodu."""
    clubs = data["teams"]
    n = len(clubs)
    r = n - 1 + n % 2
    rules = [p for p in data["forbidden_match"] if p["id"] in conflict]
    assert rules and {p["id"] for p in rules} == set(conflict)
    assert len({(t - 1) % r for p in rules for t in p["rounds"]}) == 1
    banned = {frozenset(p["teams"]) for p in rules}
    m = cp.CpModel()
    pairs = {p: m.new_bool_var("") for p in combinations(clubs, 2) if frozenset(p) not in banned}
    for club in clubs:
        m.add_at_most_one(v for pair, v in pairs.items() if club in pair)
    m.add(sum(pairs.values()) == n // 2)
    s = cp.CpSolver()
    s.parameters.num_search_workers = 1
    s.parameters.linearization_level = 2
    s.parameters.max_time_in_seconds = 2
    assert s.solve(m) == cp.INFEASIBLE
