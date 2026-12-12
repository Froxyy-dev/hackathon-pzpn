# SPDX-License-Identifier: MIT
"""K23. Naprawa bez przenoszenia spotkań i koszt zmiany terminów."""
from check import validate


def _requirements(data):
    """Zwróć ograniczenia ról, jeśli wszystkie pary TV zachowują daty."""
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
    return {frozenset(p["teams"]) for p in picks}, required, blocked


def repair_hosts(data):
    """Przy stałych terminach szukaj naprawy z dowodem minimalności."""
    rules = _requirements(data)
    if rules is None:
        return None
    _, required, blocked = rules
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


def date_change_bound(data):
    """Dolna granica kosztu naprawy z co najmniej jedną zmianą daty.

    Stosujemy tylko wtedy, gdy wszystkie transmisje mają pierwotne daty.
    W takim przypadku pary TV nie mogą opuścić swojej kolejki.
    """
    rules = _requirements(data)
    if rules is None:
        return None
    pinned, required, blocked = rules

    # W lidze parzystej usunięcie tylko jednego meczu zostawia do gry
    # dokładnie te same dwa kluby. Przy pauzie wystarczy usunąć jeden mecz.
    minimum = 1 if len(data["teams"]) % 2 else 2
    forced = 0
    extra = {}
    for g in data["previous_schedule"]:
        t, a, b = g["round"], g["home"], g["away"]
        if t <= data["played_rounds"]:
            continue
        extra.setdefault(t, minimum)
        if (t, a) in blocked or (t, b) in required:
            forced += 1
            if frozenset((a, b)) not in pinned:
                # Ten mecz już liczymy jako zmianę. Może też opuścić kolejkę.
                extra[t] = max(0, extra[t] - 1)

    # Zmiana daty dotyka co najmniej dwóch kolejek. Każda ma stałą
    # liczbę meczów, więc obie muszą stracić część pierwotnych par.
    return forced + sum(sorted(extra.values())[:2])
