# SPDX-License-Identifier: MIT
"""Sprawdź, czy ograniczenia K23 zachowują niezależny plan generatora."""
from argparse import ArgumentParser

from solver import excluded_roles, trade_limits
from verify_double_closure import closures
from verify_generalization import generate, measure


def verify(data, witness):
    measure(data, witness)
    old = {frozenset((g["home"], g["away"])): g["round"]
           for g in data["previous_schedule"]}
    n = len(data["teams"])
    future = range(data["played_rounds"]+1, n+n%2)
    blocked, _ = trade_limits(data, old, future)
    roles = excluded_roles(data)
    for game in witness:
        a, b, t = game["home"], game["away"], game["round"]
        if a in roles.get((t, True), ()) or b in roles.get((t, False), ()):
            raise ValueError(f"Wykluczenie poprawnej roli w meczu {game}")
        if t in blocked.get(frozenset((a, b)), ()):
            raise ValueError(f"Wykluczenie poprawnego terminu meczu {game}")
    return len(roles), len(blocked)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=168000)
    cli.add_argument("--count", type=int, default=120)
    args = cli.parse_args()
    for seed in range(args.start, args.start+args.count):
        n = 16 if seed % 4 < 2 else 25
        data, games = closures(n, seed) if seed % 2 == 0 else generate("K23", n, seed)
        print(seed, n, *verify(data, games), flush=True)
