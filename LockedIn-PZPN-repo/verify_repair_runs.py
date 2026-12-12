# SPDX-License-Identifier: MIT
"""Nowe transmisje, zamknięcia stadionów i dokładne koszty zmian w K23."""
from random import Random
from time import monotonic

from solver import cp, orient_plan, repair_dates, restrict_forced_runs
from stress import check_schedule, measure, repair_block


def broadcasts(seed, n, density):
    length = 6+seed%(14 if n == 25 else 4)
    data, games = repair_block(seed, n, length)
    rng = Random(seed+9600)
    dates = sorted({p["round"] for p in data["new_tv_picks"]})
    picks = []
    for t in dates:
        for m in rng.sample([g for g in games if g["round"] == t], density):
            picks.append(dict(id=f"n{len(picks)}", teams=[m["home"], m["away"]],
                              home=m["home"], round=t))
    data["new_tv_picks"] = picks
    changed = [m for m in games if m["round"] in dates]
    data["home_forbidden"] = [dict(id=f"z{i}", team=m["away"], rounds=[m["round"]])
                              for i, m in enumerate(rng.sample(changed, n))]
    check_schedule(data, games)
    return data, games, dates


def verify_witness(data, games, dates):
    # Podstawiamy znany poprawny przydział dat wprost do nierówności.
    model = cp.CpModel()
    meetings = {frozenset((g["home"], g["away"])): {g["round"]: 1}
                for g in games if g["round"] in dates}
    restrict_forced_runs(model, data, meetings, dates)
    probe = cp.CpSolver()
    probe.parameters.num_search_workers = 1
    assert probe.solve(model) == cp.OPTIMAL


if __name__ == "__main__":
    for seed in range(90000, 90050):
        for size in (16, 25):
            data, games, dates = broadcasts(seed, size, 3)
            verify_witness(data, games, dates)
    print("100 poprawnych przydziałów dat zachowanych")
    for seed in (90002, 91026, 91036):
        data, games, dates = broadcasts(seed, 25, 3 if seed == 90002 else 4)
        verify_witness(data, games, dates)
        result = repair_dates(data, set(dates), monotonic()+1, allow_feasible=True)
        assert result, seed
        lower, plan = result
        candidate = orient_plan(data, plan, monotonic()+1)
        assert candidate, seed
        cost, answer = candidate
        assert lower <= cost == measure(data, answer["matches"])
        print(seed, "dolna granica w oknie", lower, "zmiany", cost)
