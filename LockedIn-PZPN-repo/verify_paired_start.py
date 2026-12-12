# SPDX-License-Identifier: MIT
"""Zmierz samą próbę K3 z naprzemiennymi rolami, bez późniejszego poprawiania."""
from argparse import ArgumentParser
import csv
import sys
from time import monotonic

from solver import Quality, Season
from verify_optimal_roles import measure, optimal


def check(seed, n, legs, broadcasts, reverse):
    data, games = optimal(n, seed, legs, broadcasts, reverse=reverse)
    target = measure(data, games)
    answers = []
    quality = Quality(Season(data), answers.append)
    start = monotonic()
    success = quality.paired_start(start+1.45)
    elapsed = round(monotonic()-start, 4)
    if len(answers) != int(success):
        raise AssertionError((seed, success, len(answers)))
    if not success:
        return elapsed, None, target
    cost = measure(data, answers[0]["matches"])
    # Co najwyżej jedna przerwa na klub i po jednej dodatkowej na n//4 klubów.
    # Dla dwóch rund 0, 1 i 2 przerwy jesienią kosztują odpowiednio 0, 3 i 4.
    upper = (3 if legs == 2 else 1)*n + n//4
    if not target <= cost <= upper:
        raise AssertionError((seed, target, cost, upper))
    return elapsed, cost, target


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=125000)
    cli.add_argument("--count", type=int, default=60)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["seed", "n", "legs", "tv", "reverse", "seconds", "breaks", "optimum"])
    for seed in range(args.start, args.start+args.count):
        n = (24, 20, 16)[(seed//4)%3]
        legs = 1+seed//2%2
        broadcasts = n*(1+seed%2)
        case = seed, n, legs, broadcasts, args.reverse
        out.writerow([*case, *check(*case)])
        sys.stdout.flush()
