# SPDX-License-Identifier: MIT
"""Przydział terminów w lidze parzystej z krótkimi listami dostępności."""
from itertools import combinations
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .matching_dp import matching_layers
from .matchings import supported_dates
from .model import HARD, SUCCESS, engine
from .orientation import orient_dates


def date_cover(rounds, pairs, banned, until):
    """Jedna flaga na dozwoloną datę meczu. Role wybieramy po pokryciu."""
    model = cp.CpModel()
    slots = [[[] for _ in range(rounds)] for _ in range(rounds+1)]
    games = []
    for (i, j), blocked in zip(pairs, banned):
        choices = []
        for t in range(rounds):
            if t not in blocked:
                plays = model.new_bool_var("")
                slots[i][t].append(plays)
                slots[j][t].append(plays)
                choices.append((t, plays))
        model.add_exactly_one(v for _, v in choices)
        games.append(choices)
    for row in slots:
        for slot in row:
            model.add_exactly_one(slot)

    if monotonic() >= until:
        return None
    probe = engine(until-monotonic())
    probe.parameters.cp_model_probing_level = 0
    probe.parameters.max_presolve_iterations = 1
    probe.parameters.use_sat_inprocessing = False
    probe.parameters.use_blocking_restart = False
    if probe.solve(model) not in SUCCESS:
        return None
    return [next(t for t, v in row if probe.value(v)) for row in games]


def even_schedule(data, end):
    """Spróbuj rozdzielić terminy i role. Pozostaw czas na pełny model."""
    names = data["teams"]
    n = len(names)
    if n % 2 or n > 16 or not data.get("forbidden_match"):
        return None
    if any(data.get(field) for field in HARD if field != "forbidden_match"):
        return None
    rounds = n-1
    blocked = {}
    for rule in data["forbidden_match"]:
        blocked.setdefault(frozenset(rule["teams"]), set()).update(
            (day-1) % rounds for day in rule["rounds"])
    pairs = list(combinations(range(n), 2))
    banned = [blocked.get(frozenset((names[i], names[j])), ()) for i, j in pairs]
    available = sum(rounds-len(row) for row in banned)
    now = monotonic()
    if available > 5 * len(pairs) or end-now < 0.3:
        return None

    # W lidze parzystej mamy tyle samo wierzchołków co w lidze
    # z jednym klubem mniej i fikcyjnym przeciwnikiem dla pauzy.
    until = now + min(16.0, 0.65 * (end-now))
    dates = None
    if available > 4 * len(pairs):
        dates = date_cover(rounds, pairs, banned, now + 0.5 * (until-now))
    if not dates:
        try:
            layers = matching_layers(rounds, pairs, banned, until)
        except TimeoutError:
            return None
        if not layers:
            return None
        dates = supported_dates(rounds, pairs, layers, until)
    if not dates or monotonic() >= until:
        return None
    plan = [dict(round=t+1, home=names[i], away=names[j])
            for (i, j), t in zip(pairs, dates)]
    games = orient_dates(data, plan, until)
    if games:
        try:
            validate(data, games)
        except ValueError:
            return None
    return games
