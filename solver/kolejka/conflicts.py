# SPDX-License-Identifier: MIT
"""Dowody sprzeczności na podstawie pauz, dostępności rywali i pojemności grup."""

from itertools import combinations


def bye_conflict(data):
    """K4. Czy każdej kolejce da się przydzielić inny pauzujący klub?"""
    teams = data["teams"]
    n = len(teams)
    # W lustrze ta sama drużyna pauzuje w terminach t i t+n.
    # Jedno wymaganie wystarczy do wykluczenia danej pauzy.
    busy = [{} for _ in teams]
    for pick in data.get("tv_picks", []):
        t = (pick["round"] - 1) % n
        for club in pick["teams"]:
            busy[t].setdefault(club, (pick["id"],))
    for rule in data.get("home_required", []):
        for number in rule["rounds"]:
            busy[(number - 1) % n].setdefault(rule["team"], (rule["id"],))

    closed = [{} for _ in range(n * data.get("legs", 1))]
    for rule in data.get("home_forbidden", []):
        for number in rule["rounds"]:
            closed[number - 1].setdefault(rule["team"], rule["id"])

    # Jeżeli obie daty pary lustrzanej są niedostępne, klub musi
    # pauzować. Każdy mecz wymagałby roli gospodarza w jednej z dat.
    for t in range(len(closed) - n):
        for club in teams:
            if club in closed[t] and club in closed[t + n]:
                reason = (closed[t][club], closed[t + n][club])
                for other in teams:
                    if other != club:
                        busy[t].setdefault(other, reason)

    # Każda kolejka wymaga dokładnie n//2 gospodarzy. Gdy zostaje
    # dokładnie tyle otwartych stadionów, żaden z tych klubów nie pauzuje.
    limit = n - n // 2
    for t, blocked in enumerate(closed):
        if len(blocked) > limit:
            return sorted(set(list(blocked.values())[: limit + 1]))
        if len(blocked) == limit:
            reason = tuple(blocked.values())
            for club in teams:
                if club not in blocked:
                    busy[t % n].setdefault(club, reason)

    return matching_conflict(teams, busy)


def matching_conflict(teams, busy):
    """Znajdź skojarzenie kolejek z różnymi opcjami albo zwróć ID blokad."""
    n = len(teams)
    owner = {}

    def augment(t, rounds, clubs):
        rounds.add(t)
        for club in teams:
            if club in busy[t] or club in clubs:
                continue
            clubs.add(club)
            if club not in owner or augment(owner[club], rounds, clubs):
                owner[club] = t
                return True
        return False

    for t in sorted(range(n), key=lambda r: -len(busy[r])):
        if not busy[t]:  # Pozostałe kolejki przyjmą dowolne wolne opcje.
            break
        rounds, clubs = set(), set()
        if not augment(t, rounds, clubs):
            # Każdy osiągalny klub ma już swoją kolejkę. Razem z t
            # jest o jedną kolejkę więcej niż klubów (warunek Halla).
            # Do dowodu wystarczają blokady wszystkich pozostałych klubów.
            ids = {
                rule
                for r in rounds
                for team in teams
                if team not in clubs
                for rule in busy[r][team]
            }
            return sorted(ids)
    return None


def role_exclusions(data, rounds):
    """Sprowadź role do pierwszej rundy. Zakaz gry u siebie pozwala na pauzę."""
    no_home = [{} for _ in range(rounds)]
    no_away = [{} for _ in range(rounds)]
    must_play = [{} for _ in range(rounds)]
    for field in ("home_required", "home_forbidden"):
        required = field == "home_required"
        for rule in data.get(field, []):
            club, key = rule["team"], rule["id"]
            for number in rule["rounds"]:
                leg, t = divmod(number - 1, rounds)
                excluded = no_away if required != bool(leg) else no_home
                excluded[t][club] = key
                if required:
                    must_play[t][club] = key
    return no_home, no_away, must_play


def odd_components(graph):
    """Szukaj świadectwa Tutte'a. Brak świadectwa niczego nie rozstrzyga."""
    # Każda nieparzysta składowa po usunięciu S musi zagrać przynajmniej
    # jeden mecz z S. Każdy klub w S obsłuży tylko jedną taką składową.
    size = len(graph)
    if min(row.bit_count() for row in graph) >= size // 2:
        return None
    full = (1 << size) - 1
    # Kandydaci na S to m.in. wspólni rywale dwóch klubów, które
    # nie mogą zagrać ze sobą. Sam dowód zawsze sprawdza cały graf.
    cuts = {0, *graph}
    # Przy nieregularnych zakazach łącznicy mogą nie mieć wspólnego
    # sąsiada. Sprawdź też grupy o największej liczbie możliwych rywali.
    by_degree = {}
    for i, row in enumerate(graph):
        degree = row.bit_count()
        by_degree[degree] = by_degree.get(degree, 0) | (1 << i)
    prefix = 0
    for degree in sorted(by_degree, reverse=True):
        prefix |= by_degree[degree]
        if 2 * prefix.bit_count() >= size:
            break
        cuts.add(prefix)
    for i, row in enumerate(graph):
        for j in range(i):
            if not (row >> j & 1):
                cuts.add(row & graph[j])
    for removed in sorted(cuts, key=lambda x: (x.bit_count(), x)):
        k = removed.bit_count()
        if 2 * k >= size:
            break
        rest = full ^ removed
        odd = 0
        while rest:
            front = rest & -rest
            parity = 0
            while front:
                bit = front & -front
                rest ^= bit
                parity ^= 1
                front = (front | graph[bit.bit_length() - 1]) & rest
            odd += parity
            if odd > k:
                return removed
            if odd + rest.bit_count() <= k:
                break
    return None


def round_conflict(teams, blocked):
    """K3/K4. Pauzę reprezentuje dodatkowy wierzchołek grafu skojarzeń."""
    clubs = list(teams) + [None] * (len(teams) % 2)
    idx = {club: i for i, club in enumerate(clubs)}
    full = (1 << len(clubs)) - 1
    for t in range(len(clubs) - 1):
        graph = [full ^ (1 << i) for i in range(len(clubs))]
        for i, club in enumerate(teams):
            for rival in blocked[club][t]:
                j = idx[rival]
                graph[i] &= ~(1 << j)
                graph[j] &= ~(1 << i)
        removed = odd_components(graph)
        if removed is not None:
            # Zachowaj wszystkie powody blokad poza S. Usunięcie ograniczeń
            # dotyczących wyłącznie S nie zmienia grafu po skasowaniu S.
            return sorted(
                {
                    key
                    for i, club in enumerate(teams)
                    if not (removed >> i & 1)
                    for rival, reason in blocked[club][t].items()
                    if not (removed >> idx[rival] & 1)
                    for key in reason
                }
            )
    return None


def opponent_conflict(data):
    """Czy każdy klub osobno może przypisać kolejkom wszystkich rywali i pauzę?"""
    teams = data["teams"]
    n = len(teams)
    rounds = n - 1 + n % 2
    rivals = {a: [b for b in teams if b != a] + [None] * (n % 2) for a in teams}
    blocked = {a: [{} for _ in range(rounds)] for a in teams}

    def ban(a, b, t, reason):
        blocked[a][t].setdefault(b, reason)
        blocked[b][t].setdefault(a, reason)

    for rule in data.get("forbidden_match", []):
        a, b = rule["teams"]
        for number in rule["rounds"]:
            ban(a, b, (number - 1) % rounds, (rule["id"],))
    for pick in data.get("tv_picks", []):
        t = (pick["round"] - 1) % rounds
        a, b = pick["teams"]
        for club, other in ((a, b), (b, a)):
            for rival in rivals[club]:
                if rival != other:
                    blocked[club][t].setdefault(rival, (pick["id"],))
                    if rival is not None:
                        blocked[rival][t].setdefault(club, (pick["id"],))

    no_home, no_away, must_play = role_exclusions(data, rounds)
    if n % 2:
        for t, row in enumerate(must_play):
            for club, key in row.items():
                blocked[club][t].setdefault(None, (key,))
    for t, (home, away) in enumerate(zip(no_home, no_away)):
        for group in (home, away):
            for a, b in combinations(group, 2):
                ban(a, b, t, (group[a], group[b]))
        for a in home:
            if a not in away:
                continue
            for b in teams:
                if b != a:
                    ban(a, b, t, (home[a], away[a]))

    for a in teams:
        conflict = matching_conflict(rivals[a], blocked[a])
        if conflict:
            return conflict
    return round_conflict(teams, blocked)


def overfull_conflict(data, blocks=None):
    """Czy w pewnym zbiorze kolejek trzeba rozegrać za wiele meczów grupy?"""
    n = len(data["teams"])
    rounds = n - 1 + n % 2
    all_dates = (1 << rounds) - 1
    allowed, reasons = {}, {}
    for field in ("forbidden_match", "tv_picks"):
        for rule in data.get(field, []):
            pair = tuple(sorted(rule["teams"]))
            mask = allowed.get(pair, all_dates)
            if field == "tv_picks":
                mask &= 1 << ((rule["round"] - 1) % rounds)
            else:
                for t in rule["rounds"]:
                    mask &= ~(1 << ((t - 1) % rounds))
            allowed[pair] = mask
            reasons.setdefault(pair, []).append(rule["id"])

    # Pary tej samej grupy mogą mieć różne pojedyncze wykluczenia.
    # Ich wspólny zbiór kolejek często widać dopiero po zebraniu
    # dopuszczalnych terminów wszystkich ograniczonych meczów klubu.
    windows = set(allowed.values())
    by_club = {}
    for pair, mask in allowed.items():
        for club in pair:
            by_club[club] = by_club.get(club, 0) | mask
    windows.update(by_club.values())
    for dates in sorted(windows):
        q = dates.bit_count()
        # Dla s <= q klubów nawet komplet s(s-1)/2 par mieści się
        # w q kolejkach pod względem samej liczby meczów.
        if len(allowed) < q * (q // 2):
            continue
        graph = {}
        for (a, b), mask in allowed.items():
            if mask & ~dates == 0:
                graph.setdefault(a, set()).add(b)
                graph.setdefault(b, set()).add(a)
        # Usuń luźno powiązane kluby, by nie zasłaniały ciasnej grupy.
        # Tylko jawna nierówność poniżej rozstrzyga niewykonalność.
        queue = [a for a in graph if len(graph[a]) <= q // 2]
        while queue:
            a = queue.pop()
            for b in graph.pop(a):
                graph[b].remove(a)
                if len(graph[b]) == q // 2:
                    queue.append(b)
        while graph:
            first = next(iter(graph))
            group, stack = {first}, [first]
            degree = 0
            while stack:
                row = graph.pop(stack.pop())
                degree += len(row)
                stack.extend(row - group)
                group.update(row)
            half = (n + 1) // 2
            if (
                blocks is not None
                and q == half - 1 + half % 2
                and q <= len(group) <= half
                and degree == len(group) * (len(group) - 1)
            ):
                blocks.append((group, dates))
            if degree // 2 > q * (len(group) // 2):
                return sorted(
                    {
                        key
                        for (a, b), mask in allowed.items()
                        if a in group and b in group and mask & ~dates == 0
                        for key in reasons[a, b]
                    }
                )
    if blocks is not None and not blocks:
        # Już część par ograniczonych do tych samych terminów może
        # wskazać grupę. To tylko kandydat do konstrukcji, bez wniosków
        # o sprzeczności pozostałych układów.
        half = (n + 1) // 2
        q = half - 1 + half % 2
        clusters = {}
        for pair, mask in allowed.items():
            if mask.bit_count() == q and q >= 3:
                clusters.setdefault(mask, []).append(pair)
        for mask in sorted(clusters, key=lambda m: (-len(clusters[m]), m)):
            if len(clusters[mask]) >= 3:
                group = set().union(*clusters[mask])
                if len(group) <= half:
                    blocks.append((group, mask))
                    break
    return None


def group_conflict(data):
    """K4. Czy grupa musi zagrać więcej spotkań wewnętrznych niż ma par?"""
    teams = set(data["teams"])
    n = len(teams)
    fixed = [{} for _ in range(n)]
    for pick in data.get("tv_picks", []):
        # Obie transmisje lustrzanej pary zajmują tylko jeden mecz w rundzie.
        fixed[(pick["round"] - 1) % n].setdefault(frozenset(pick["teams"]), pick["id"])

    # Dodatkowe transmisje wewnątrz grupy mogą ukryć ją w każdej
    # pojedynczej kolejce. Sprawdzamy też kluby rzadziej pokazywane w TV.
    groups = []
    appearances = {team: 0 for team in teams}
    for row in fixed:
        if row:
            free = teams.difference(*row)
            groups.append(frozenset(free))
            for team in teams - free:
                appearances[team] += 1
    for limit in sorted(set(appearances.values()))[:-1]:
        groups.append(frozenset(team for team in teams if appearances[team] <= limit))

    for group in dict.fromkeys(groups):
        m = len(group)
        needed = 0
        ids = []
        for games in fixed:
            outside = [key for pair, key in games.items() if pair.isdisjoint(group)]
            # Jeden mecz obsługuje jednego członka grupy, wewnętrzny dwóch.
            needed += max(0, m - n // 2 + len(outside))
            ids.extend(outside)
        # Każdy z m klubów raz pauzuje i może spotkać każdy inny tylko raz.
        if needed - m > m * (m - 1) // 2:
            return sorted(ids)
    return None
