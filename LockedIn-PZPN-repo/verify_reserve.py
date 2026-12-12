# SPDX-License-Identifier: MIT
"""Przerwij optymalizację dat i sprawdź zachowanie zwalidowanego planu K23."""
from time import monotonic
from unittest.mock import patch

import solver
from solver import repairs
from stress import measure, repair_cycle


def verify(seed):
    data, witness = repair_cycle(seed, 25, 6)
    previous = {frozenset((g["home"], g["away"])): g["round"]
                for g in data["previous_schedule"]}
    picks = data["new_tv_picks"]
    affected = {p["round"] for p in picks} | {previous[frozenset(p["teams"])] for p in picks}
    engine = solver.engine

    def stop_after_first(*args, **kwargs):
        probe = engine(*args, **kwargs)
        probe.parameters.stop_after_first_solution = True
        return probe

    with patch.object(repairs, "engine", stop_after_first):
        lower, plan = solver.repair_dates(data, affected, monotonic()+2, allow_feasible=True)
    moved = sum(t != previous[frozenset((a, b))] for a, b, t in plan)
    if lower > min(moved, measure(data, witness)):
        raise RuntimeError("Granica przekracza koszt znanego rozwiązania")
    ready = solver.orient_plan(data, plan, monotonic()+1)
    if not ready or ready[0] < moved:
        raise RuntimeError("Brak spójnego planu z gospodarzami")

    def expired(*args, **kwargs):
        probe = engine(*args, **kwargs)
        probe.parameters.max_time_in_seconds = 0
        return probe

    # Odtwarzamy rzeczywiste wyniki obu małych modeli. Dalsze próby
    # CP-SAT mają zerowy budżet, więc nie mogą dać własnej odpowiedzi.
    answers = []
    with (patch.object(repairs, "repair_dates", return_value=(lower, plan)),
          patch.object(repairs, "orient_plan", return_value=ready),
          patch.object(repairs, "engine", expired)):
        result = solver.solve(data, 6, answers.append)
    if answers != [result] or measure(data, result["matches"]) != ready[0]:
        raise RuntimeError("Utracono plan po przekroczeniu czasu")
    return lower < moved


if __name__ == "__main__":
    gaps = sum(verify(seed) for seed in range(31000, 31005))
    if not gaps:
        raise RuntimeError("Nie sprawdzono przydziału powyżej granicy")
    print("Zachowano 5/5 planów. Koszt terminów powyżej granicy w", gaps, "próbach.")
