# SPDX-License-Identifier: MIT
"""K4 i ligi parzyste z krótkimi listami dostępnych kolejek dla każdej pary."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import matchings, measure, orient
from verify_repair_starts import trial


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
        other = [r for r in range(1, rounds+1) if r != t]
        # Dla stałej szerokości zachowaj dotychczasową sekwencję losowań.
        available = width if width == max_width else rng.randint(width, max_width)
        forbidden = sorted(rng.sample(other, rounds-available))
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
    rules = [dict(id=f"f{k}", teams=list(pair), rounds=sorted(dates - choices))
             for k, (pair, choices) in enumerate(allowed.items())]
    data, games = finish(names, games, legs, rules, rng, roles)
    if drop:
        # Osobny generator pozwala porównać te same losowania ról i dat
        # przed dodaniem nowych zakazów. Chronimy tylko plan świadka.
        extra = Random(seed + 76)
        eligible = [r for r in rules if len(r["rounds"]) < rounds - 1]
        if not 0 <= drop <= len(eligible):
            raise ValueError("Za mało par z więcej niż jedną datą")
        chosen = {frozenset((g["home"], g["away"])): g["round"]
                  for g in games if g["round"] <= rounds}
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
    dates = {frozenset((g["home"], g["away"])): g["round"]
             for g in games if g["round"] <= rounds}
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
    data = dict(schema_version="1.0", teams=names, legs=legs, scored=[],
                forbidden_match=[rule for rule in rules if rule["rounds"]])
    if n % 2:
        data.update(allow_byes=True, scored=["K4"])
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


def add_bye_bans(data, games, count):
    """Zamknij stadion pauzującego klubu w pierwszych count kolejkach."""
    teams = data["teams"]
    if len(teams) % 2 == 0 or not 1 <= count <= len(teams):
        raise ValueError("Potrzebna jest nieparzysta liga i liczba kolejek od 1 do n.")
    played = {(g["round"], g[role]) for g in games for role in ("home", "away")}
    rules = data.setdefault("home_forbidden", [])
    for t in range(1, count+1):
        team = next(a for a in teams if (t, a) not in played)
        rules.append(dict(id=f"bye{t}", team=team, rounds=[t]))
    measure(data, games)


if __name__ == "__main__":
    from solver import solve
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=146000)
    cli.add_argument("--count", type=int, default=48)
    cli.add_argument("--seconds", type=float, default=4)
    cli.add_argument("--teams", type=int, choices=(8, 9, 16, 17, 25), default=25)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--calendars", type=int, help="Połącz dozwolone daty z tylu rozkładów par")
    mode.add_argument("--width", type=int, help="Liczba dostępnych kolejek na parę")
    cli.add_argument("--resample", action="store_true",
                     help="Przy --calendars zachowaj liczbę dat każdej pary i losuj je niezależnie")
    cli.add_argument("--drop", type=int, default=0,
                     help="Przy --calendars usuń po jednej alternatywnej dacie dla tylu par")
    cli.add_argument("--max-width", type=int,
                     help="Losuj liczbę dostępnych kolejek od --width do --max-width")
    cli.add_argument("--roles", type=int, default=0,
                     help="Ile wymagań i ile zakazów gry u siebie dodać do sezonu")
    cli.add_argument("--bye-bans", type=int, default=0,
                     help="Zamknij stadion pauzującego klubu w tylu pierwszych kolejkach")
    cli.add_argument("--feed", action="store_true")
    cli.add_argument("--save-input", help="Zapisz samo wejście JSON dla --count 1")
    args = cli.parse_args()
    if not 0 <= args.bye_bans <= args.teams or (args.bye_bans and args.teams % 2 == 0):
        cli.error("--bye-bans wymaga ligi z pauzami i liczby od 0 do n")
    if args.save_input and args.count != 1:
        cli.error("--save-input wymaga --count 1")
    if args.teams % 2 == 0 and args.feed:
        cli.error("Ranking z --feed wymaga ligi K4 z pauzami.")
    if args.calendars is not None and not 1 <= args.calendars < args.teams:
        cli.error("--calendars musi być dodatnie i mniejsze od liczby klubów")
    if args.resample and not args.calendars:
        cli.error("--resample wymaga --calendars")
    if args.drop < 0 or (args.drop and not args.calendars):
        cli.error("--drop wymaga --calendars i nieujemnej liczby par")
    if args.width is not None and not 1 <= args.width < args.teams:
        cli.error("--width musi być dodatnie i mniejsze od liczby klubów")
    if args.max_width is not None and (args.width is None or not args.width <= args.max_width < args.teams):
        cli.error("--max-width wymaga --width i musi należeć do przedziału od --width do liczby klubów minus jeden")
    if not 0 <= args.roles <= args.teams*(args.teams-1)//2:
        cli.error("--roles musi mieścić się między zerem a liczbą meczów w rundzie")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        if args.calendars:
            try:
                data, games = calendar_union(args.teams, seed, args.calendars,
                                             roles=args.roles, drop=args.drop)
            except ValueError as exc:
                cli.error(f"Ziarno {seed}, {exc}")
            label = f"union_{args.calendars}"
            family = f"round_{label}"
            description = f"Terminy z {args.calendars} niezależnych rozkładów par."
            if args.drop:
                family += f"_drop_{args.drop}"
                description += f" Usunięto po jednym terminie dla {args.drop} par."
        else:
            width = args.width or 4 + (seed//2)%min(8, args.teams-4)
            data, games = restricted_dates(args.teams, seed, width, args.max_width, roles=args.roles)
            label = f"{width}-{args.max_width}" if args.max_width else str(width)
            family = "restricted_dates" if args.width is None else f"restricted_dates_{label}"
            description = f"Liczba dostępnych kolejek na parę w pierwszej rundzie wynosi {label}."
        if args.bye_bans:
            add_bye_bans(data, games, args.bye_bans)
            family += f"_bye_bans_{args.bye_bans}"
            description += f" Zamknięto stadiony podczas {args.bye_bans} pauz."
        if args.resample:
            data = resample_dates(data, games, seed + 1)
            label += "_resampled"
            family += "_resampled"
            description += " Wylosowano niezależne alternatywy z zachowaniem liczby dat każdej pary."
        if args.save_input:
            import json
            from pathlib import Path
            raw = json.dumps(data, ensure_ascii=False, indent=2)
            Path(args.save_input).write_text(raw + "\n", encoding="utf-8")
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
