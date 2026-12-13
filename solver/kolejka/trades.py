# SPDX-License-Identifier: MIT
"""K23. Wykluczenia terminów i lokalne zamiany spotkań między kolejkami."""

from itertools import combinations
from time import monotonic


def excluded_roles(data):
    """Których ról nie da się przyjąć bez przekroczenia serii w K23?"""
    played = data.get("played_rounds", 0)
    if not played:
        return {}
    roles = {a: {} for a in data["teams"]}
    for g in data["previous_schedule"]:
        t = g["round"]
        if t <= played:
            roles[g["home"]][t] = True
            roles[g["away"]][t] = False
    # Przy wykorzystanej pauzie zamknięcie stadionu wymusza wyjazd.
    # Przy dostępnej pauzie nie znamy roli w tym terminie.
    for rule in data.get("home_forbidden", []):
        row = roles[rule["team"]]
        if len(roles) % 2 == 0 or sum(t <= played for t in row) < played:
            for t in rule["rounds"]:
                row[t] = False
    for rule in data.get("home_required", []):
        for t in rule["rounds"]:
            roles[rule["team"]][t] = True
    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        if pick.get("home") is not None:
            for team in pick["teams"]:
                roles[team][pick["round"]] = team == pick["home"]
    limit = data.get("max_streak", 3)
    total = len(roles) - 1 + len(roles) % 2
    excluded = {}
    for team, row in roles.items():
        for start in range(max(1, played - limit + 1), total - limit + 1):
            window = range(start, start + limit + 1)
            for home in (False, True):
                missing = [t for t in window if row.get(t) != home]
                if len(missing) == 1 and missing[0] > played:
                    excluded.setdefault((missing[0], home), set()).add(team)
    return excluded


def trade_limits(data, previous, rounds):
    """Wyklucz niedozwolone terminy przed przeglądem wybranych kolejek."""
    forbidden = {}
    for rule in data.get("forbidden_match", []):
        pair = frozenset(rule["teams"])
        forbidden.setdefault(pair, set()).update(rule["rounds"])

    # Jeśli tylko jeden mecz może zmienić termin, odstęp daje prosty
    # zakaz. Przy dwóch ruchomych parach sprawdzamy gotowy przydział.
    gaps = []
    for rule in data.get("separated_matches", []):
        a, b = map(frozenset, rule["matches"])
        gap = rule["min_gap"]
        if previous[b] in rounds:
            a, b = b, a
        if previous[a] not in rounds:
            continue
        if previous[b] in rounds:
            gaps.append((a, b, gap))
        else:
            forbidden.setdefault(a, set()).update(t for t in rounds if abs(t - previous[b]) < gap)

    excluded = excluded_roles(data)
    for field in ("home_required", "home_forbidden"):
        for t in rounds:
            clubs = {rule["team"] for rule in data.get(field, []) if t in rule["rounds"]}
            if field == "home_required":
                for club in clubs:
                    forbidden.setdefault(frozenset((club, None)), set()).add(t)
            clubs.update(excluded.get((t, field == "home_forbidden"), ()))
            for a, b in combinations(sorted(clubs), 2):
                forbidden.setdefault(frozenset((a, b)), set()).add(t)
    return forbidden, gaps


def round_trade(games, picks, rounds, teams, deadline, limits=None):
    """Przydziel parom po jednym z maksymalnie czterech terminów."""
    if not 1 <= len(rounds) <= 4:
        raise ValueError("Przegląd bitowy obsługuje od jednej do czterech kolejek")
    count = len(rounds) * (len(teams) // 2)
    forced = {}
    for pick in picks:
        pair = frozenset(pick["teams"])
        if forced.setdefault(pair, pick["round"]) != pick["round"]:
            return count + 1, None
    forbidden, gaps = limits or ({}, [])
    edges = []
    for t in rounds:
        edges.extend((a, b, t) for a, b in games[t])
        if len(teams) % 2:
            absent = set(teams)
            for pair in games[t]:
                absent.difference_update(pair)
            edges.append((absent.pop(), None, t))
    # Cztery bity na mecz. Najmłodszy odpowiada starej dacie,
    # pozostałe innym terminom. Niedozwolone przydziały mają bit 0.
    slots = {}
    rows = [None] * (4 * len(edges))
    active = original = 0
    pair_masks = {}
    for i, (a, b, old) in enumerate(edges):
        pair = frozenset((a, b))
        for j, t in enumerate([old] + [v for v in rounds if v != old]):
            if forced.get(pair, t) != t or t in forbidden.get(pair, ()):
                continue
            index = 4 * i + j
            bit = 1 << index
            active |= bit
            rows[index] = (a, b, t)
            for club in (a, b):
                slots[club, t] = slots.get((club, t), 0) | bit
            if old == t and b is not None:
                original |= bit
            if gaps:
                pair_masks[pair, t] = bit
    # Wybranie daty usuwa alternatywy tej pary i wszystkie kolizje
    # obu drużyn w tym terminie. Pauza to mecz z dodatkowym klubem None.
    remove = [0] * len(rows)
    for i, row in enumerate(rows):
        if row:
            a, b, t = row
            remove[i] = slots[a, t] | slots[b, t] | (15 << (i // 4 * 4))
    for a, b, gap in gaps:
        for t in rounds:
            for u in rounds:
                if abs(t - u) < gap and (a, t) in pair_masks and (b, u) in pair_masks:
                    left, right = pair_masks[a, t], pair_masks[b, u]
                    remove[left.bit_length() - 1] |= right
                    remove[right.bit_length() - 1] |= left

    best, plan, nodes = count + 1, None, 0
    selected = []
    ones = ((1 << len(rows)) - 1) // 15  # 0x111...1

    def search(active, todo, kept):
        nonlocal best, plan, nodes
        nodes += 1
        if nodes > 3000 or monotonic() >= deadline:
            return
        if count - kept - (active & original).bit_count() >= best:
            return
        if not todo:
            best, plan = count - kept, selected.copy()
            return
        # Sumujemy cztery płaszczyzny bitowe. Wynik 0–4 mieści się
        # w czterech bitach, więc nie ma przeniesień między meczami.
        counts = (
            (active & ones)
            + ((active >> 1) & ones)
            + ((active >> 2) & ones)
            + ((active >> 3) & ones)
        )
        low, middle, high = counts & ones, (counts >> 1) & ones, (counts >> 2) & ones
        if (low | middle | high) != todo:
            return
        # Najmniej opcji, potem wymuszone przeniesienie, potem indeks.
        group = (low & ~middle) or (middle & ~low) or middle or high
        priority = group & ~active or group
        edge = priority & -priority
        options = active & (edge * 15)
        while options:
            bit = options & -options
            options ^= bit
            index = bit.bit_length() - 1
            selected.append(rows[index])
            search(active & ~remove[index], todo ^ edge, kept + bool(bit & original))
            selected.pop()

    search(active, ones, 0)
    return best, plan


def repair_options(data, affected, options, deadline):
    """Oszacuj liczbę zmian, włącznie z wymuszonymi zmianami gospodarzy."""
    if len(affected) not in (2, 3) or not options or min(affected) <= data["played_rounds"]:
        return options, []
    schedules = {}
    previous = {}
    for game in data["previous_schedule"]:
        previous[frozenset((game["home"], game["away"]))] = game["round"]
        schedules.setdefault(game["round"], []).append((game["home"], game["away"]))
    costs = {}
    plans = []
    required = {(p["home"], p["round"]) for p in data["tv_picks"] if p.get("home") is not None}
    required.update((v["team"], t) for v in data.get("home_required", []) for t in v["rounds"])
    blocked = {(v["team"], t) for v in data.get("home_forbidden", []) for t in v["rounds"]}
    must_change = {
        (g["home"], g["away"])
        for g in data["previous_schedule"]
        if (g["home"], g["round"]) in blocked or (g["away"], g["round"]) in required
    }
    seen = set()
    for extra in options:
        rounds = sorted(affected | {extra})
        limits = trade_limits(data, previous, rounds)
        cost, plan = round_trade(
            schedules, data["tv_picks"], rounds, data["teams"], deadline, limits
        )
        costs[extra] = cost
        if plan:
            moved = frozenset(
                (a, b, t) for a, b, t in plan if b is not None and previous[frozenset((a, b))] != t
            )
            # Dwa terminy dodatkowe mogą dać identyczny przydział dat.
            # Zmienioną i przeniesioną parę liczymy tylko raz.
            if moved not in seen:
                lower = len(must_change.union((a, b) for a, b, t in moved))
                plans.append((lower, extra, plan))
                seen.add(moved)
    return sorted(options, key=costs.get), sorted(plans, key=lambda p: p[0])
