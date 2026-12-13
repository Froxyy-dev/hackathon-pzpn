# SPDX-License-Identifier: MIT
"""Dobór gospodarzy i gości po ustaleniu dat meczów."""

from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .model import SUCCESS, engine


def limit_runs(model, row, limit):
    for start in range(len(row) - limit):
        block = row[start : start + limit + 1]
        if all(v is not None for v in block):  # pauza przerywa serię
            model.add_bool_or(block)
            model.add_bool_or(~v for v in block)


def role_rules(model, data, roles):
    """Reguły dotyczące gospodarza przy znanym układzie par i pauz."""
    total = len(next(iter(roles.values())))

    def home(team, t):
        role = roles[team][t - 1]
        return 0 if role is None else role

    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        if pick.get("home") is not None:
            model.add(home(pick["home"], pick["round"]) == 1)
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for t in rule["rounds"]:
                model.add(home(rule["team"], t) == int(field == "home_required"))
    for field in ("security_pairs", "security_groups"):
        for rule in data.get(field, []):
            for t in range(1, total + 1):
                model.add(sum(home(a, t) for a in rule["teams"]) <= rule.get("max_home", 1))


def orient_dates(data, games, until, *, minimize_breaks=False):
    """Przy stałych datach dobierz role. Cel liczby przerw stosujemy tylko w parzystej lidze."""
    teams = data["teams"]
    r = len(teams) - 1 + len(teams) % 2
    legs = data.get("legs", 1)
    model = cp.CpModel()
    roles = {a: [None] * r for a in teams}
    fixtures = []
    for game in games:
        t = game["round"] - 1
        if t >= r:
            continue
        a, b = game["home"], game["away"]
        keep = model.new_bool_var("")
        roles[a][t], roles[b][t] = keep, ~keep
        fixtures.append((t, a, b, keep))
    costs = []
    for row in roles.values():
        if legs == 2:
            row.extend([~v if v is not None else None for v in row])
        limit_runs(model, row, data.get("max_streak", 3))
        if not minimize_breaks:
            continue
        # Przerwa jesienią powtarza się w rewanżach. Styk liczymy raz.
        for t in range(1, r + legs - 1):
            cost = model.new_bool_var("")
            model.add(row[t - 1] != row[t]).only_enforce_if(~cost)
            costs.append(cost * (legs if t < r else 1))
    role_rules(model, data, roles)
    if minimize_breaks:
        model.minimize(sum(costs))
    probe = engine(until - monotonic())
    probe.parameters.cp_model_probing_level = 0
    if minimize_breaks:
        probe.parameters.linearization_level = 2
    if probe.solve(model) not in SUCCESS:
        return None
    result = []
    for t, a, b, keep in fixtures:
        if not probe.value(keep):
            a, b = b, a
        result.append(dict(round=t + 1, home=a, away=b))
    if legs == 2:
        result += [dict(round=g["round"] + r, home=g["away"], away=g["home"]) for g in result]
    return result


def orient_plan(data, plan, until, *, max_seconds=0.06, optimal_only=False):
    """Ustal gospodarzy dla znanych terminów. Jedna zmienna na parę."""
    model = cp.CpModel()
    assigned = {frozenset((a, b)): t for a, b, t in plan if b is not None}
    n = len(data["teams"])
    roles = {a: [None] * (n - 1 + n % 2) for a in data["teams"]}
    fixtures, flips = [], []
    moved = 0
    for old in data["previous_schedule"]:
        a, b = old["home"], old["away"]
        t = assigned.get(frozenset((a, b)), old["round"])
        keep = model.new_bool_var("")
        roles[a][t - 1], roles[b][t - 1] = keep, ~keep
        fixtures.append((t, a, b, keep))
        if old["round"] <= data["played_rounds"]:
            model.add(keep == 1)
        elif t == old["round"]:
            flips.append(~keep)
        else:
            # Przeniesiona para kosztuje jeden niezależnie od gospodarza.
            moved += 1

    for row in roles.values():
        limit_runs(model, row, data.get("max_streak", 3))
    role_rules(model, data, roles)

    flip_count = sum(flips)
    model.minimize(flip_count)
    probe = engine(min(max_seconds, until - monotonic()))
    # Przy znanych parach krótki budżet ma wystarczyć na wyszukanie ról.
    # Ogranicz wstępne upraszczanie i próby wartości zmiennych.
    probe.parameters.cp_model_probing_level = 0
    probe.parameters.max_presolve_iterations = 1
    probe.parameters.optimize_with_core = True
    status = probe.solve(model)
    if status not in SUCCESS or (optimal_only and status != cp.OPTIMAL):
        return None
    games = []
    for t, a, b, keep in fixtures:
        if not probe.value(keep):
            a, b = b, a
        games.append(dict(round=t, home=a, away=b))
    games.sort(key=lambda g: g["round"])
    # Model ról nie koduje ponownie np. odstępów ani terminów transmisji.
    # Błąd kandydata odrzuca ten układ, nie przesądza o całej lidze.
    try:
        metrics = validate(data, games)
    except ValueError:
        return None
    # objective_value jest float i może zwrócić np. 1.9999999999999996.
    cost = moved + probe.value(flip_count)
    return cost, dict(
        status="FEASIBLE", matches=games, penalties={"breaks": metrics["breaks"]}, conflict=[]
    )
