# SPDX-License-Identifier: MIT
"""K4 z krótką listą dostępnych kolejek dla każdej pary klubów."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import matchings, measure, orient
from verify_repair_starts import trial


def restricted_dates(n, seed, width):
    rng = Random(seed)
    names = [f"Klub {i}" for i in range(n)]
    plan = matchings(n, rng)
    legs = 1 + seed % 2
    games = orient(plan, names, legs, rng)
    rules = []
    for i, (t, a, b) in enumerate(plan):
        other = [r for r in range(1, n+1) if r != t]
        forbidden = sorted(rng.sample(other, n-width))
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
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    if args.width is not None and not 1 <= args.width < args.teams:
        cli.error("--width musi być dodatnie i mniejsze od liczby klubów")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        width = args.width or 4 + (seed//2)%min(8, args.teams-4)
        data, games = restricted_dates(args.teams, seed, width)
        try:
            first, _, _ = trial(solve, data, args.seconds)
            note = f"{first} s"
            keep = first > args.seconds/2
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, width, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            family = "restricted_dates" if args.width is None else f"restricted_dates_{width}"
            enqueue(data, games, family, seed,
                    f"Każda para może grać w jednej z {width} kolejek pierwszej rundy.", note)
    raise SystemExit(int(failures > 0))
