# SPDX-License-Identifier: MIT
"""K23. Naprawa przyszłych kolejek z zachowaniem rozegranych meczów."""
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .model import Season, engine
from .orientation import orient_plan
from .trades import repair_options, trade_limits


def repair_hosts(data):
    """Przy stałych terminach szukaj naprawy z dowodem minimalności."""
    picks = data.get("tv_picks", []) + data.get("new_tv_picks", [])
    dates = {frozenset((g["home"], g["away"])): g["round"]
             for g in data["previous_schedule"]}
    if any(dates.get(frozenset(p["teams"])) != p["round"] for p in picks):
        return None
    required = {(pick["round"], pick["home"]) for pick in picks
                if pick.get("home") is not None}
    required.update((r, rule["team"]) for rule in data.get("home_required", [])
                    for r in rule["rounds"])
    blocked = {(r, rule["team"]) for rule in data.get("home_forbidden", [])
               for r in rule["rounds"]}
    games = []
    for game in data["previous_schedule"]:
        r, home, away = game["round"], game["home"], game["away"]
        if (r, home) in blocked or (r, away) in required:
            home, away = away, home
        games.append(dict(round=r, home=home, away=away))
    # Każdy odwrócony mecz musiał zmienić termin lub gospodarza.
    # Jeśli taki zestaw wystarcza, liczba zmian jest optymalna.
    try:
        metrics = validate(data, games)
    except ValueError:
        # Gdy trzeba zmienić dokładnie jedną wskazaną parę, jedyną
        # naprawą o koszcie 1 jest jej odwrócenie (kolejki są pełne).
        # Jeśli to zawiodło, każda poprawna naprawa za 2 jest optymalna.
        forced = [g for g, old in zip(games, data["previous_schedule"])
                  if g["home"] != old["home"]]
        if len(forced) != 1 or forced[0]["round"] <= data["played_rounds"]:
            return None
        target = forced[0]
        clubs = {target["home"], target["away"]}
        # Dodatkowa zamiana blisko wymuszonej może przerwać serię H6.
        for game in games:
            distance = abs(game["round"] - target["round"])
            if not 0 < distance <= data.get("max_streak", 3):
                continue
            if game["round"] <= data["played_rounds"] or clubs.isdisjoint((game["home"], game["away"])):
                continue
            game["home"], game["away"] = game["away"], game["home"]
            try:
                metrics = validate(data, games)
                break
            except ValueError:
                game["home"], game["away"] = game["away"], game["home"]
        else:
            return None
    games.sort(key=lambda game: game["round"])
    return dict(status="FEASIBLE", matches=games,
                penalties={"breaks": metrics["breaks"]}, conflict=[])


def restrict_forced_runs(model, data, meetings, rounds):
    """Odrzuć daty wymuszające zbyt długą serię już przed wyborem gospodarzy."""
    # W meczu klubu z zamkniętym stadionem gospodarzem musi być rywal.
    # W razie pauzy żadna z dwóch ról nie występuje.
    mandatory = {}
    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        if pick.get("home") is not None:
            for a in pick["teams"]:
                mandatory[a, pick["round"]] = a == pick["home"]
    closed = {(rule["team"], t) for rule in data.get("home_forbidden", [])
              for t in rule["rounds"] if t in rounds}
    if not closed:
        return
    for g in data["previous_schedule"]:
        if g["round"] <= data["played_rounds"]:
            mandatory[g["home"], g["round"]] = True
            mandatory[g["away"], g["round"]] = False
    for rule in data.get("home_required", []):
        for t in rule["rounds"]:
            mandatory[rule["team"], t] = True
    conditional = {}
    for pair, row in meetings.items():
        a, b = pair
        for t, var in row.items():
            for x, y in ((a, b), (b, a)):
                if (x, t) in closed:
                    conditional.setdefault((x, t, False), []).append(var)
                    conditional.setdefault((y, t, True), []).append(var)

    # Każda lista dla jednego klubu i jednej kolejki zawiera
    # wykluczające się spotkania. Jej suma jest zatem zerem albo jedynką.
    limit = data.get("max_streak", 3)
    total = len(data["teams"])-1+len(data["teams"])%2
    for a in data["teams"]:
        for home in (False, True):
            for start in range(1, total-limit+1):
                forced = 0
                literals = []
                for t in range(start, start+limit+1):
                    if (a, t) in mandatory:
                        if mandatory[a, t] != home:
                            break
                        forced += 1
                    elif (a, t, home) in conditional:
                        literals.extend(conditional[a, t, home])
                    else:
                        break
                else:
                    model.add(sum(literals) <= limit-forced)


def repair_dates(data, affected, until, *, allow_feasible=False, ceiling=None, count_changes=False):
    """Zwróć dolną granicę i pełny przydział dat, jeszcze bez wyboru gospodarzy."""
    rounds = sorted(affected)
    previous = {frozenset((g["home"], g["away"])): g["round"]
                for g in data["previous_schedule"]}
    forbidden, gaps = trade_limits(data, previous, rounds)
    # Pary poza oknem zachowują daty. Konflikt dwóch takich terminów
    # wyklucza tylko tę próbę naprawy.
    for rule in data.get("separated_matches", []):
        a, b = [previous[frozenset(pair)] for pair in rule["matches"]]
        if a not in affected and b not in affected and abs(a-b) < rule["min_gap"]:
            return None
    if any(t not in affected and t in forbidden.get(pair, ()) for pair, t in previous.items()):
        return None
    model = cp.CpModel()
    slots = {(team, t): [] for team in data["teams"] for t in rounds}
    meetings, costs = {}, []
    forced = 0
    closed = {(rule["team"], t) for rule in data.get("home_forbidden", [])
              for t in rule["rounds"]}
    required = {(rule["team"], t) for rule in data.get("home_required", [])
                for t in rule["rounds"]}
    for g in data["previous_schedule"]:
        a, b, old = g["home"], g["away"], g["round"]
        if old not in affected:
            continue
        pair = frozenset((a, b))
        row = meetings[pair] = {}
        for t in rounds:
            var = row[t] = model.new_bool_var("")
            slots[a, t].append(var)
            slots[b, t].append(var)
            if t in forbidden.get(pair, ()):
                model.add(var == 0)
        model.add_exactly_one(row.values())
        # Gdy pierwotna rola jest zabroniona, koszt zmiany tej pary
        # wynosi 1 niezależnie od terminu. Przesunięcie nic nie dopłaca.
        if count_changes and ((a, old) in closed or (b, old) in required):
            forced += 1
        else:
            costs.append(~row[old])

    # Pauzę w oknie może dostać jedynie zespół, który już w nim pauzował.
    byes = {t: [] for t in rounds}
    for team in data["teams"]:
        needs_bye = len(slots[team, rounds[0]]) < len(rounds)
        for t in rounds:
            choices = slots[team, t]
            if needs_bye and t not in forbidden.get(frozenset((team, None)), ()):
                bye = model.new_bool_var("")
                choices.append(bye)
                byes[t].append(bye)
            model.add_exactly_one(choices)
    if len(data["teams"]) % 2:
        for choices in byes.values():
            model.add_exactly_one(choices)

    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        pair = frozenset(pick["teams"])
        if pair in meetings:
            if pick["round"] not in affected:
                return None
            model.add(meetings[pair][pick["round"]] == 1)
        elif previous[pair] != pick["round"]:
            return None
    for a, b, gap in gaps:
        for t in rounds:
            for u in rounds:
                if abs(t-u) < gap:
                    model.add_bool_or([~meetings[a][t], ~meetings[b][u]])
    if allow_feasible and len(rounds) >= 10:
        restrict_forced_runs(model, data, meetings, rounds)
    cost = forced + sum(costs)
    if ceiling is not None:
        model.add(cost < ceiling)
    model.minimize(cost)
    remaining = until-monotonic()
    # Przy wielu możliwych terminach utrzymywanie starej daty po
    # kolei może ugrzęznąć. Zostaw część tego samego budżetu na
    # niezależny dobór kolejności decyzji przez CP-SAT.
    retry = (allow_feasible and len(rounds) >= 10 and remaining >= 0.5
             and len(data.get("new_tv_picks", [])) < 2*len(rounds))
    probe = engine(remaining * (0.53 if retry else 1))
    if allow_feasible and len(rounds) >= 10:
        # Duży model liniowy może nie zdążyć znaleźć przydziału. Najpierw
        # próbuj zachować kolejne pierwotne daty, potem rozstrzygaj nowe.
        if costs:
            model.add_decision_strategy(costs, cp.CHOOSE_FIRST, cp.SELECT_MIN_VALUE)
        probe.parameters.search_branching = cp.FIXED_SEARCH
    elif allow_feasible:
        # Przy mniejszych oknach relaksacja liniowa dobrze prowadzi
        # wyszukiwanie nawet przed dowodem optimum.
        probe.parameters.linearization_level = 2
    else:
        probe.parameters.optimize_with_core = True
    probe.parameters.cp_model_probing_level = 0
    status = probe.solve(model)
    if retry and status == cp.UNKNOWN and until-monotonic() > 0.05:
        probe = engine(until-monotonic())
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        status = probe.solve(model)
    if status != cp.OPTIMAL and not (allow_feasible and status == cp.FEASIBLE):
        return None
    plan = [(a, b, t) for (a, b), row in meetings.items() for t, var in row.items()
            if probe.value(var)]
    # Koszt znalezionego przydziału przy FEASIBLE może być wyższy od
    # granicy. Tylko porównanie z granicą pozwala pominąć lokalny model.
    return round(probe.best_objective_bound), plan


def remap_rounds(data, until):
    """Przenieś całe kolejki, jeśli narzucone daty tworzą częściową permutację."""
    old = {frozenset((g["home"], g["away"])):g["round"] for g in data["previous_schedule"]}
    dates = {}
    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        source = old[frozenset(pick["teams"])]
        target = pick["round"]
        if source != target and min(source, target) <= data["played_rounds"]:
            return None
        if dates.setdefault(source, target) != target:
            return None
    if len(set(dates.values())) != len(dates):
        return None
    # Domknij każdą otwartą ścieżkę w cykl. Pozostałe kolejki
    # zostają na swoich miejscach, łącznie z pauzami i historią.
    for start in sorted(set(dates) - set(dates.values())):
        end = dates[start]
        while end in dates:
            end = dates[end]
        dates[end] = start
    plan = [(g["home"], g["away"], dates[g["round"]]) for g in data["previous_schedule"]
            if dates.get(g["round"], g["round"]) != g["round"]]
    if plan and monotonic() < until:
        return orient_plan(data, plan, until, max_seconds=0.18)
    return None


def repair_rounds(data):
    """Zbierz terminy TV oraz kolejki, w których stare pary są niedozwolone."""
    previous = {frozenset((g["home"], g["away"])): g["round"]
                for g in data["previous_schedule"]}
    picks = data.get("new_tv_picks", [])
    affected = {pick["round"] for pick in picks}
    affected.update(previous[frozenset(pick["teams"])] for pick in picks)
    # Zamknięcie obu stadionów wyklucza nawet odwrócenie gospodarza.
    # Takiej kolejki nie można zamrozić w lokalnym modelu naprawy.
    future = sorted({t for t in previous.values() if t > data["played_rounds"]})
    forbidden, _ = trade_limits(data, previous, future)
    affected.update(t for pair, t in previous.items()
                    if t > data["played_rounds"] and t in forbidden.get(pair, ()))
    return affected


def repair(data, end, publish):
    """K23. Zamroź historię i maksymalizuj liczbę zachowanych spotkań."""
    updated = dict(data, tv_picks=data.get("tv_picks", []) + data.get("new_tv_picks", []))
    direct = repair_hosts(data)
    if direct:
        publish(direct)
        return
    picks = data.get("new_tv_picks", [])
    affected = repair_rounds(data)
    # Przed budową pełnego modelu spróbuj osobno ustalić daty i gospodarzy.
    options = sorted({g["round"] for g in data["previous_schedule"]
                      if g["round"] > data["played_rounds"] and g["round"] not in affected})
    early = None
    remaining = end - monotonic()
    exact_window = False
    if remaining > 2 and len(affected) >= 4 and min(affected) > data["played_rounds"]:
        large = len(affected) > 6 or (len(affected) == 6 and len(data["teams"]) >= 20)
        budget = min(1.05, 0.18*remaining) if len(affected) > 6 else min(0.35, 0.06*remaining)
        dates = repair_dates(data, affected, monotonic() + budget,
                             allow_feasible=large, count_changes=large)
        if dates:
            lower, plan = dates
            candidate = orient_plan(data, plan, min(end, monotonic()+0.17), max_seconds=0.15)
            # Zapisz poprawną naprawę przed budową pełnego modelu.
            # Tylko osiągnięcie granicy pozwala pominąć lokalny etap.
            if candidate:
                early = candidate
                exact_window = candidate[0] == lower
                publish(candidate[1])
    elif remaining > 1.4 and options:
        options, plans = repair_options(updated, affected, options,
                                        monotonic() + min(0.12, remaining * 0.05))
        until = monotonic() + min(0.16, remaining * 0.08)
        for lower, _, plan in plans:
            if monotonic() >= until or (early and lower >= early[0]):
                break
            candidate = orient_plan(data, plan, until)
            if candidate and (not early or candidate[0] < early[0]):
                early = candidate
        # Pierwszy przydział dat może wymagać drogich zamian gospodarzy.
        # Publikujemy po sprawdzeniu konkurencyjnych układów w limicie.
        if early:
            publish(early[1])

    if not early and len(affected) >= 4 and end-monotonic() > 0.1:
        early = remap_rounds(data, min(end, monotonic()+0.24))
        if early:
            publish(early[1])

    season = Season(updated)
    model = season.model
    for gate in season.gates.values():
        model.add(gate == 1)
    changes = []
    outside = []
    selected = {name for pick in picks for name in pick["teams"]}
    unrelated = []
    for game in data["previous_schedule"]:
        t = game["round"] - 1
        home = season.idx[game["home"]]
        slot = season.pair([game["home"], game["away"]])[t]
        host = season.h[home][t]
        if t < data["played_rounds"]:
            model.add(slot == 1)
            model.add(host == 1)
        else:
            changed = model.new_bool_var("")
            model.add_bool_and([slot, host]).only_enforce_if(~changed)
            model.add_bool_or([~slot, ~host, ~changed])
            model.add_hint(slot, 1)
            model.add_hint(host, 1)
            changes.append(changed)
            if game["round"] not in affected:
                outside.append((game["round"], slot))
                if game["home"] not in selected and game["away"] not in selected:
                    unrelated.append(slot)
    change_count = sum(changes)
    model.minimize(change_count)

    best = early[0] if early else len(changes) + 1

    class RepairResult(cp.CpSolverSolutionCallback):
        def on_solution_callback(self):
            nonlocal best
            cost = self.value(change_count)
            if cost >= best:
                return
            games = season.extract(self.value)
            best = cost
            metrics = validate(data, games)
            publish(dict(status="FEASIBLE", matches=games,
                         penalties={"breaks": metrics["breaks"]}, conflict=[]))

    remaining = end - monotonic()
    if remaining > 1 and outside:
        if not exact_window and best > 5 and monotonic() < end:
            # Gdy plan zawodzi, wróć do samych terminów TV. Po sukcesie
            # spróbuj innych par w tych samych kolejkach.
            local = model.clone()
            extra = options.pop(0) if early and len(affected) < 4 else None
            local.add_bool_and([slot for number, slot in outside if number != extra])
            if best <= len(changes):
                local.add(sum(changes) < best)
            probe = engine(min(1.0, (end - monotonic()) * 0.18))
            probe.parameters.optimize_with_core = True
            probe.solve(local, RepairResult())
        if best == 0:
            return

    # Dodatkowa kolejka może skrócić cykl zmian wymuszonych w
    # terminach TV. Próby lokalne nigdy nie rozstrzygają sprzeczności.
    remaining = end - monotonic()
    if season.n >= 20 and affected and remaining > 2:
        cutoff = monotonic() + min(2.3, remaining * 0.48)
        for extra in options:
            if monotonic() >= cutoff or best <= 5:
                break
            if (len(affected) == 6 and min(affected) > data["played_rounds"]
                    and best <= len(changes)):
                # Ogranicz liczbę zmienionych dat kosztem poprawnej odpowiedzi.
                # Zmiana gospodarza może ten koszt jedynie zwiększyć.
                dates = repair_dates(data, affected | {extra}, min(cutoff, monotonic()+0.15),
                                     allow_feasible=True, ceiling=best)
                if dates and monotonic() < cutoff:
                    candidate = orient_plan(data, dates[1], cutoff)
                    if candidate and candidate[0] < best:
                        best = candidate[0]
                        publish(candidate[1])
                continue
            local = model.clone()
            local.add_bool_and([slot for number, slot in outside if number != extra])
            local.add(sum(changes) < best)
            probe = engine(min(0.18, cutoff - monotonic()))
            probe.parameters.cp_model_probing_level = 0
            probe.solve(local, RepairResult())

    # Po próbach ograniczających kolejki dopuść zmiany w dowolnej
    # przyszłej kolejce dla drużyn objętych nowymi transmisjami.
    remaining = end - monotonic()
    if selected and unrelated and season.n >= 20 and remaining > 1 and best > 5:
        local = model.clone()
        local.add_bool_and(unrelated)
        local.add(sum(changes) < best)
        probe = engine(min(1.0, remaining * 0.3))
        probe.parameters.cp_model_probing_level = 0
        probe.solve(local, RepairResult())

    # Przy zapisanej odpowiedzi dowód niewykonalności oznacza jedynie,
    # że nie istnieje lepsza naprawa.
    has_result = best <= len(changes)
    # Jeśli okno obejmuje całą przyszłość, pozostaw pełny model
    # bez cięcia według kosztu wstępnej permutacji. Callback i tak
    # przyjmie tylko poprawę aktualnego wyniku.
    if has_result and outside:
        model.add(sum(changes) < best)
    solver = engine(end - monotonic(), workers=2)
    solver.parameters.linearization_level = 2
    if solver.solve(model, RepairResult()) == cp.INFEASIBLE and not has_result:
        publish({"status": "INFEASIBLE_PROVEN"})
