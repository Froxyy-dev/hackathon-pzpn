# SPDX-License-Identifier: MIT
"""Porównaj pierwszy i końcowy zapis K23 z niezależnym planem generatora."""
import argparse
import csv
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from time import monotonic

from verify_generalization import generate, measure


def trial(solve, data, seconds):
    start = monotonic()
    trace = []

    def record(answer):
        elapsed = monotonic()-start
        if answer.get("status") != "FEASIBLE":
            raise ValueError(answer.get("status"))
        cost = measure(data,answer["matches"])
        if trace and trace[-1][1] <= cost:
            raise ValueError("Ponowny zapis bez poprawy")
        trace.append((round(elapsed,4),cost))

    answer = solve(data,seconds,record)
    if not trace or measure(data,answer["matches"]) != trace[-1][1]:
        raise ValueError("Brak wyniku lub utrata pierwszego zapisu")
    return *trace[0],trace[-1][1]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--solver",type=Path,default=Path(__file__).with_name("solver.py"))
    cli.add_argument("--start",type=int,default=106000)
    cli.add_argument("--count",type=int,default=12)
    cli.add_argument("--size",type=int,choices=(16,25),default=25)
    cli.add_argument("--seconds",type=float,default=4)
    args = cli.parse_args()
    spec = spec_from_file_location("candidate",args.solver)
    candidate = module_from_spec(spec)
    spec.loader.exec_module(candidate)
    out = csv.writer(sys.stdout,lineterminator="\n")
    out.writerow(["seed","teams","budget","witness","first_s","first_changes","final_changes"])
    for seed in range(args.start,args.start+args.count):
        data,w = generate("K23",args.size,seed)
        out.writerow([seed,args.size,args.seconds,measure(data,w),*trial(candidate.solve,data,args.seconds)])
        sys.stdout.flush()
