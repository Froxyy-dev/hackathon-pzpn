# SPDX-License-Identifier: MIT
"""Sprawdź pierwszy plan K3, gdy kilka klubów musi zacząć i skończyć w tej samej roli."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import generate, measure
from verify_optimal_roles import first_plan


def endpoint_case(n, seed, count, *, via_tv=False):
    """Zachowaj świadka i wymuś końce rundy u wybranych klubów."""
    data, games = generate("K3", n, seed)
    for field in ("home_forbidden", "forbidden_match", "home_required"):
        data.pop(field)
    rng = Random(seed + 92731)
    picks = rng.sample(games, n + 5*(seed % 3))
    first = {g["home"] for g in games if g["round"] == 1}
    last = {g["home"] for g in games if g["round"] == n-1}
    # W lidze parzystej równie wiele klubów zaczyna i kończy na wyjeździe.
    names = sorted(first & last)
    if len(names) < count:
        return None
    required = []
    if via_tv:
        # Zamiast nakładać wymagania stadionowe, ustal gospodarzy
        # transmisji tych klubów w pierwszej i ostatniej kolejce.
        required = [g for g in games if g["round"] in (1, n-1) and g["home"] in names[:count]]
        other = [g for g in picks if g not in required]
        picks = required + other[:len(picks)-len(required)]
        rng.shuffle(picks)
    else:
        data["home_required"] = [
            dict(id=f"p{i}", team=name, rounds=[1, n-1]) for i, name in enumerate(names[:count])
        ]
    data["tv_picks"] = []
    for i, g in enumerate(picks):
        pick = dict(id=f"t{i}", round=g["round"], teams=[g["home"], g["away"]])
        if g in required:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve

    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--size", type=int, choices=(16, 20, 24), default=24)
    cli.add_argument("--clubs", type=int, default=3)
    cli.add_argument("--start", type=int, default=319000)
    cli.add_argument("--count", type=int, default=24)
    cli.add_argument("--seconds", type=float, default=18.5)
    cli.add_argument("--via-tv", action="store_true",
                     help="Ustal role przez transmisje zamiast żądań stadionowych")
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    if not 2 <= args.clubs <= args.size//2 or args.count < 1 or args.seconds <= 0:
        cli.error("Wybierz 2 do n/2 klubów, dodatni czas i dodatnią liczbę prób.")
    failures = 0
    tested = 0
    for seed in range(args.start, args.start+args.count):
        case = endpoint_case(args.size, seed, args.clubs, via_tv=args.via_tv)
        if case is None:
            print(seed, "pominięto, zbyt mało zgodnych ról w planie generatora", flush=True)
            continue
        tested += 1
        data, games = case
        try:
            elapsed, cost = first_plan(solve, data, args.seconds)
            note = f"{elapsed} s, pierwszy plan {cost}"
            keep = cost > measure(data, games) or elapsed > args.seconds/2
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            family = "tv_endpoints" if args.via_tv else "same_endpoints"
            enqueue(data, games, f"{family}_{args.clubs}", seed,
                    f"{args.clubs} klubów zaczyna i kończy pierwszą rundę u siebie.", note)
    raise SystemExit(int(failures > 0 or not tested))
