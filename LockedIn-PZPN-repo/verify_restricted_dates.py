# SPDX-License-Identifier: MIT
"""K4 z krótką listą dostępnych kolejek dla każdej pary klubów."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import matchings, measure, orient
from verify_repair_starts import trial


def restricted_dates(n, seed, width, max_width=None):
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
    rng.shuffle(rules)
    rng.shuffle(names)
    data = dict(schema_version="1.0", teams=names, legs=legs, allow_byes=True,
                scored=["K4"], forbidden_match=rules)
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=146000)
    cli.add_argument("--count", type=int, default=48)
    cli.add_argument("--seconds", type=float, default=4)
    cli.add_argument("--teams", type=int, choices=(9, 17, 25), default=25)
    cli.add_argument("--width", type=int, help="Liczba dostępnych kolejek na parę")
    cli.add_argument("--max-width", type=int,
                     help="Losuj liczbę dostępnych kolejek od --width do --max-width")
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    if args.width is not None and not 1 <= args.width < args.teams:
        cli.error("--width musi być dodatnie i mniejsze od liczby klubów")
    if args.max_width is not None and (args.width is None or not args.width <= args.max_width < args.teams):
        cli.error("--max-width wymaga --width i musi należeć do przedziału od --width do liczby klubów minus jeden")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        width = args.width or 4 + (seed//2)%min(8, args.teams-4)
        data, games = restricted_dates(args.teams, seed, width, args.max_width)
        label = f"{width}-{args.max_width}" if args.max_width else str(width)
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
            family = "restricted_dates" if args.width is None else f"restricted_dates_{label}"
            enqueue(data, games, family, seed,
                    f"Liczba dostępnych kolejek na parę w pierwszej rundzie wynosi {label}.", note)
    raise SystemExit(int(failures > 0))
