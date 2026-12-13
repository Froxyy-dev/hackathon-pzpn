# SPDX-License-Identifier: MIT
"""Budowa terminarza przez podział drużyn na dwie grupy."""

from itertools import combinations
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .conflicts import role_exclusions
from .model import SUCCESS, engine
from .orientation import orient_dates


def paired_roles(data, games):
    """Minimalne przerwy w rodzinie z naprzemiennymi rolami w parach kolejek."""
    teams = data["teams"]
    n = len(teams)
    bits = {a: 1 << i for i, a in enumerate(teams)}
    r = n - 1
    legs = data.get("legs", 1)
    pairs = [[] for _ in range(r)]
    for g in games:
        if g["round"] <= r:
            pairs[g["round"] - 1].append(bits[g["home"]] | bits[g["away"]])

    def patterns(edges):
        # Dwa skojarzenia pełne tworzą rozłączne cykle parzyste.
        adj = {}
        for edge in edges:
            a = edge & -edge
            b = edge ^ a
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        masks = [0]
        while adj:
            stack = [(next(iter(adj)), 0)]
            parts = [0, 0]
            while stack:
                a, color = stack.pop()
                if a in adj:
                    parts[color] |= a
                    stack.extend((b, 1 - color) for b in adj.pop(a))
            masks = [m | p for m in masks for p in parts]
        return masks

    # Bit koduje gospodarza w kolejce nieparzystej i gościa w parzystej.
    # Odległość Hamminga jest liczbą przerw między kolejnymi wzorami.
    rows = [patterns(pairs[t] + pairs[t + 1]) for t in range(0, r - 1, 2)]
    best = None
    # Globalne odwrócenie ról nie zmienia kosztu. Obejmuje drugą połowę masek.
    for start in rows[0][: len(rows[0]) // 2]:
        paths = {start: (0, (start,))}
        for row in rows[1:]:
            paths = {
                m: min(
                    (cost + (m ^ prev).bit_count(), path + (m,))
                    for prev, (cost, path) in paths.items()
                )
                for m in row
            }
        for prev, (cost, path) in paths.items():
            # Ostatnia kolejka jest pojedyncza. W rewanżach przejście
            # z poprzedniej ma wagę 2, a styk z pierwszą tylko 1.
            last = 0
            for edge in pairs[-1]:
                choice = prev & edge
                if choice in (0, edge):
                    choice = start & edge
                    if choice in (0, edge):
                        choice = edge & -edge
                last |= choice
            score = (
                legs * (cost + (prev ^ last).bit_count()) + (legs - 1) * (start ^ last).bit_count()
            )
            if best is None or score < best[0]:
                best = score, path + (last,)
    masks = best[1]
    result = []
    for g in games:
        t = g["round"] - 1
        a, b = g["home"], g["away"]
        if bool(masks[(t % r) // 2] & bits[a]) == bool(t % 2):
            a, b = b, a
        result.append(dict(round=t + 1, home=a, away=b))
    return result


def fit_group_slots(data, games, group, left, right, until):
    """Przypisz kluby do miejsc szablonu dwugrupowego na podstawie transmisji."""
    teams = data["teams"]
    n = len(teams)
    r = n - 1 + n % 2
    slots = left + [a for a in right if a is not None]
    index = {a: i for i, a in enumerate(slots)}
    plan = [[] for _ in range(r)]
    idle = [set(range(n)) for _ in range(r)]
    for game in games:
        t = game["round"] - 1
        if t < r:
            a, b = index[game["home"]], index[game["away"]]
            plan[t].extend(((a, b), (b, a)))
            idle[t].difference_update((a, b))
    model = cp.CpModel()
    positions = [model.new_int_var(0, n - 1, "") for a in teams]
    pos = dict(zip(teams, positions))
    model.add_all_different(positions)
    for a in sorted(group):
        model.add(pos[a] < len(left))
    for pick in data.get("tv_picks", []):
        a, b = pick["teams"]
        model.add_allowed_assignments([pos[a], pos[b]], plan[(pick["round"] - 1) % r])
    # Obaj rywale nie mogą mieć wykluczonej tej samej roli.
    no_home, no_away, must_play = role_exclusions(data, r)
    for t in range(r):
        for a in must_play[t]:
            for missing in idle[t]:
                model.add(pos[a] != missing)
        for excluded in (no_home[t], no_away[t]):
            for a, b in combinations(excluded, 2):
                model.add_forbidden_assignments([pos[a], pos[b]], plan[t])
    probe = engine(min(0.12, until - monotonic()))
    probe.parameters.cp_model_probing_level = 0
    if probe.solve(model) not in SUCCESS:
        return None
    rename = {slots[probe.value(pos[a])]: a for a in teams}
    return [dict(round=g["round"], home=rename[g["home"]], away=rename[g["away"]]) for g in games]


def fit_role_template(data, games, group, left, right, mask, until):
    """Przypisz kluby do miejsc o ustalonych rolach wewnątrz i pomiędzy grupami."""
    n = len(data["teams"])
    r = n - 1 + n % 2
    h = len(left)
    slots = left + [a for a in right if a is not None]
    index = {a: i for i, a in enumerate(slots)}

    # Przy parzystym h przesunięcia międzygrupowe mogą użyć innej
    # permutacji miejsc po każdej stronie. Dla nieparzystego h pierwsze
    # przesunięcie stanowi część kolejek wewnętrznych i łączy oba układy.
    def block(t):
        return 0 if h % 2 or mask & (1 << (t % r)) else 1

    teams = data["teams"]
    banks = range(1 if h % 2 else 2)
    domain = [{a: set(range(h if a in group else n)) for a in teams} for _ in banks]
    rows = [[] for _ in range(r)]
    home = [set() for _ in range(r * data.get("legs", 1))]
    for g in games:
        t = g["round"] - 1
        i, j = index[g["home"]], index[g["away"]]
        home[t].add(i)
        if t < r:
            rows[t].extend(((i, j), (j, i)))
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                t = day - 1
                choices = domain[block(t)][rule["team"]]
                if field == "home_required":
                    choices.intersection_update(home[t])
                else:
                    choices.difference_update(home[t])
    for pick in data.get("tv_picks", []):
        if pick.get("home") is not None:
            t = pick["round"] - 1
            domain[block(t)][pick["home"]].intersection_update(home[t])

    if len(domain) == 2 and n % 2 == 0:
        # Obrót obu części międzygrupowych o tę samą liczbę pozycji
        # nie zmienia żadnej pary. Ustalmy jedno miejsce w pierwszej grupie.
        links = {a: set() for a in teams}
        for pick in data.get("tv_picks", []):
            if block(pick["round"] - 1):
                a, b = pick["teams"]
                links[a].add(b)
                links[b].add(a)

        def component(a):
            seen, todo = {a}, [a]
            while todo:
                new = links[todo.pop()] - seen
                todo.extend(new)
                seen.update(new)
            return len(seen)

        anchor = max(sorted(group), key=component)
        domain[1][anchor].intersection_update({0})
    # Usuń kolejno zajęte miejsca, pełne grupy i pozycje bez
    # dopuszczalnego przeciwnika w terminie transmisji.
    changed = True
    while changed:
        changed = False
        for k in banks:
            for side in range(2):
                allowed = set(range(side * h, min((side + 1) * h, n)))
                if sum(s <= allowed for s in domain[k].values()) == len(allowed):
                    for choices in domain[k].values():
                        if not choices <= allowed and choices & allowed:
                            choices.difference_update(allowed)
                            changed = True
            single = {next(iter(s)) for s in domain[k].values() if len(s) == 1}
            for a, choices in domain[k].items():
                before = len(choices)
                if before > 1:
                    choices.difference_update(single)
                if len(domain) == 2:
                    sides = {i // h for i in domain[1 - k][a]}
                    choices.intersection_update([i for i in choices if i // h in sides])
                if not choices:
                    return None
                changed |= before != len(choices)
        for pick in data.get("tv_picks", []):
            t = (pick["round"] - 1) % r
            x, y = (domain[block(t)][a] for a in pick["teams"])
            before = len(x) + len(y)
            x.intersection_update([i for i, j in rows[t] if j in y])
            y.intersection_update([j for i, j in rows[t] if i in x])
            changed |= before != len(x) + len(y)

    model = cp.CpModel()
    positions = [
        {
            a: model.new_int_var_from_domain(cp.Domain.from_values(sorted(s)), "")
            for a, s in d.items()
        }
        for d in domain
    ]
    for pos in positions:
        model.add_all_different(list(pos.values()))
    if len(positions) == 2:
        for a in teams:
            side = model.new_bool_var("")
            for pos in positions:
                model.add(pos[a] < h).only_enforce_if(side)
                model.add(pos[a] >= h).only_enforce_if(~side)

    def options(a, b, t):
        d = domain[block(t)]
        return [(i, j) for i, j in rows[t] if i in d[a] and j in d[b]]

    for pick in data.get("tv_picks", []):
        a, b = pick["teams"]
        t = (pick["round"] - 1) % r
        pos = positions[block(t)]
        model.add_allowed_assignments([pos[a], pos[b]], options(a, b, t))
    for rule in data.get("forbidden_match", []):
        a, b = rule["teams"]
        for day in rule["rounds"]:
            t = (day - 1) % r
            forbidden = options(a, b, t)
            if forbidden:
                pos = positions[block(t)]
                model.add_forbidden_assignments([pos[a], pos[b]], forbidden)

    # Stałe role wynikają z dziedzin. Zmienne są potrzebne tylko tam,
    # gdzie różne pozycje klubu dają różne role w tej samej kolejce.
    flags = {}
    for field in ("security_groups", "security_pairs"):
        for rule in data.get(field, []):
            for t, hosts in enumerate(home):
                k = block(t)
                limit = rule.get("max_home", 1)
                variable = []
                for a in rule["teams"]:
                    choices = domain[k][a]
                    if choices <= hosts:
                        limit -= 1
                    elif choices & hosts:
                        variable.append(a)
                if limit < 0:
                    return None
                if len(variable) <= limit:
                    continue
                for a in variable:
                    if (a, t) not in flags:
                        bit = model.new_bool_var("")
                        flags[a, t] = bit
                        model.add_allowed_assignments(
                            [positions[k][a], bit], [(i, int(i in hosts)) for i in domain[k][a]]
                        )
                model.add(sum(flags[a, t] for a in variable) <= limit)

    dates = {}
    cross = [t for t in range(r) if block(t)]

    # Przy spójnym przedziale kolejek międzygrupowych dzień meczu
    # to przesunięcie między pozycjami modulo h. W pozostałych
    # przypadkach tabelę (pozycja, pozycja, dzień) tworzymy z szablonu.
    def date(pair):
        key = tuple(sorted(pair))
        if key not in dates:
            a, b = key
            day = model.new_int_var(0, r - 1, "")
            choices = []
            for k, pos in enumerate(positions):
                allowed = [
                    (i, j, t) for t in range(r) if block(t) == k for i, j in options(a, b, t)
                ]
                if allowed:
                    choices.append((k, pos, allowed))
            if not choices:
                model.add(False)
            if len(choices) == 2:
                inside = model.new_bool_var("")
            for k, pos, allowed in choices:
                if len(choices) == 1:
                    if (
                        k == 1
                        and len(cross) == h
                        and cross[-1] - cross[0] == h - 1
                        and (
                            max(domain[k][a]) < h <= min(domain[k][b])
                            or max(domain[k][b]) < h <= min(domain[k][a])
                        )
                    ):
                        x, y = (a, b) if max(domain[k][a]) < h else (b, a)
                        wrap = model.new_bool_var("")
                        model.add(day == cross[0] + pos[y] - h - pos[x] + h * wrap)
                        model.add(day >= cross[0])
                        model.add(day <= cross[-1])
                    else:
                        model.add_allowed_assignments([pos[a], pos[b], day], allowed)
                else:
                    table = model.add_allowed_assignments([pos[a], pos[b], day], allowed)
                    table.only_enforce_if(inside if k == 0 else ~inside)
            dates[key] = day
        return dates[key]

    for rule in data.get("separated_matches", []):
        a, b = map(date, rule["matches"])
        gap = rule["min_gap"]
        upper = r - gap if data.get("legs", 1) == 2 else r - 1
        if gap > upper:
            return None
        diff = model.new_int_var(gap, upper, "")
        model.add_abs_equality(diff, a - b)
    if monotonic() >= until:
        return None
    probe = engine(until - monotonic())
    probe.parameters.cp_model_probing_level = 0
    if probe.solve(model) not in SUCCESS:
        return None
    names = [{slots[probe.value(pos[a])]: a for a in teams} for pos in positions]
    result = []
    for g in games:
        rename = names[block(g["round"] - 1)]
        result.append(dict(round=g["round"], home=rename[g["home"]], away=rename[g["away"]]))
    try:
        validate(data, result)
    except ValueError:
        return None
    return result


def group_from_roles(data):
    """Czy znane role dopuszczają końcówkę z przesunięciami między grupami?"""
    n = len(data["teams"])
    h = (n + 1) // 2
    r = 2 * h - 1
    q = h - 1 + h % 2
    sides = {}

    def record(a, day, away):
        leg, t = divmod(day - 1, r)
        if t < q:
            return True
        # Pierwsze przesunięcie to h % 2. Kolejne zmieniają
        # gospodarza, podobnie jak przejście do rewanżów.
        side = (t - q + h % 2 + leg + away) % 2
        return sides.setdefault(a, side) == side

    for pick in data.get("tv_picks", []):
        if pick.get("home") is not None:
            for a in pick["teams"]:
                if not record(a, pick["round"], a != pick["home"]):
                    return None
    for field in ("home_required", "home_forbidden"):
        if n % 2 and field == "home_forbidden":
            continue  # Zamknięcie stadionu pozwala pauzować.
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                if not record(rule["team"], day, field == "home_forbidden"):
                    return None

    left = {a for a, side in sides.items() if not side}
    if not left or len(left) > h or len(sides) - len(left) > n - h or len(sides) < h // 2:
        return None
    return left, (1 << q) - 1


def split_schedule(data, group, mask, until):
    """Dwie równe grupy. W nieparzystej lidze dodajemy klub oznaczający pauzę."""
    teams = data["teams"]
    n = len(teams)
    h = (n + 1) // 2
    r = 2 * h - 1
    inside = [t for t in range(r) if mask & (1 << t)]
    outside = [t for t in range(r) if not mask & (1 << t)]
    left = [a for a in teams if a in group]
    right = [a for a in teams if a not in group] + [None] * (n % 2)
    while len(left) < h:
        left.append(right.pop(0))
    fixtures = []

    def add(t, a, b, reverse=False):
        if a is not None and b is not None:
            fixtures.append((t, b, a) if reverse else (t, a, b))

    # W grupie nieparzystej po jednym klubie zostaje bez pary.
    # Te dwa kluby grają ze sobą, co zużywa przesunięcie zero.
    q = len(inside)
    for i, t in enumerate(inside):
        for side in (left, right):
            for d in range(1, q // 2 + 1):
                a, b = side[(i + d) % q], side[(i - d) % q]
                add(t, a, b, d % 2 == 0)
            if h % 2 == 0:
                a, b = side[i], side[-1]
                add(t, a, b, i % 2)
        if h % 2:
            add(t, left[i], right[i])
    for offset, t in enumerate(outside, h % 2):
        for i, a in enumerate(left):
            b = right[(i + offset) % h]
            add(t, a, b, offset % 2)

    games = [dict(round=t + 1, home=a, away=b) for t, a, b in fixtures]
    if data.get("legs", 1) == 2:
        games += [dict(round=g["round"] + r, home=g["away"], away=g["home"]) for g in games]

    if (
        data.get("separated_matches") or len(data.get("tv_picks", [])) >= n
    ) and monotonic() < until:
        candidate = fit_role_template(data, games, group, left, right, mask, until)
        if candidate:
            return candidate
    if data.get("tv_picks"):
        assigned = {
            frozenset((g["home"], g["away"])): g["round"] for g in games[: n * (n - 1) // 2]
        }
        if any(
            assigned[frozenset(p["teams"])] != (p["round"] - 1) % r + 1 for p in data["tv_picks"]
        ):
            games = fit_group_slots(data, games, group, left, right, until)
            if not games:
                return None

    def checked(plan):
        for attempt in range(2):
            try:
                return validate(data, plan)["breaks"], plan
            except ValueError:
                if not attempt:
                    plan = [dict(round=g["round"], home=g["away"], away=g["home"]) for g in plan]
        return None

    best = checked(games)
    if 4 <= n <= 24 and n % 2 == 0 and monotonic() < until:

        def backwards(plan):
            last = r * data.get("legs", 1)
            return [dict(g, round=last + 1 - g["round"]) for g in plan]

        # Pojedynczą kolejkę można też zostawić na początku.
        for reverse in (False, True):
            plan = paired_roles(data, backwards(games) if reverse else games)
            if reverse:
                plan = backwards(plan)
            candidate = checked(plan)
            if candidate and (not best or candidate[0] < best[0]):
                best = candidate
    if best:
        return best[1]
    if monotonic() < until:
        plan = orient_dates(data, games, until)
        if plan and (candidate := checked(plan)):
            return candidate[1]
    return None
