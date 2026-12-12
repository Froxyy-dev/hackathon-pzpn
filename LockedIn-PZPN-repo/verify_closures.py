# SPDX-License-Identifier: MIT
"""Wszystkie pojedyncze zamknięcia stadionów w dwóch ligach kołowych K23."""
from collections import Counter

from solver import repair_hosts
from stress import check_schedule
from verify_fresh import circle


def verify(n):
    teams = [str(i) for i in range(n)]
    previous = [g for g in circle(teams + [None] * (n % 2), 1)
                if g["home"] and g["away"]]
    costs = Counter()
    for match in previous:
        t, home, away = match["round"], match["home"], match["away"]
        if t <= 6:
            continue
        data = dict(teams=teams, legs=1, allow_byes=bool(n % 2), scored=["K23"],
                    mode="in_season", played_rounds=6, previous_schedule=previous,
                    home_forbidden=[dict(id="C", team=home, rounds=[t])], tv_picks=[],
                    new_tv_picks=[dict(id="TV", round=t, teams=[home, away], home=away)])
        result = repair_hosts(data)
        if not result:
            raise ValueError(f"Brak szybkiej naprawy dla {n} klubów i meczu {match}")
        check_schedule(data, result["matches"])
        cost = sum(game not in previous for game in result["matches"])
        if cost not in (1, 2):
            raise ValueError(f"Koszt {cost} dla {match}")
        costs[cost] += 1
    print(f"{n} klubów, {sum(costs.values())} prób, jedna zmiana {costs[1]}, dwie {costs[2]}")
    return costs


if __name__ == "__main__":
    if verify(16) != {1: 56, 2: 16} or verify(25) != {1: 228}:
        raise SystemExit("Rozkład liczby zmian nie zgadza się z oczekiwanym.")
