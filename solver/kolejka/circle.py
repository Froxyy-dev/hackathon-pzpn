# SPDX-License-Identifier: MIT
"""Konstrukcje kołowe i odtwarzanie kolejności rund z transmisji."""

from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .model import SUCCESS, engine


def rotation(data, until, flip_pivot):
    """Dopasuj kluby do pozycji w terminarzu kołowym z minimalną liczbą przerw."""
    teams = data["teams"]
    n = len(teams)
    odd = n % 2
    r = n - 1 + odd
    model = cp.CpModel()
    # Pozycja r jest nieruchoma. W nieparzystej lidze zastępuje ją pauza.
    # Pozostałe pozycje tworzą pary t+d i t-d modulo r.
    pattern = []
    homes = []
    for t in range(r):
        row = [0] * n
        for d in range(odd, r // 2 + 1):
            a, b = (t + d) % r, (t - d) % r if d else r
            if (d if d else t + flip_pivot) % 2:
                a, b = b, a
            row[a] = 1
            pattern.append((t, a, b))
        homes.append(row)

    if odd:
        domains = odd_positions(data, homes)
        if not domains:
            return None
        position = {
            team: model.new_int_var_from_domain(cp.Domain.from_values(sorted(options)), "")
            for team, options in domains.items()
        }
    else:
        position = {team: model.new_int_var(0, n - 1, "") for team in teams}
    model.add_all_different(list(position.values()))
    pivot = {}
    if not odd:
        for team, pos in position.items():
            fixed = model.new_bool_var("")
            pivot[team] = fixed
            model.add(pos == r).only_enforce_if(fixed)
            model.add(pos != r).only_enforce_if(~fixed)

    reverse = model.new_bool_var("")
    roles = {}

    def home(team, t):
        if odd:
            # Zespół na pozycji t pauzuje w obu rundach niezależnie od reverse.
            if (team, t) not in roles:
                leg, index = divmod(t, r)
                if len(domains[team]) == 1:
                    (pos,) = domains[team]
                    if pos == index:
                        return 0
                    return 1 - reverse if homes[index][pos] != leg else reverse
                values = [1 - reverse if v != leg else reverse for v in homes[index]]
                values[index] = 0
                role = model.new_bool_var("")
                model.add_element(position[team], values, role)
                roles[team, t] = role
            return roles[team, t]
        if t >= r:
            return ~home(team, t - r)
        if (team, t) not in roles:
            base = model.new_bool_var("")
            model.add_element(position[team], homes[t], base)
            role = model.new_bool_var("")
            model.add_bool_xor([base, reverse, ~role])
            roles[team, t] = role
        return roles[team, t]

    dates = {}

    def date(pair):
        key = frozenset(pair)
        if key not in dates:
            a, b = pair
            t = model.new_int_var(0, r - 1, "")
            dates[key] = t
            wrap = model.new_int_var(-1, 1, "")
            equation = position[a] + position[b] == 2 * t + r * wrap
            if odd:
                model.add(equation)
            else:
                model.add(t == position[b]).only_enforce_if(pivot[a])
                model.add(t == position[a]).only_enforce_if(pivot[b])
                model.add(equation).only_enforce_if([~pivot[a], ~pivot[b]])
        return dates[key]

    for pick in data.get("tv_picks", []):
        t = pick["round"] - 1
        model.add(date(pick["teams"]) == t % r)
        if pick.get("home") is not None:
            model.add(home(pick["home"], t) == 1)
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for t in rule["rounds"]:
                model.add(home(rule["team"], t - 1) == int(field == "home_required"))
    legs = data.get("legs", 1)
    for field in ("security_pairs", "security_groups"):
        for rule in data.get(field, []):
            for t in range(r * legs):
                model.add(sum(home(team, t) for team in rule["teams"]) <= rule.get("max_home", 1))
    for rule in data.get("forbidden_match", []):
        for t in rule["rounds"]:
            model.add(date(rule["teams"]) != (t - 1) % r)
    for rule in data.get("separated_matches", []):
        a, b = map(date, rule["matches"])
        gap = model.new_int_var(0, r - 1, "")
        model.add_abs_equality(gap, a - b)
        model.add(gap >= rule["min_gap"])
        if legs == 2:
            model.add(gap <= r - rule["min_gap"])
    solver = engine(until - monotonic())
    if solver.solve(model) not in SUCCESS:
        return None
    names = {solver.value(pos): name for name, pos in position.items()}
    games = []
    for leg in range(legs):
        for t, a, b in pattern:
            if solver.value(reverse) != leg:
                a, b = b, a
            games.append(dict(round=t + 1 + leg * r, home=names[a], away=names[b]))
    return games


def sparse_circle(data, until):
    """Przy rzadkich transmisjach wyznaczaj pozycje całych składowych grafu TV."""
    teams = data["teams"]
    n = len(teams)
    r = n - 1
    legs = data.get("legs", 1)
    picks = data.get("tv_picks", [])
    if n % 2 or not n // 2 <= len(picks) < 2 * r - 3:
        return None
    idx = {a: i for i, a in enumerate(teams)}
    edges = [[] for _ in teams]
    rules = [[] for _ in teams]
    for pick in picks:
        i, j = (idx[a] for a in pick["teams"])
        t = pick["round"] - 1
        edges[i].append((j, t % r))
        edges[j].append((i, t % r))
        if pick.get("home") is not None:
            rules[idx[pick["home"]]].append((t % r, t < r))
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for number in rule["rounds"]:
                rules[idx[rule["team"]]].append(
                    ((number - 1) % r, (field == "home_required") == (number <= r))
                )
    # Po wybraniu pozycji korzenia pozostałe pozycje w spójnej
    # składowej są wymuszone przez znane terminy spotkań.
    seen = set()
    parts = []
    for i in sorted(range(n), key=lambda a: -len(edges[a])):
        if i in seen:
            continue
        order = [i]
        seen.add(i)
        links = []
        for a in order:
            for b, t in edges[a]:
                if b not in seen:
                    seen.add(b)
                    order.append(b)
                    links.append((a, b, t))
                elif a < b and (b, a, t) not in links:
                    links.append((a, b, t))
        parts.append((order, links))
    # W kolejce c partner pozycji p ma pozycję 2c-p modulo r.
    # Wyjątek stanowi mecz z nieruchomym klubem r.
    opponents = []
    patterns = [[], []]
    for c in range(r):
        row = [(2 * c - p) % r for p in range(r)] + [c]
        row[c] = r
        opponents.append(row)
        # Zmiana wzorca odwraca tylko gospodarza meczu z klubem r.
        rotating = sum(1 << p for p in range(r) if (p - c) % r % 2)
        for flip in (0, 1):
            host = r if (c + flip) % 2 else c
            patterns[flip].append(rotating | (1 << host))
    all_positions = (1 << n) - 1
    pos = [-1] * n

    def search(k, used):
        # Pokrycie dokładne. Każda składowa zajmuje rozłączny zbiór pozycji.
        if monotonic() >= until:
            return None
        if k == len(options):
            names = {p: a for p, a in zip(pos, teams)}
            games = []
            for t, c in enumerate(centers):
                for p in range(n):
                    if (homes[c] >> p & 1) != reverse:
                        games.append(dict(round=t + 1, home=names[p], away=names[opponents[c][p]]))
            if legs == 2:
                games += [dict(round=g["round"] + r, home=g["away"], away=g["home"]) for g in games]
            try:
                validate(data, games)
            except ValueError:
                return None
            return games
        order, choices = options[k]
        for mask, values in choices:
            if not used & mask:
                for i, p in zip(order, values):
                    pos[i] = p
                games = search(k + 1, used | mask)
                if games:
                    return games
        return None

    # Najpierw porządek naturalny, potem jedna zamiana kolejek,
    # zaczynając od sąsiednich. Obie orientacje dla każdej kolejności.
    swaps = [(0, 0)] + [(i, (i + d) % r) for d in range(1, r // 2 + 1) for i in range(r)]
    for left, right in swaps:
        centers = list(range(r))
        centers[left], centers[right] = right, left
        for flip, reverse in ((0, 0), (0, 1), (1, 0), (1, 1)):
            homes = patterns[flip]
            if monotonic() >= until:
                return None
            domains = [all_positions] * n
            for i, req in enumerate(rules):
                for t, host in req:
                    mask = homes[centers[t]]
                    domains[i] &= mask if host != reverse else all_positions ^ mask
            options = []
            for order, links in parts:
                root = order[0]
                choices = []
                for p in range(n):
                    if not (domains[root] >> p & 1):
                        continue
                    assigned = {root: p}
                    used = 1 << p
                    for a, b, t in links:
                        q = opponents[centers[t]][assigned[a]]
                        if b in assigned:
                            if assigned[b] != q:
                                break
                        elif (used >> q & 1) or not (domains[b] >> q & 1):
                            break
                        else:
                            assigned[b] = q
                            used |= 1 << q
                    else:
                        choices.append((used, tuple(assigned[i] for i in order)))
                if not choices:
                    break
                options.append((order, choices))
            else:
                options.sort(key=lambda x: (len(x[1]), -len(x[0])))
                result = search(0, 0)
                if result:
                    return result
    return None


def circle_basis(rounds, pivot, modulus):
    """Odtwórz pozycje z sum modulo r. Brak wyniku nie jest dowodem sprzeczności."""
    r = len(rounds)
    # Przesunięcie koła nie zmienia par. Jeden z ruchomych klubów ma pozycję 0.
    anchor = int(pivot == 0)
    basis = {}
    for fixtures in rounds:
        first = None
        for i, j in fixtures:
            # Suma pozycji w każdej parze kolejki wynosi 2*c.
            # W meczu z nieruchomym klubem drugi zespół stoi dokładnie na c.
            pair = (j, j) if i == pivot else (i, i) if j == pivot else (i, j)
            if first is None:
                first = pair
                continue
            row = [0] * (r + 1)
            for k in pair:
                row[k] += 1
            for k in first:
                row[k] -= 1
            row[anchor] = 0
            for k, prev in basis.items():
                if row[k]:
                    row = [(a - row[k] * b) % modulus for a, b in zip(row, prev)]
            for k, a in enumerate(row):
                if not a:
                    continue
                try:
                    inv = pow(a, -1, modulus)
                except ValueError:
                    continue
                basis[k] = [b * inv % modulus for b in row]
                break
            if len(basis) == r - 1:
                return None
    if len(basis) != r - 2:
        return None
    pos = [0] * (r + 1)
    free = next(i for i in range(r + 1) if i not in basis and i not in (pivot, anchor))
    pos[free] = 1
    for k in reversed(basis):
        pos[k] = -sum(a * b for a, b in zip(pos, basis[k])) % modulus
    return pos


def circle_coordinates(rounds, pivot):
    """Łącz rozwiązania dla względnie pierwszych czynników liczby kolejek."""
    r = len(rounds)
    pos = [0] * (r + 1)
    remaining = r
    for p in range(2, r + 1):
        if remaining % p:
            continue
        modulus = 1
        while remaining % p == 0:
            remaining //= p
            modulus *= p
        part = circle_basis(rounds, pivot, modulus)
        if part is None:
            return None
        # Waga jest równa 1 modulo tej potęgi p i 0 modulo pozostałych.
        weight = (r // modulus) * pow(r // modulus, -1, modulus)
        pos = [(a + weight * b) % r for a, b in zip(pos, part)]
    pos[pivot] = r
    if len(set(pos)) == r + 1:
        return pos


def permuted_circle(data, until):
    """Dodatkowy start K3 przy wielu transmisjach i przestawionych kolejkach."""
    teams = data["teams"]
    r = len(teams) - 1
    picks = data.get("tv_picks", [])
    if len(picks) < 2 * r - 3:
        return None
    idx = {team: i for i, team in enumerate(teams)}
    rounds = [[] for _ in range(r)]
    required = []
    for pick in picks:
        leg, t = divmod(pick["round"] - 1, r)
        rounds[t].append(tuple(idx[a] for a in pick["teams"]))
        if pick.get("home") is not None:
            required.append((idx[pick["home"]], t, not leg))
    if rounds.count([]) > 1:
        return None
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for number in rule["rounds"]:
                leg, t = divmod(number - 1, r)
                required.append((idx[rule["team"]], t, (field == "home_required") != bool(leg)))
    best, cost = None, float("inf")
    for pivot in range(r + 1):
        if monotonic() >= until:
            return best
        pos = circle_coordinates(rounds, pivot)
        if pos is None:
            continue
        centers = []
        for fixtures in rounds:
            if not fixtures:
                centers.append(None)
                continue
            i, j = fixtures[0]
            c = (
                pos[j]
                if i == pivot
                else pos[i]
                if j == pivot
                else (pos[i] + pos[j]) * ((r + 1) // 2) % r
            )
            centers.append(c)
        if len(set(centers)) != r:
            continue
        if None in centers:
            centers[centers.index(None)] = next(iter(set(range(r)) - set(centers)))
        # Skala odwracalna modulo r zachowuje sumy. Przesunięcie wpływa
        # wyłącznie na gospodarza spotkania z nieruchomym klubem.
        for scale in range(1, r):
            coords = [p * scale % r if p != r else r for p in pos]
            if len(set(coords)) != r + 1:
                continue
            names = {p: team for p, team in zip(coords, teams)}
            for shift in range(r):
                if monotonic() >= until:
                    return best
                for flip in (0, 1):

                    def home(i, t):
                        c = centers[t] * scale % r
                        if i == pivot or coords[i] == c:
                            return bool(((c + shift) % r) % 2 ^ flip) == (i == pivot)
                        return bool((coords[i] - c) % r % 2)

                    if any(home(i, t) != h for i, t, h in required):
                        continue
                    games = []
                    for leg in range(data.get("legs", 1)):
                        for t, center in enumerate(centers):
                            c = center * scale % r
                            for d in range(r // 2 + 1):
                                a, b = (c + d) % r, (c - d) % r if d else r
                                reverse = d % 2 == 0 if d else ((c + shift) % r) % 2 ^ flip
                                if reverse != leg:
                                    a, b = b, a
                                games.append(
                                    dict(round=1 + t + leg * r, home=names[a], away=names[b])
                                )
                    try:
                        breaks = validate(data, games)["breaks"]
                    except ValueError:
                        continue
                    if breaks < cost:
                        best, cost = games, breaks
        if best is not None:
            break
    return best


def odd_positions(data, homes):
    """Wyznacz możliwe pozycje w kole na podstawie transmisji i stadionów.

    Przy nieparzystym n mecz w kolejce t łączy pozycje p i 2t-p modulo n.
    Jedna pozycja wyznacza więc całą spójną składową grafu transmisji.
    """
    teams = data["teams"]
    n = len(teams)
    edges = {team: [] for team in teams}
    known = {team: [] for team in teams}
    for pick in data.get("tv_picks", []):
        a, b = pick["teams"]
        t = pick["round"] - 1
        edges[a].append((b, t % n))
        edges[b].append((a, t % n))
        if pick.get("home") is not None:
            known[pick["home"]].append((t, True))
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            known[rule["team"]].extend((t - 1, field == "home_required") for t in rule["rounds"])

    def assign(root, start):
        positions = {root: start}
        pending = [root]
        while pending:
            club = pending.pop()
            for opponent, t in edges[club]:
                pos = (2 * t - positions[club]) % n
                if opponent in positions:
                    if positions[opponent] != pos:
                        return None
                elif pos in positions.values():
                    return None
                else:
                    positions[opponent] = pos
                    pending.append(opponent)
        return positions

    def compatible(positions, reverse):
        for club, pos in positions.items():
            for t, required in known[club]:
                leg, index = divmod(t, n)
                # Pauza pozostaje pauzą po odwróceniu wszystkich ról.
                host = pos != index and bool(homes[index][pos] ^ reverse ^ leg)
                if host != required:
                    return False
        return True

    domains = {team: set() for team in teams}
    for root in teams:
        if domains[root]:
            continue
        for start in range(n):
            positions = assign(root, start)
            if positions and (compatible(positions, 0) or compatible(positions, 1)):
                for club, pos in positions.items():
                    domains[club].add(pos)
        if not domains[root]:
            return None
    return domains
