# SPDX-License-Identifier: MIT
"""Naprawa K23, gdy oba stadiony starej pary są zamknięte poza terminami TV."""
from argparse import ArgumentParser
from random import Random

from verify_generalization import measure
from verify_partial_repair import partial_repair
from verify_repair_starts import trial


def closures(n, seed):
    rng = Random(seed + 2404)
    data, games = partial_repair(n, seed)
    away = {(g["away"], g["round"]) for g in games}
    both = [(g["home"], g["away"], g["round"]) for g in data["previous_schedule"]
            if g["round"] > 6 and all((g[k], g["round"]) in away for k in ("home", "away"))]
    if not both:
        raise ValueError(f"Brak dwóch wyjazdów dla starej pary, ziarno {seed}")
    rng.shuffle(both)
    a, b, t = both[0]
    old = {frozenset((g["home"], g["away"])): g["round"] for g in data["previous_schedule"]}
    # Żaden mecz TV nie ma trafić do tej kolejki ani z niej wyjść.
    data["new_tv_picks"] = [p for p in data["new_tv_picks"]
                            if p["round"] != t and old[frozenset(p["teams"])] != t]
    closed = {(a, t), (b, t)}
    for x, y, r in both[1:1+seed%5]:
        closed.update([(x, r), (y, r)])
    closed.update((r["team"], r["rounds"][0]) for r in data["home_forbidden"])
    data["home_forbidden"] = [dict(id=f"z{i}", team=x, rounds=[r])
                              for i, (x, r) in enumerate(sorted(closed))]
    assert data["new_tv_picks"]
    measure(data, games)
    return data, games


if __name__ == "__main__":
    from solver import solve
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=113000)
    cli.add_argument("--count", type=int, default=10)
    cli.add_argument("--seconds", type=float, default=4)
    cli.add_argument("--feed", action="store_true")
    args = cli.parse_args()
    failures = 0
    for seed in range(args.start, args.start+args.count):
        n = 16 if seed%3 == 0 else 25
        data, games = closures(n, seed)
        ref = measure(data, games)
        try:
            first, cost, last = trial(solve, data, args.seconds)
            note = f"{first} s, zmiany {cost} → {last}, konstrukcja {ref}"
            keep = first > args.seconds/2 or last > ref
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        print(seed, n, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            enqueue(data, games, "double_closure", seed,
                    "Zamknięcia stadionów obu rywali w pierwotnym terminie poza zmianami TV.", note)
    raise SystemExit(int(failures > 0))
