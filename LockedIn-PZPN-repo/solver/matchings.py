# SPDX-License-Identifier: MIT
"""K4. Skojarzenia doskonałe przy ograniczonej dostępności terminów."""
from itertools import combinations
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .bye_dates import balanced_byes
from .model import SUCCESS, engine, worker_count
from .orientation import orient_dates


def matching_layers(n, pairs, banned, until):
    """Graf przejść DP skojarzeń doskonałych dla n kolejek z pauzami."""
    import numpy as np

    index = {(a, b): k for k, pair in enumerate(pairs) for a, b in (pair, pair[::-1])}
    layers = [[] for _ in range((n+1)//2)]
    sizes = [0]*(len(layers)+1)
    transitions = 0

    def visit(mask, level):
        nonlocal transitions
        if mask in cache:
            return cache[mask]
        # Każde skojarzenie powstaje dokładnie raz. Zaczynamy od klubu
        # z najmniejszą liczbą rywali w pozostałym podzbiorze.
        left = mask
        low = n+1
        while left:
            bit = left & -left
            left -= bit
            i = bit.bit_length()-1
            available = adj[i] & mask
            size = available.bit_count()
            if size < low:
                low, node, choices = size, i, available
                # Jedyny rywal jest wymuszony. Jeśli inny klub nie ma
                # rywala, wyjdzie to przy sprawdzaniu reszty skojarzenia.
                if size <= 1:
                    break
        here = -1
        while choices:
            bit = choices & -choices
            choices -= bit
            sub = visit(mask ^ (1 << node) ^ bit, level-1)
            if sub < 0:
                continue
            if here < 0:
                here = sizes[level]
                sizes[level] += 1
            pair = index[node, bit.bit_length()-1]
            layers[level-1].append((here, sub, t*len(pairs)+pair))
            transitions += 1
        cache[mask] = here
        if len(cache) % 512 == 0 and (transitions > 300000 or monotonic() >= until):
            raise TimeoutError
        return here

    for t in range(n):
        adj = [0]*(n+1)
        for (a, b), ban in zip(pairs, banned):
            if t not in ban:
                adj[a] |= 1 << b
                adj[b] |= 1 << a
        cache = {0: t}
        if visit((1 << (n+1))-1, len(layers)) < 0 or monotonic() >= until:
            return None
    # NumPy używa intp do indeksowania. Konwersję wykonujemy raz,
    # ponieważ każdą warstwę odczytujemy wielokrotnie przy zmianie wag.
    return [np.asarray(layer, dtype=np.intp).T.copy() for layer in layers]


def matching_marginals(n, layers, weights):
    """Prawdopodobieństwo każdej pary w ważonym skojarzeniu danej kolejki."""
    import numpy as np

    # Od liści do korzenia sumujemy iloczyny wag w każdej gałęzi.
    mass = [np.ones(n)]
    for parent, child, edge in layers:
        mass.append(np.bincount(parent, mass[-1][child]*weights[edge]))
    # W drodze powrotnej liczymy udział wszystkich ścieżek przez krawędź.
    flow = 1/mass.pop()
    result = np.zeros_like(weights)
    for parent, child, edge in reversed(layers):
        prefix = flow[parent]
        result += np.bincount(edge, prefix*mass.pop()[child], minlength=weights.size)
        flow = np.bincount(child, prefix*weights[edge])
    return result * weights


def matching_support(n, pairs, layers, until):
    """Policz skojarzenia zawierające pojedyncze mecze i pary meczów."""
    size = len(pairs)
    # Od korzenia do liści. Każda ścieżka w grafie jednej kolejki
    # odpowiada jednemu skojarzeniu. Zbieramy też używane w niej mecze.
    prefix = [1] * n
    levels = []
    matches = [set() for _ in range(n)]
    for layer in reversed(layers):
        if monotonic() >= until:
            return None
        parent, child, edge = layer.tolist()
        levels.append((prefix, parent, child, edge))
        counts = [0] * (1 + max(child))
        for i, j in zip(parent, child):
            counts[j] += prefix[i]
        prefix = counts
        for e in set(edge):
            t, k = divmod(e, size)
            matches[t].add(k)

    # Na liściach prefix[t] to liczba wszystkich skojarzeń kolejki t.
    # Żaden licznik meczów nie przekroczy tego ograniczenia. Możemy
    # więc dodawać całe wiersze jako liczby całkowite bez przeniesień
    # pomiędzy polami. Każda kolejka ma własną numerację pól.
    width = max(prefix).bit_length()
    mask = (1 << width) - 1
    shift = [0] * (n * size)
    for t, row in enumerate(matches):
        for index, k in enumerate(row):
            shift[t * size + k] = index * width

    # Od liści do korzenia. suffix[j] zawiera liczniki meczów we
    # wszystkich dokończeniach ścieżki od węzła j. Każdy prefiks
    # dochodzący do i można połączyć z każdym takim dokończeniem.
    totals = [1] * n
    suffix = [0] * n
    joint = [0] * (n * size)
    for prefix, parent, child, edge in reversed(levels):
        if monotonic() >= until:
            return None
        sums = [0] * len(prefix)
        rows = [0] * len(prefix)
        for i, j, e in zip(parent, child, edge):
            sums[i] += totals[j]
            rows[i] += suffix[j] + (totals[j] << shift[e])
            joint[e] += prefix[i] * suffix[j]
        totals, suffix = sums, rows

    # Ten sam mecz może występować przed lub po drugim na różnych
    # ścieżkach. Obie kolejności składają się na jeden licznik pary.
    singles = [{} for _ in range(n)]
    together = [{} for _ in range(n)]
    for t, row in enumerate(matches):
        if monotonic() >= until:
            return None
        for k in row:
            e = t * size + k
            singles[t][k] = (suffix[t] >> shift[e]) & mask
            for other in row:
                count = (joint[e] >> shift[t * size + other]) & mask
                if count:
                    key = (k, other) if k < other else (other, k)
                    together[t][key] = together[t].get(key, 0) + count
    return singles, together


def supported_dates(n, pairs, layers, until):
    """Wykorzystaj wykluczenia i implikacje między parami w tej samej kolejce."""
    stats = matching_support(n, pairs, layers, until)
    if not stats:
        return None
    model = cp.CpModel()
    played = [[] for _ in pairs]
    for t, (counts, joint) in enumerate(zip(*stats)):
        if monotonic() >= until:
            return None
        slots = [[] for _ in range(n+1)]
        group = {}
        for k in sorted(counts):
            # Mecze obecne zawsze razem mogą użyć jednej zmiennej.
            for other, v in group.items():
                if counts[k] == counts[other] == joint.get((other, k), 0):
                    break
            else:
                v = model.new_bool_var("")
                group[k] = v
            played[k].append((t, v))
            for i in pairs[k]:
                slots[i].append(v)
        for row in slots:
            model.add_exactly_one(row)
        for (k, a), (j, b) in combinations(group.items(), 2):
            both = joint.get((k, j), 0)
            if not both:
                model.add_bool_or([~a, ~b])
            elif both == counts[k]:
                model.add_implication(a, b)
            elif both == counts[j]:
                model.add_implication(b, a)
    for row in played:
        model.add_exactly_one([v for _, v in row])
    probe = search_dates(model, until)
    if probe is None:
        return None
    return [next(t for t, v in row if probe.value(v)) for row in played]


def search_dates(model, until):
    """Przeszukaj te same daty dwiema strategiami CP-SAT.

    Obie próby mają wspólny termin końcowy. Druga wyłącza upraszczanie
    SAT w trakcie wyszukiwania i blokowanie restartów.
    """
    from threading import Event, Thread

    primary = engine(until - monotonic())
    primary.parameters.cp_model_probing_level = 0

    def solve(probe, problem):
        remaining = until - monotonic()
        if remaining <= 0:
            return None
        probe.parameters.max_time_in_seconds = remaining
        return probe.solve(problem)

    if until - monotonic() < 1 or worker_count(2) == 1:
        return primary if solve(primary, model) in SUCCESS else None

    alternate = engine(until - monotonic())
    alternate.parameters.cp_model_probing_level = 0
    alternate.parameters.use_sat_inprocessing = False
    alternate.parameters.use_blocking_restart = False
    alternate_model = model.clone()
    done = Event()
    result = None

    def run_alternate():
        nonlocal result
        if not done.is_set():
            result = solve(alternate, alternate_model)
            if result in SUCCESS or result == cp.INFEASIBLE:
                while not done.is_set():
                    primary.stop_search()
                    done.wait(0.02)

    thread = Thread(target=run_alternate)
    try:
        thread.start()
    except RuntimeError:
        # Przy braku zasobów na dodatkowy wątek zostaje zwykłe wyszukiwanie.
        return primary if solve(primary, model) in SUCCESS else None
    try:
        status = solve(primary, model)
    finally:
        done.set()
        # Zatrzymanie tuż przed wejściem drugiej próby do solve może
        # nie dotrzeć do CP-SAT. Ponów je, jeśli wątek jeszcze pracuje.
        while thread.is_alive():
            alternate.stop_search()
            thread.join(0.02)
    if status in SUCCESS:
        return primary
    return alternate if result in SUCCESS else None


def restricted_schedule(data, until):
    """K4. Uzgodnij skojarzenia kolejek, gdy pary mają mało dostępnych dat."""
    teams = data["teams"]
    n = len(teams)
    if n % 2 == 0 or n > 25:
        return None
    blocked = {}
    for rule in data.get("forbidden_match", []):
        blocked.setdefault(frozenset(rule["teams"]), set()).update(
            (t-1) % n for t in rule["rounds"])
    names = teams + [None]
    pairs = list(combinations(range(n+1), 2))
    # Oszacuj wolne daty, zanim nałożymy dodatkowe
    # warunki na jeden z planów (transmisje, stadiony).
    byes = None
    # W większej lidze ta próba zużywała czas potrzebny na ważenie.
    if n <= 17 and until - monotonic() > 1:
        raw = [blocked.get(frozenset((names[i], names[j])), ()) for i, j in pairs]
        byes = balanced_byes(n, pairs, raw, until)

    for pick in data.get("tv_picks", []):
        blocked.setdefault(frozenset(pick["teams"]), set()).update(
            t for t in range(n) if t != (pick["round"]-1) % n)
    restrict_stadium_dates(data, blocked)
    # Ostatni wierzchołek reprezentuje pauzę. Przy wyborze metody
    # liczymy tylko terminy rzeczywistych spotkań.
    banned = [blocked.get(frozenset((names[a], names[b])), ()) for a, b in pairs]
    available = sum(n - len(ban) for (_, b), ban in zip(pairs, banned) if b != n)
    if available > 5 * (n * (n-1) // 2):
        return None

    def finish(dates, deadline):
        if len({(t, i) for t, pair in zip(dates, pairs) for i in pair}) != n*(n+1):
            return None
        plan = [dict(round=t+1, home=names[a], away=names[b])
                for t, (a, b) in zip(dates, pairs) if b != n]
        result = orient_dates(data, plan, deadline)
        if result:
            try:
                validate(data, result)
            except ValueError:
                return None
        return result

    if byes:
        # Zawężenie jest próbne. Zostaw czas na pełne listy terminów.
        now = monotonic()
        trial_end = now + min(5.0, 0.4 * (until - now))
        dates = try_byes(n, pairs, banned, byes, trial_end)
        if dates and monotonic() < trial_end:
            result = finish(dates, trial_end)
            if result:
                return result

    try:
        layers = matching_layers(n, pairs, banned, until)
    except TimeoutError:
        return None
    if not layers:
        return None

    dates = likely_dates(n, pairs, layers, until)
    if dates:
        result = finish(dates, until)
        if result:
            return result
    if until - monotonic() > 0.1:
        dates = supported_dates(n, pairs, layers, until)
        if dates:
            return finish(dates, until)
    return None


def likely_dates(n, pairs, layers, until):
    """Szukaj zgodnych dat przez ważenie skojarzeń, zostawiając czas CP-SAT."""
    import numpy as np

    size = n * len(pairs)
    rng = np.random.default_rng(42)
    start = monotonic()
    # W największej lidze jedna iteracja jest droższa. Dajemy próbie
    # z cyklicznym tłumieniem czas, zanim wyróżnimy konkretne daty.
    if n >= 25:
        restart_until = start + min(9.0, 0.80 * (until-start))
        long_steps = 450
        attempts = ["initial", "cyclic", "preferred", "preferred"]
    else:
        restart_until = start + min(1.8, 0.16 * (until-start))
        long_steps = 250
        attempts = ["initial", "preferred", "preferred", "cyclic"]

    choices = iter(())
    for attempt in attempts + ["random"] * 5:
        if attempt != "initial" and monotonic() >= restart_until:
            return None
        short = attempt in ("initial", "preferred")
        preferred = next(choices, None) if attempt == "preferred" else None
        weights = np.exp(rng.normal(0, 1.25, size)) if attempt == "random" else np.ones(size)
        if preferred is not None:
            # Kolejne bloki wag odpowiadają kolejnym kolejkom.
            # Zmniejsz wagę innych terminów tej samej pary.
            pair = preferred % len(pairs)
            weights[pair::len(pairs)] = 1e-8
            weights[preferred] = 1e8

        for step in range(80 if short else long_steps):
            # Pierwsze 60 iteracji dostaje czas nawet w dużej lidze.
            deadline = until if attempt == "initial" and step < 60 else restart_until
            if monotonic() >= deadline:
                return None
            q = matching_marginals(n, layers, weights).reshape(n, -1)
            if q.max(axis=0).min() > 0.5:
                # Dwie pary z tym samym klubem w tej samej kolejce nie mogą
                # mieć jednocześnie udziału ponad połowę. Sprawdź też pokrycie
                # jawnie przed przekazaniem dat do modelu ustalającego role.
                return q.argmax(axis=0).tolist()
            # Propagacja przekonań. Każda para wybiera dokładnie jedną datę.
            # Usuń wpływ starej wagi i zsumuj szanse w pozostałych kolejkach.
            odds = q / np.maximum(1e-10, 1-q) / weights.reshape(n, -1)
            others = (odds.sum(axis=0)-odds).ravel()
            others = np.maximum(1e-10, others)
            # Średnia geometryczna starej wagi i nowej propozycji 1/others.
            # W długim przebiegu co 50 kroków zwiększamy od początku
            # wpływ propozycji, żeby wyjść z powtarzających się układów.
            if short:
                weights = np.sqrt(weights / others)
            else:
                alpha = 0.35 + 0.55 * (step % 50) / 50
                weights = weights**(1-alpha) / others**alpha
            if preferred is not None:
                weights[preferred] *= 1e6
            np.clip(weights, 1e-10, 1e10, out=weights)
        if attempt == "initial":
            # Najpierw rozstrzygaj wybory najbliższe progowi 1/2.
            choices = iter(np.argsort(np.abs(q.ravel() - 0.5)))
    return None


def restrict_stadium_dates(data, blocked):
    """Usuń daty, w których oba kluby mogłyby grać tylko w tej samej roli.

    Przy pauzie żaden klub nie jest gospodarzem. Zakaz gry u siebie
    dopuszcza więc pauzę, a wymóg gry u siebie ją wyklucza.
    """
    n = len(data["teams"])
    home = [set() for _ in range(n)]
    away = [set() for _ in range(n)]
    for field in ("home_required", "home_forbidden"):
        required = field == "home_required"
        for rule in data.get(field, []):
            club = rule["team"]
            for number in rule["rounds"]:
                leg, t = divmod(number - 1, n)
                # Wiosenny gospodarz jesienią jest gościem i odwrotnie.
                plays_home = required if leg == 0 else not required
                roles = home if plays_home else away
                roles[t].add(club)
                if required:
                    blocked.setdefault(frozenset((club, None)), set()).add(t)

    for t in range(n):
        for clubs in (home[t], away[t]):
            for pair in combinations(clubs, 2):
                blocked.setdefault(frozenset(pair), set()).add(t)


def try_byes(n, pairs, banned, byes, until):
    """Przetestuj proponowane pauzy bez modyfikowania pełnych list dat."""
    trial = []
    for (i, j), ban in zip(pairs, banned):
        if j == n:
            ban = set(ban) | {t for t in range(n) if (i, t) not in byes}
        trial.append(ban)
    try:
        layers = matching_layers(n, pairs, trial, until)
    except TimeoutError:
        return None
    if not layers:
        return None
    return supported_dates(n, pairs, layers, until)
