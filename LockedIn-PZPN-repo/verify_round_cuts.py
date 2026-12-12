"""Liga z wąskim gardłem w jednej kolejce oraz kontrola po odblokowaniu jednej pary."""
from itertools import combinations
from random import Random
from time import monotonic
from ortools.sat.python import cp_model as cp

from verify_generalization import matchings, orient, measure


def cut_pair(n, seed, hubs=0, extra=False):
    rng = Random(seed)
    names = [f"Klub-{v}" for v in rng.sample(range(10000), n)]
    legs = 1 + seed%2
    games = orient(matchings(n, rng), names, legs, rng)
    r = n-1+n%2
    t = rng.randrange(1,r+1)
    pairs = [(g["home"],g["away"]) for g in games if g["round"] == t]
    rng.shuffle(pairs)
    bridge = pairs.pop()
    groups = [{a} for a in bridge]
    if n%2:
        groups.append(set(names)-set(bridge)-{a for p in pairs for a in p})
    for _ in range(hubs):
        _,a = pairs.pop()
        groups.append({a})
    for i,pair in enumerate(pairs):
        groups[i%len(groups)].update(pair)
    # Każda nieparzysta grupa potrzebuje rywala spoza grupy lub pauzy.
    # Po zamknięciu mostu potrzeba o dwie takie możliwości za dużo.
    assert len(groups) == hubs+n%2+2 and all(len(g)%2 for g in groups)
    rules = []
    for left,right in combinations(groups,2):
        for a in sorted(left):
            for b in sorted(right):
                date = t+r*rng.randrange(legs)
                rules.append(dict(id=f"ban{len(rules)}",teams=[a,b],rounds=[date]))
    if extra:
        # Usuń losowo też krawędzie wewnątrz grup i przy łącznikach.
        # Zachowaj wszystkie pary rozgrywane w poprawnym wariancie.
        keep = {frozenset((g["home"],g["away"])) for g in games if g["round"] == t}
        banned = {frozenset(p["teams"]) for p in rules}
        skip = keep | banned
        for pair in combinations(names,2):
            if frozenset(pair) not in skip and rng.random() < .35:
                rules.append(dict(id=f"ban{len(rules)}",teams=list(pair),rounds=[t]))
    rng.shuffle(rules)
    rng.shuffle(names)
    data = dict(schema_version="1.0",teams=names,legs=legs,allow_byes=bool(n%2),
                scored=["K4" if n%2 else "K3"],forbidden_match=rules)
    positive = dict(data,forbidden_match=[p for p in rules if set(p["teams"])!=set(bridge)])
    measure(positive,games)
    return data,positive,games


def verify_proof(data, conflict):
    """Niezależny model jednej kolejki, używa tylko ID z podanego dowodu."""
    clubs = data["teams"]
    n = len(clubs)
    r = n-1+n%2
    rules = [p for p in data["forbidden_match"] if p["id"] in conflict]
    assert rules and {p["id"] for p in rules} == set(conflict)
    assert len({(t-1)%r for p in rules for t in p["rounds"]}) == 1
    banned = {frozenset(p["teams"]) for p in rules}
    m = cp.CpModel()
    pairs = {p:m.new_bool_var("") for p in combinations(clubs,2) if frozenset(p) not in banned}
    for club in clubs:
        m.add_at_most_one(v for pair,v in pairs.items() if club in pair)
    m.add(sum(pairs.values()) == n//2)
    s = cp.CpSolver()
    s.parameters.num_search_workers = 1
    s.parameters.linearization_level = 2
    s.parameters.max_time_in_seconds = 2
    assert s.solve(m) == cp.INFEASIBLE


def check_graphs():
    """Porównaj z pełnym przeglądem wszystkich skojarzeń na sześciu wierzchołkach."""
    from solver import odd_components

    def perfect(nodes, graph):
        if not nodes:
            return True
        i = min(nodes)
        return any(perfect(nodes-{i,j},graph) for j in nodes if graph[i] >> j & 1)

    pairs = list(combinations(range(6),2))
    hits = missed = 0
    for bits in range(1 << len(pairs)):
        graph = [0]*6
        for k,(i,j) in enumerate(pairs):
            if bits >> k & 1:
                graph[i] |= 1 << j
                graph[j] |= 1 << i
        cut = odd_components(graph)
        feasible = perfect(set(range(6)), graph)
        if cut is not None:
            assert not feasible, (bits,cut)
            hits += 1
        elif not feasible:
            missed += 1
    print("grafy",1<<len(pairs),"dowody",hits,"pominięte",missed,flush=True)


if __name__ == "__main__":
    from solver import opponent_conflict
    check_graphs()
    for extra in (False,True):
        detected = count = 0
        start = monotonic()
        for hubs in range(5):
            for n in (16,17,20,24,25):
                for seed in range(102000,102010):
                    negative,positive,w = cut_pair(n,seed,hubs,extra)
                    assert not opponent_conflict(positive), (n,seed,hubs)
                    ids = opponent_conflict(negative)
                    count += 1
                    if ids:
                        verify_proof(negative,ids)
                        detected += 1
        print("dodatkowe zakazy",extra,"pary",count,"dowody",detected,
              "czas",round(monotonic()-start,3),flush=True)
