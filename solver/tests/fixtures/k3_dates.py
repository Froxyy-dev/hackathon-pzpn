# SPDX-License-Identifier: MIT
"""K3 z niewieloma terminami na parę, transmisjami i wymaganiami stadionów."""

from random import Random

from .leagues import measure
from .restricted_dates import calendar_union


def restricted_k3(n, seed, calendars, roles=0, broadcasts=0):
    """Wybierz transmisje z poprawnego planu. Solver dostaje tylko reguły."""
    data, games = calendar_union(n, seed, calendars, roles=roles)
    data["scored"] = ["K3"]
    if broadcasts:
        chosen = Random(seed + 31).sample(games, broadcasts)
        data["tv_picks"] = [
            dict(id=f"v{i}", teams=[g["home"], g["away"]], round=g["round"], home=g["home"])
            for i, g in enumerate(chosen)
        ]
    measure(data, games)
    return data, games
