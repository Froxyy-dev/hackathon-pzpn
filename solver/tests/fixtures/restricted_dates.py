# SPDX-License-Identifier: MIT
"""K4 i ligi parzyste z krótkimi listami dostępnych kolejek dla każdej pary."""

from random import Random

from .leagues import matchings, measure, orient


def restricted_dates(n, seed, width, max_width=None, *, roles=0):
    """Przy max_width każda para otrzymuje własny rozmiar listy dat."""
    rounds = n - 1 + n % 2
    if max_width is None:
        max_width = width
    if not 1 <= width <= max_width < n:
        raise ValueError("Liczba dostępnych kolejek musi należeć do zakresu 1..n-1")
    rng = Random(seed)
    names = [f"Klub {i}" for i in range(n)]
    plan = matchings(n, rng)
    legs = 1 + seed % 2
    games = orient(plan, names, legs, rng)
    rules = []
    for i, (t, a, b) in enumerate(plan):
        other = [r for r in range(1, rounds + 1) if r != t]
        # Dla stałej szerokości zachowaj dotychczasową sekwencję losowań.
        available = width if width == max_width else rng.randint(width, max_width)
        forbidden = sorted(rng.sample(other, rounds - available))
        rules.append(dict(id=f"M{i}", teams=[names[a], names[b]], rounds=forbidden))
    return finish(names, games, legs, rules, rng, roles)


def calendar_union(n, seed, count, *, roles=0, drop=0):
    """Dopuść dla każdej pary wszystkie daty z kilku pełnych rozkładów."""
    rounds = n - 1 + n % 2
    if not 1 <= count < n:
        raise ValueError("Liczba rozkładów musi należeć do zakresu 1..n-1")
    rng = Random(seed)
    names = [f"Klub {i}" for i in range(n)]
    legs = 1 + seed % 2
    first = matchings(n, rng)
    games = orient(first, names, legs, rng)
    allowed = {}
    for i in range(count):
        plan = first if i == 0 else matchings(n, rng)
        for t, a, b in plan:
            # Zachowaj numeryczny porządek par z serii dla lig parzystych.
            if n % 2:
                pair = tuple(sorted((names[a], names[b])))
            else:
                pair = names[min(a, b)], names[max(a, b)]
            allowed.setdefault(pair, set()).add(t)

    # Dwa rozkłady mogą przypisać mecz do tej samej kolejki. Kalendarz
    # pierwszego rozkładu z gospodarzami pozostaje poprawnym świadkiem.
    dates = set(range(1, rounds + 1))
    rules = [
        dict(id=f"f{k}", teams=list(pair), rounds=sorted(dates - choices))
        for k, (pair, choices) in enumerate(allowed.items())
    ]
    data, games = finish(names, games, legs, rules, rng, roles)
    if drop:
        # Osobny generator pozwala porównać te same losowania ról i dat
        # przed dodaniem nowych zakazów. Chronimy tylko plan świadka.
        extra = Random(seed + 76)
        eligible = [r for r in rules if len(r["rounds"]) < rounds - 1]
        if not 0 <= drop <= len(eligible):
            raise ValueError("Za mało par z więcej niż jedną datą")
        chosen = {
            frozenset((g["home"], g["away"])): g["round"] for g in games if g["round"] <= rounds
        }
        for rule in extra.sample(eligible, drop):
            keep = chosen[frozenset(rule["teams"])]
            others = dates - set(rule["rounds"]) - {keep}
            rule["rounds"].append(extra.choice(sorted(others)))
            rule["rounds"].sort()
        measure(data, games)
    return data, games


def resample_dates(data, games, seed):
    """Losuj niezależne daty zastępcze, zachowując liczbę opcji każdej pary."""
    rng = Random(seed)
    n = len(data["teams"])
    rounds = n - 1 + n % 2
    dates = {frozenset((g["home"], g["away"])): g["round"] for g in games if g["round"] <= rounds}
    rules = []
    for rule in data["forbidden_match"]:
        keep = dates[frozenset(rule["teams"])]
        others = [t for t in range(1, rounds + 1) if t != keep]
        banned = sorted(rng.sample(others, len(rule["rounds"])))
        rules.append(dict(rule, rounds=banned))
    result = dict(data, forbidden_match=rules)
    measure(result, games)
    return result


def finish(names, games, legs, rules, rng, roles):
    """Przetasuj wejście i wylosuj role zgodne ze świadkiem."""
    n = len(names)
    # Zachowaj kolejność losowania obu dotychczasowych serii testów.
    if n % 2:
        rng.shuffle(rules)
        rng.shuffle(names)
    else:
        rng.shuffle(names)
        rng.shuffle(rules)
    data = dict(
        schema_version="1.0",
        teams=names,
        legs=legs,
        scored=[],
        forbidden_match=[rule for rule in rules if rule["rounds"]],
    )
    if n % 2:
        data.update(allow_byes=True, scored=["K4"])
    # Ograniczenia stadionów czerpiemy z niezależnego planu. Osobne
    # losowanie zachowuje te same listy terminów przy zmianie liczby ról.
    if not 0 <= roles <= n * (n - 1) // 2:
        raise ValueError("Za dużo ustalonych ról na rundę")
    if roles:
        for field, role in (("home_required", "home"), ("home_forbidden", "away")):
            selected = rng.sample(games, roles)
            data[field] = [
                dict(id=f"{field}_{i}", team=g[role], rounds=[g["round"]])
                for i, g in enumerate(selected)
            ]
    measure(data, games)
    return data, games


def add_bye_bans(data, games, count):
    """Zamknij stadion pauzującego klubu w pierwszych count kolejkach."""
    teams = data["teams"]
    if len(teams) % 2 == 0 or not 1 <= count <= len(teams):
        raise ValueError("Potrzebna jest nieparzysta liga i liczba kolejek od 1 do n.")
    played = {(g["round"], g[role]) for g in games for role in ("home", "away")}
    rules = data.setdefault("home_forbidden", [])
    for t in range(1, count + 1):
        team = next(a for a in teams if (t, a) not in played)
        rules.append(dict(id=f"bye{t}", team=team, rounds=[t]))
    measure(data, games)
