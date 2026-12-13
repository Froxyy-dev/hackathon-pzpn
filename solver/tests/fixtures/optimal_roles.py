# SPDX-License-Identifier: MIT
"""K3 z osiągalną dolną granicą przerw. CP-SAT losuje układ par przy stałych rolach."""

from itertools import combinations
from random import Random

from ortools.sat.python import cp_model as cp

from .leagues import circle, measure


def optimal(n, seed, legs, broadcasts, *, reverse=False):
    rng = Random(seed)
    teams = [f"Klub {i}" for i in rng.sample(range(10000), n)]
    # Koło daje jedynie role. Pary wyznacza osobny problem pokrycia dokładnego.
    home = {(g["home"], g["round"]) for g in circle(teams, 1)}
    model = cp.CpModel()
    slots = {(a, t): [] for a in teams for t in range(1, n)}
    options = []
    pairs = list(combinations(teams, 2))
    rng.shuffle(pairs)
    for a, b in pairs:
        dates = []
        for t in range(1, n):
            if ((a, t) in home) == ((b, t) in home):
                continue
            var = model.new_bool_var("")
            slots[a, t].append(var)
            slots[b, t].append(var)
            dates.append(var)
            options.append((var, t, a, b) if (a, t) in home else (var, t, b, a))
        model.add_exactly_one(dates)
    for choices in slots.values():
        model.add_exactly_one(choices)
    probe = cp.CpSolver()
    probe.parameters.num_search_workers = 1
    probe.parameters.random_seed = seed
    probe.parameters.max_time_in_seconds = 15
    probe.parameters.linearization_level = 0
    probe.parameters.cp_model_probing_level = 0
    status = probe.solve(model)
    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        raise RuntimeError((n, seed, probe.status_name(status)))
    games = [dict(round=t, home=a, away=b) for var, t, a, b in options if probe.value(var)]
    if legs == 2:
        games += [dict(round=g["round"] + n - 1, home=g["away"], away=g["home"]) for g in games]
    rng.shuffle(teams)
    data = dict(schema_version="1.0", teams=teams, legs=legs, scored=["K3"], tv_picks=[])
    for i, g in enumerate(rng.sample(games, broadcasts)):
        pick = dict(id=f"t{i}", teams=[g["home"], g["away"]], round=g["round"])
        rng.shuffle(pick["teams"])
        if rng.random() < 0.5:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    if reverse:
        # Zmiana kierunku całego sezonu zachowuje lustro i liczbę przerw.
        # Sprawdza też terminarze z pojedynczą kolejką na początku.
        for item in games + data["tv_picks"]:
            item["round"] = legs * (n - 1) + 1 - item["round"]
    # Tylko dwa kluby mogą grać idealnie naprzemiennie. W lustrze zespół
    # z jedną przerwą jesienią ma również przerwę na styku obu rund.
    assert measure(data, games) == (n - 2) * (3 if legs == 2 else 1)
    return data, games


def first_plan(solve, data, seconds):
    """Przerwij po pierwszym zapisie, zachowując budżet pełnego uruchomienia."""
    from time import monotonic

    class Published(Exception):
        pass

    def stop(answer):
        if answer.get("status") != "FEASIBLE":
            raise ValueError(answer.get("status"))
        raise Published(monotonic() - start, answer)

    start = monotonic()
    try:
        solve(data, seconds, stop)
    except Published as saved:
        elapsed, answer = saved.args
        return round(elapsed, 4), measure(data, answer["matches"])
    raise ValueError("Brak pierwszego zapisu")
