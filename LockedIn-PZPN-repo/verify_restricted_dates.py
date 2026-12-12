# SPDX-License-Identifier: MIT
"""K4 z krótką listą dostępnych kolejek dla każdej pary klubów."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import matchings, measure, orient
from verify_repair_starts import trial


def restricted_dates(n, seed, width, max_width=None, *, roles=0):
    """Przy max_width każda para otrzymuje własny rozmiar listy dat."""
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
        other = [r for r in range(1, n+1) if r != t]
        # Dla stałej szerokości zachowaj dotychczasową sekwencję losowań.
        available = width if width == max_width else rng.randint(width, max_width)
        forbidden = sorted(rng.sample(other, n-available))
        rules.append(dict(id=f"M{i}", teams=[names[a], names[b]], rounds=forbidden))
    return finish(names, games, legs, rules, rng, roles)


def calendar_union(n, seed, count, *, roles=0):
    """Dopuść dla każdej pary wszystkie daty z kilku pełnych rozkładów."""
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
            pair = tuple(sorted((names[a], names[b])))
            allowed.setdefault(pair, set()).add(t)

    # Dwa rozkłady mogą przypisać mecz do tej samej kolejki. Kalendarz
    # pierwszego rozkładu z gospodarzami pozostaje poprawnym świadkiem.
    dates = set(range(1, n + 1))
    rules = [dict(id=f"f{k}", teams=list(pair), rounds=sorted(dates - choices))
             for k, (pair, choices) in enumerate(allowed.items())]
    return finish(names, games, legs, rules, rng, roles)


def finish(names, games, legs, rules, rng, roles):
    """Przetasuj wejście i wylosuj role zgodne ze świadkiem."""
    n = len(names)
    rng.shuffle(rules)
    rng.shuffle(names)
    data = dict(schema_version="1.0", teams=names, legs=legs, allow_byes=True,
                scored=["K4"], forbidden_match=rules)
    # Ograniczenia stadionów czerpiemy z niezależnego planu. Osobne
    # losowanie zachowuje te same listy terminów przy zmianie liczby ról.
    if not 0 <= roles <= n*(n-1)//2:
        raise ValueError("Za dużo ustalonych ról na rundę")
    if roles:
        for field, role in (("home_required", "home"), ("home_forbidden", "away")):
            selected = rng.sample(games, roles)
            data[field] = [dict(id=f"{field}_{i}", team=g[role], rounds=[g["round"]])
                           for i, g in enumerate(selected)]
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=146000)
    cli.add_argument("--count", type=int, default=48)
    cli.add_argument("--seconds", type=float, default=4)
    cli.add_argument("--teams", type=int, choices=(9, 17, 25), default=25)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--calendars", type=int, help="Połącz dozwolone daty z tylu rozkładów par")
    mode.add_argument("--width", type=int, help="Liczba dostępnych kolejek na parę")
    cli.add_argument("--max-width", type=int,
                     help="Losuj liczbę dostępnych kolejek od --width do --max-width")
    cli.add_argument("--roles", type=int, default=0,
                     help="Ile wymagań i ile zakazów gry u siebie dodać do sezonu")
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    if args.calendars is not None and not 1 <= args.calendars < args.teams:
        cli.error("--calendars musi być dodatnie i mniejsze od liczby klubów")
    if args.width is not None and not 1 <= args.width < args.teams:
        cli.error("--width musi być dodatnie i mniejsze od liczby klubów")
    if args.max_width is not None and (args.width is None or not args.width <= args.max_width < args.teams):
        cli.error("--max-width wymaga --width i musi należeć do przedziału od --width do liczby klubów minus jeden")
    if not 0 <= args.roles <= args.teams*(args.teams-1)//2:
        cli.error("--roles musi mieścić się między zerem a liczbą meczów w rundzie")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        if args.calendars:
            data, games = calendar_union(args.teams, seed, args.calendars, roles=args.roles)
            label = f"union_{args.calendars}"
            family = f"round_{label}"
            description = f"Terminy z {args.calendars} niezależnych rozkładów par."
        else:
            width = args.width or 4 + (seed//2)%min(8, args.teams-4)
            data, games = restricted_dates(args.teams, seed, width, args.max_width, roles=args.roles)
            label = f"{width}-{args.max_width}" if args.max_width else str(width)
            family = "restricted_dates" if args.width is None else f"restricted_dates_{label}"
            description = f"Liczba dostępnych kolejek na parę w pierwszej rundzie wynosi {label}."
        try:
            first, _, _ = trial(solve, data, args.seconds)
            note = f"{first} s"
            keep = first > args.seconds/2
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, label, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            if args.roles:
                family += f"_roles_{args.roles}"
                description += f" Dodano po {args.roles} wymagań i zakazów gry u siebie."
            enqueue(data, games, family, seed, description, note)
    raise SystemExit(int(failures > 0))
