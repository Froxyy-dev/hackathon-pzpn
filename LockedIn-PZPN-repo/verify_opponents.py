# SPDX-License-Identifier: MIT
"""Niezależna kontrola konfliktów między przeciwnikami a dostępnymi terminami."""
from itertools import combinations
from random import Random

from solver import opponent_conflict
from stress import check_schedule
from verify_dates import enumerate_plans
from verify_fresh import circle


def possible(plans, rounds, data, ids):
    """Przegląd układów par i obu orientacji, tylko dla reguł z dowodu."""
    def selected(field):
        return [r for r in data[field] if r["id"] in ids]

    picks = [(frozenset(r["teams"]), (r["round"]-1) % rounds + 1)
             for r in selected("tv_picks")]
    bans = [(frozenset(r["teams"]), (t-1) % rounds + 1)
            for r in selected("forbidden_match") for t in r["rounds"]]
    required = {(r["team"], t) for r in selected("home_required") for t in r["rounds"]}
    closed = {(r["team"], t) for r in selected("home_forbidden") for t in r["rounds"]}

    def hosts(a, b, t):
        if (a, t) in closed or (b, t) in required:
            return False
        return data["legs"] == 1 or ((b, t+rounds) not in closed and (a, t+rounds) not in required)

    for plan in plans:
        if any(plan[p] != t for p, t in picks) or any(plan[p] == t for p, t in bans):
            continue
        if any(not any(a in p and t == (day-1) % rounds + 1 for p, t in plan.items())
               for a, day in required):
            continue
        if all(hosts(a, b, t) or hosts(b, a, t) for (a, b), t in plan.items()):
            return True
    return False


def verify_small(n, detect=opponent_conflict):
    rng = Random(1700+n)
    teams = list("ABCDE"[:n])
    rounds = n - 1 + n % 2
    pairs = list(combinations(teams, 2))
    plans = [plan for _, plan in enumerate_plans(
        teams, {frozenset(p): 1 for p in pairs}, range(1, rounds+1))]
    total = 0
    for i in range(1000):
        legs = 1 + i % 2
        days = range(1, legs*rounds+1)
        data = dict(teams=teams, legs=legs,
                    tv_picks=[dict(id=f"v{j}", teams=list(p), round=rng.choice(days))
                              for j, p in enumerate(rng.sample(pairs, rng.randrange(n)))],
                    forbidden_match=[dict(id=f"b{j}", teams=list(p), rounds=rng.sample(days, 2))
                                     for j, p in enumerate(rng.sample(pairs, rng.randrange(n)))])
        for field in ("home_forbidden", "home_required"):
            data[field] = [dict(id=field+a, team=a, rounds=rng.sample(days, rng.randint(1, 3)))
                           for a in rng.sample(teams, rng.randrange(n))]
        ids = detect(data)
        if ids:
            total += 1
            if possible(plans, rounds, data, set(ids)):
                raise AssertionError((data, ids))
    assert total > 0
    print(n, "klubów,", len(plans), "układów par,", total, "potwierdzonych dowodów")


def instances(n, k, seed):
    """K rywali w k albo k−1 terminach. Reszta ligi pozostaje swobodna."""
    rng = Random(seed)
    teams = [f"C{i}" for i in range(n)]
    legs = 1 + seed % 2
    rounds = n - 1 + n % 2
    games = [g for g in circle(teams+[None]*(n % 2), legs) if g["home"] and g["away"]]
    rng.shuffle(teams)
    focus = teams[0]
    partners = {g["round"]: g["away"] if g["home"] == focus else g["home"]
                for g in games if g["round"] <= rounds and focus in (g["home"], g["away"])}
    dates = rng.sample(list(partners), k)

    def build(count):
        rules = []
        for i, t in enumerate(dates):
            banned = [r + rng.randrange(legs)*rounds for r in range(1, rounds+1) if r not in dates[:count]]
            rules.append(dict(id=f"b{i}", teams=[focus, partners[t]], rounds=banned))
        return dict(teams=teams, legs=legs, allow_byes=bool(n % 2),
                    scored=["K4" if n % 2 else "K3"], forbidden_match=rules)

    good = build(k)
    check_schedule(good, games)
    return good, build(k-1)


if __name__ == "__main__":
    for n in (4, 5):
        verify_small(n)
    for n, k in [(9, 5), (17, 9), (25, 13), (25, 20), (16, 8), (20, 10), (24, 12)]:
        for seed in range(66000, 66020):
            good, bad = instances(n, k, seed)
            assert not opponent_conflict(good)
            assert set(opponent_conflict(bad) or []) == {r["id"] for r in bad["forbidden_match"]}
    print("140 par kontrolnych K3 i K4.")
