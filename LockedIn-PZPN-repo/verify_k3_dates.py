# SPDX-License-Identifier: MIT
"""K3 z niewieloma terminami na parę, transmisjami i wymaganiami stadionów."""
from argparse import ArgumentParser
from random import Random

from verify_optimal_roles import first_plan
from verify_repair_starts import trial
from verify_restricted_dates import calendar_union, measure


def restricted_k3(n, seed, calendars, roles=0, broadcasts=0):
    """Wybierz transmisje z poprawnego planu. Solver dostaje tylko reguły."""
    data, games = calendar_union(n, seed, calendars, roles=roles)
    data["scored"] = ["K3"]
    if broadcasts:
        chosen = Random(seed+31).sample(games, broadcasts)
        data["tv_picks"] = [
            dict(id=f"v{i}", teams=[g["home"], g["away"]], round=g["round"], home=g["home"])
            for i, g in enumerate(chosen)
        ]
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve

    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--teams", type=int, choices=(16, 20, 24), default=24)
    cli.add_argument("--calendars", type=int, default=4)
    cli.add_argument("--roles", type=int, default=12)
    cli.add_argument("--tv", type=int, default=12)
    cli.add_argument("--start", type=int, default=336000)
    cli.add_argument("--count", type=int, default=16)
    cli.add_argument("--seconds", type=float, default=18.5)
    cli.add_argument("--first-only", action="store_true")
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    if not 1 <= args.calendars < args.teams:
        cli.error("Wymagana liczba rozkładów od 1 do n-1.")
    if min(args.roles, args.tv) < 0 or max(args.roles, args.tv) > args.teams*(args.teams-1)//2:
        cli.error("Liczba transmisji i wymagań nie może przekraczać liczby meczów rundy.")
    if args.count < 1 or args.seconds <= 0:
        cli.error("Podaj dodatnią liczbę testów i limit czasu.")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        data, games = restricted_k3(args.teams, seed, args.calendars, args.roles, args.tv)
        reference = measure(data, games)
        try:
            if args.first_only:
                elapsed, cost = first_plan(solve, data, args.seconds)
                note = f"{elapsed} s, pierwszy plan {cost}"
            else:
                elapsed, initial, cost = trial(solve, data, args.seconds)
                note = f"{elapsed} s, przerwy {initial} → {cost}"
            keep = cost > reference or elapsed > args.seconds/2
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, note, "plan generatora", reference, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            family = f"dates_{args.calendars}_roles_{args.roles}_tv_{args.tv}"
            enqueue(data, games, family, seed,
                    f"Daty z {args.calendars} rozkładów, po {args.roles} wymogów i zakazów "
                    f"gry u siebie oraz {args.tv} transmisji.", note)
    raise SystemExit(int(failures > 0))
