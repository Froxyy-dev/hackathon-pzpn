# SPDX-License-Identifier: MIT
"""Nowe ligi K3 z różnym zagęszczeniem narzuconych ról i znanym terminarzem."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import generate, measure
from verify_repair_starts import trial


def forced_roles(n, seed, density):
    data, games = generate("K3", n, seed)
    rng = Random(seed + 81000)
    # Każda reguła ma świadka w konstrukcji generatora. Nie korzystamy
    # z wyszukiwania solvera ani z jego dolnych granic.
    for field, role in (("home_required", "home"), ("home_forbidden", "away")):
        selected = rng.sample(games, density*n)
        data[field] = [dict(id=f"{field}_{i}", team=g[role], rounds=[g["round"]])
                       for i, g in enumerate(selected)]
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=135000)
    cli.add_argument("--count", type=int, default=12)
    cli.add_argument("--seconds", type=float, default=8)
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    failures = 0
    for seed in range(args.start, args.start+args.count):
        n = (16, 20, 24)[(seed//6)%3]
        density = 1 + (seed//2)%4
        data, games = forced_roles(n, seed, density)
        ref = measure(data, games)
        try:
            first, value, last = trial(solve, data, args.seconds)
            note = f"{first} s, przerwy {value} → {last}, konstrukcja {ref}"
            keep = first > args.seconds/2 or last >= ref
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, n, density, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            enqueue(data, games, "forced_roles", seed,
                    f"Losowe skojarzenia i transmisje TV. Po {n*density} nakazów i zakazów gry u siebie.",
                    note)
    raise SystemExit(int(failures > 0))
