# SPDX-License-Identifier: MIT
"""Sprawdź pierwszy plan K3, gdy kilka klubów musi zacząć i skończyć w tej samej roli."""

from random import Random

from .leagues import generate, measure


def endpoint_case(n, seed, count, *, via_tv=False):
    """Zachowaj świadka i wymuś końce rundy u wybranych klubów."""
    data, games = generate("K3", n, seed)
    for field in ("home_forbidden", "forbidden_match", "home_required"):
        data.pop(field)
    rng = Random(seed + 92731)
    picks = rng.sample(games, n + 5 * (seed % 3))
    first = {g["home"] for g in games if g["round"] == 1}
    last = {g["home"] for g in games if g["round"] == n - 1}
    # W lidze parzystej równie wiele klubów zaczyna i kończy na wyjeździe.
    names = sorted(first & last)
    if len(names) < count:
        return None
    required = []
    if via_tv:
        # Zamiast nakładać wymagania stadionowe, ustal gospodarzy
        # transmisji tych klubów w pierwszej i ostatniej kolejce.
        required = [g for g in games if g["round"] in (1, n - 1) and g["home"] in names[:count]]
        other = [g for g in picks if g not in required]
        picks = required + other[: len(picks) - len(required)]
        rng.shuffle(picks)
    else:
        data["home_required"] = [
            dict(id=f"p{i}", team=name, rounds=[1, n - 1]) for i, name in enumerate(names[:count])
        ]
    data["tv_picks"] = []
    for i, g in enumerate(picks):
        pick = dict(id=f"t{i}", round=g["round"], teams=[g["home"], g["away"]])
        if g in required:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    measure(data, games)
    return data, games
