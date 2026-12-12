# SPDX-License-Identifier: MIT
"""Zmierz samą próbę K3 z naprzemiennymi rolami, bez późniejszego poprawiania."""
from argparse import ArgumentParser
import csv
import sys
from time import monotonic

from solver.k3 import K3Quality
from solver import Season
from verify_optimal_roles import measure, optimal


def check(seed, n, legs, broadcasts, reverse):
    data, games = optimal(n, seed, legs, broadcasts, reverse=reverse)
    target = measure(data, games)
    answers = []
    quality = K3Quality(Season(data), answers.append)
    start = monotonic()
    attempts = [("minimum", 0, 1.45), ("quarter", n//4, 1.45), ("half", n//2, 1.25)]
    for name, flexible, budget in attempts:
        success = quality.paired_start(monotonic()+budget, flexible_clubs=flexible)
        if success or not quality.prepared:
            break
    elapsed = round(monotonic()-start, 4)
    if len(answers) != int(success):
        raise AssertionError((seed, success, len(answers)))
    if not success:
        return elapsed, None, target, "miss"
    cost = measure(data, answers[0]["matches"])
    # W lustrze druga przerwa jesienią podnosi łączny koszt z 3 do 4.
    upper = target if not flexible else (3 if legs == 2 else 1)*n + flexible
    if not target <= cost <= upper:
        raise AssertionError((seed, target, cost, upper))
    return elapsed, cost, target, name


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=125000)
    cli.add_argument("--count", type=int, default=60)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["seed", "n", "legs", "tv", "reverse", "seconds", "breaks", "optimum", "attempt"])
    for seed in range(args.start, args.start+args.count):
        n = (24, 20, 16)[(seed//4)%3]
        legs = 1+seed//2%2
        broadcasts = n*(1+seed%2)
        case = seed, n, legs, broadcasts, args.reverse
        out.writerow([*case, *check(*case)])
        sys.stdout.flush()
