# SPDX-License-Identifier: MIT
"""Porównaj wybór gospodarzy w K23 z pełnym przeglądem przy ustalonych terminach."""
from itertools import product
from time import monotonic

from check import validate
from solver import orient_plan
from verify_fresh import circle


def exhaustive(data, dates):
    previous = data["previous_schedule"]
    frozen = [g for g in previous if g["round"] <= data["played_rounds"]]
    future = [g for g in previous if g["round"] > data["played_rounds"]]
    best = None
    for flags in product((False, True), repeat=len(future)):
        games = frozen.copy()
        for reverse, g in zip(flags, future):
            home, away = g["home"], g["away"]
            if reverse:
                home, away = away, home
            games.append(dict(round=dates[g["round"]], home=home, away=away))
        try:
            validate(data, games)
        except ValueError:
            continue
        cost = sum(g not in previous for g in games)
        if best is None or cost < best:
            best = cost
    return best


def verify(n):
    teams = list("ABCDE"[:n])
    previous = [g for g in circle(teams + [None] * (n % 2), 1)
                if g["home"] and g["away"]]
    last = max(g["round"] for g in previous)
    good = bad = 0
    for swap in (False, True):
        dates = {t: t for t in range(1, last + 1)}
        if swap:
            dates[2], dates[last] = dates[last], dates[2]
        plan = [(g["home"], g["away"], dates[g["round"]]) for g in previous]
        for a, b, t in plan:
            if t == 1:
                continue
            for host in (a, b):
                tv = dict(id="tv", teams=[a, b], round=t, home=host)
                base = dict(teams=teams, legs=1, allow_byes=bool(n % 2), mode="in_season",
                            played_rounds=1, previous_schedule=previous, new_tv_picks=[tv])
                for extra in ({}, dict(home_forbidden=[dict(id="f", team=host, rounds=[t])]),
                              dict(forbidden_match=[dict(id="ban", teams=[a, b], rounds=[t])]),
                              dict(home_required=[dict(id="h", team="A", rounds=[2])],
                                   security_groups=[dict(id="s", teams=["A", "B"], max_home=1)])):
                    data = dict(base, **extra)
                    best = exhaustive(data, dates)
                    answer = orient_plan(data, plan, monotonic() + 1)
                    if answer is None:
                        if best is not None:
                            raise AssertionError((n, tv, swap, extra, best))
                        bad += 1
                        continue
                    cost, result = answer
                    validate(data, result["matches"])
                    actual = sum(g not in previous for g in result["matches"])
                    assigned = {(frozenset((g["home"], g["away"])), g["round"])
                                for g in result["matches"]}
                    if (assigned != {(frozenset((i, j)), r) for i, j, r in plan}
                            or cost != best or cost != actual):
                        raise AssertionError((n, tv, swap, extra, cost, best, actual))
                    good += 1
    print(f"{n} klubów — {good} minimów, {bad} niewykonalnych układów terminów")


if __name__ == "__main__":
    for size in (4, 5):
        verify(size)
