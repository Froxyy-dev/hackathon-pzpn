# SPDX-License-Identifier: MIT
"""Powtarzalny pomiar samego bounded_start dla K3. Bez poprawy i pełnego modelu."""
import argparse
import csv
import sys
from time import monotonic

from solver.k3 import K3Quality
from solver import Season
from stress import SIZES, dense_instance, measure, mixed_instance, split_instance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=SIZES["K3"], default=24)
    parser.add_argument("--seed", type=int, default=8100)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=2)
    parser.add_argument("--short", action="store_true")
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument("--split", action="store_true")
    variants.add_argument("--dense", action="store_true", help="Transmisje ustalają 40, 70, 90 lub 100 procent par")
    variants.add_argument("--dense-random", action="store_true",
                          help="Ustal od połowy do wszystkich par w transmisjach TV")
    args = parser.parse_args()
    if args.count < 1 or args.repeat < 1:
        parser.error("Liczba przypadków i powtórzeń musi być dodatnia.")
    generate = split_instance if args.split else mixed_instance
    if args.dense or args.dense_random:
        generate = dense_instance
    budget = 2.0 if args.short else 2.6
    writer = csv.writer(sys.stdout)
    writer.writerow(["generator", "size", "seed", "budget", "trial", "seconds",
                     "breaks", "witness", "same_as_first"])
    missing = 0
    for seed in range(args.seed, args.seed + args.count):
        options = {"random_density": True} if args.dense_random else {}
        data, witness = generate("K3", seed, args.size, **options)
        reference = measure(data, witness)
        for trial in range(1, args.repeat + 1):
            start = monotonic()
            quality = K3Quality(Season(data), lambda _: None)
            ok = quality.bounded_start(monotonic() + budget, args.short)
            elapsed = monotonic() - start
            if trial == 1:
                first = quality.matches
            if not ok:
                missing += 1
            cost = measure(data, quality.matches) if ok else None
            floor = quality.minimum + quality.minimum_slack()
            if floor > reference or (ok and floor > cost):
                raise ValueError(f"Zawyżona dolna granica dla ziarna {seed}")
            same = quality.matches == first if ok and first is not None else None
            writer.writerow([generate.__name__, args.size, seed, budget, trial,
                             round(elapsed, 3), cost, reference, same])
            sys.stdout.flush()
    if missing:
        sys.exit(f"Bez wyniku z bounded_start w {missing} próbach. Pełny solver ma dodatkowe ścieżki.")


if __name__ == "__main__":
    main()
