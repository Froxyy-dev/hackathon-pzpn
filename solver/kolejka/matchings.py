# SPDX-License-Identifier: MIT
"""K4. Skojarzenia doskonałe przy ograniczonej dostępności terminów."""

from itertools import combinations
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .bye_dates import balanced_byes, prefer_byes
from .forced_dates import propagate_dates
from .matching_dp import compact_layers, matching_layers, matching_marginals, matching_support
from .model import SUCCESS, engine, worker_count
from .orientation import orient_dates
from .role_weights import streak_preferences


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
        slots = [[] for _ in range(n + 1)]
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
            (t - 1) % n for t in rule["rounds"]
        )
    names = teams + [None]
    pairs = list(combinations(range(n + 1), 2))
    # Oszacuj wolne daty, zanim nałożymy dodatkowe
    # warunki na jeden z planów (transmisje, stadiony).
    byes = None
    if until - monotonic() > 1:
        raw = [blocked.get(frozenset((names[i], names[j])), ()) for i, j in pairs]
        byes = balanced_byes(n, pairs, raw, until)

    for pick in data.get("tv_picks", []):
        blocked.setdefault(frozenset(pick["teams"]), set()).update(
            t for t in range(n) if t != (pick["round"] - 1) % n
        )
    restrict_stadium_dates(data, blocked)
    # Ostatni wierzchołek reprezentuje pauzę. Przy wyborze metody
    # liczymy tylko terminy rzeczywistych spotkań.
    banned = [blocked.get(frozenset((names[a], names[b])), ()) for a, b in pairs]
    available = sum(n - len(ban) for (_, b), ban in zip(pairs, banned) if b != n)
    if available > 5 * (n * (n - 1) // 2):
        return None

    def finish(dates, deadline):
        if len({(t, i) for t, pair in zip(dates, pairs) for i in pair}) != n * (n + 1):
            return None
        plan = [
            dict(round=t + 1, home=names[a], away=names[b])
            for t, (a, b) in zip(dates, pairs)
            if b != n
        ]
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
        if n <= 17:
            trial_end = now + min(5.0, 0.4 * (until - now))
        else:
            trial_end = now + min(8.0, 0.6 * (until - now))
        dates = try_byes(n, pairs, banned, byes, trial_end, data=data)
        if dates and monotonic() < trial_end:
            result = finish(dates, trial_end)
            if result:
                return result

    try:
        if n >= 19 and not byes:
            banned = propagate_dates(n, pairs, banned, until)
            if banned is None:
                return None
        layers = matching_layers(n, pairs, banned, until)
    except TimeoutError:
        return None
    if not layers:
        return None

    # Gdy nie udało się oszacować pauz, pełne listy dat to pierwsza
    # okazja do uwzględnienia stadionów i serii. Na dużym grafie
    # sprawdzamy tylko jeden wariant serii z preferencją wyjazdu.
    preferences = streaks = ()
    if not byes and n >= 25:
        preferences = stadium_preferences(data, pairs, layers)[:2]
        streaks = streak_preferences(data, pairs)[:1]
    dates = likely_dates(n, pairs, layers, until, preferences=preferences, streaks=streaks)
    if dates:
        result = finish(dates, until)
        if result:
            return result
    if until - monotonic() > 0.1:
        dates = supported_dates(n, pairs, layers, until)
        if dates:
            return finish(dates, until)
    return None


def likely_dates(n, pairs, layers, until, *, preferences=(), streaks=()):
    """Szukaj zgodnych dat przez ważenie skojarzeń, zostawiając czas CP-SAT."""
    import numpy as np

    size = n * len(pairs)
    # W dużych ligach większość z n terminów każdej pary jest niedostępna.
    # Dla nieaktywnych dat udział pozostaje zerem we wszystkich iteracjach.
    active = slice(None)
    if n >= 19 and layers:
        active, layers = compact_layers(size, layers)
    shares = np.zeros(size)
    rng = np.random.default_rng(42)
    perturbation = None
    start = monotonic()
    if n >= 25:
        restart_until = start + min(9.0, 0.80 * (until - start))
        long_steps = 450
    else:
        restart_until = start + min(1.8, 0.16 * (until - start))
        long_steps = 250

    choices = iter(())
    retries = []
    for attempt, bias in date_trials(n, preferences, streaks, retries):
        if attempt != "initial" and monotonic() >= restart_until:
            return None
        short = attempt not in ("random", "cyclic")
        preferred = next(choices, None) if attempt == "preferred" else None
        if attempt == "random":
            perturbation = rng.normal(0, 1.25, size)
            weights = np.exp(perturbation)
        elif attempt == "perturbed":
            weights = np.exp(perturbation)
        elif attempt == "stronger":
            weights = np.exp(2 * perturbation)
        else:
            weights = np.ones(size)
        if preferred is not None:
            # Kolejne bloki wag odpowiadają kolejnym kolejkom.
            # Zmniejsz wagę innych terminów tej samej pary.
            pair = preferred % len(pairs)
            weights[pair :: len(pairs)] = 1e-8
            weights[preferred] = 1e8

        previous = None
        for step in range(80 if short else long_steps):
            # Pierwsze 60 iteracji dostaje czas nawet w dużej lidze.
            deadline = until if attempt == "initial" and step < 60 else restart_until
            if monotonic() >= deadline:
                return None
            # Preferencja dotyczy skojarzenia. W ilorazie poniżej
            # usuwamy wyłącznie wiadomość od pary, zachowując preferencję.
            local = weights if bias is None else weights * bias
            shares[active] = matching_marginals(n, layers, local[active])
            q = shares.reshape(n, -1)
            if q.max(axis=0).min() > 0.5:
                # Dwie pary z tym samym klubem w tej samej kolejce nie mogą
                # mieć jednocześnie udziału ponad połowę. Sprawdź też pokrycie
                # jawnie przed przekazaniem dat do modelu ustalającego role.
                return q.argmax(axis=0).tolist()
            # Jeśli udziały pozostają ułamkowe i praktycznie nie zmieniły
            # się przez cały cykl tłumienia, przejdź do kolejnej próby.
            if not short and n >= 25 and (step + 1) % 50 == 0:
                if previous is not None and np.max(np.abs(shares - previous)) < 1e-6:
                    break
                previous = shares.copy()
            # Wczesne rozkłady pauz zachowujemy przed kolejnymi zmianami
            # wag. Użyjemy ich dopiero po zwykłych próbach wyboru dat.
            if attempt == "streaks" and step in (5, 11):
                for candidate in prefer_byes(pairs, q, bias):
                    if not any(np.array_equal(candidate, old) for old in retries):
                        retries.append(candidate)
            # Propagacja przekonań. Każda para wybiera dokładnie jedną datę.
            # Usuń wpływ starej wagi i zsumuj szanse w pozostałych kolejkach.
            odds = q / np.maximum(1e-10, 1 - q) / weights.reshape(n, -1)
            others = (odds.sum(axis=0) - odds).ravel()
            others = np.maximum(1e-10, others)
            # Średnia geometryczna starej wagi i nowej propozycji 1/others.
            # W długim przebiegu co 50 kroków zwiększamy od początku
            # wpływ propozycji, żeby wyjść z powtarzających się układów.
            if short:
                weights = np.sqrt(weights / others)
            else:
                alpha = 0.35 + 0.55 * (step % 50) / 50
                weights = weights ** (1 - alpha) / others**alpha
            if preferred is not None:
                weights[preferred] *= 1e6
            np.clip(weights, 1e-10, 1e10, out=weights)
        if attempt == "initial":
            # Najpierw rozstrzygaj wybory najbliższe progowi 1/2.
            choices = iter(np.argsort(np.abs(q.ravel() - 0.5)))
    return None


def date_trials(n, preferences, streaks, retries):
    """Próby z wagami. Listę pauz uzupełniamy w trakcie prób z seriami."""
    yield "initial", None
    for bias in preferences:
        yield "stadiums", bias
    for bias in streaks:
        yield "streaks", bias
    # Przy 25 klubach sprawdzamy cykliczne tłumienie wcześniej,
    # ponieważ droższe iteracje mogą wyczerpać budżet tej metody.
    if n >= 25:
        yield "cyclic", None
    yield "preferred", None
    yield "preferred", None
    if n < 25:
        yield "cyclic", None
    yield "random", None
    for bias in retries:
        yield "byes", bias
    # Ta sama zmiana wag startowych pozwala porównać różne preferencje
    # ról bez zmiany kolejnych losowań w próbach neutralnych.
    if streaks:
        for mode in ("perturbed", "stronger"):
            for bias in (*preferences[:1], *streaks):
                yield mode, bias
    for _ in range(4):
        yield "random", None


def restrict_stadium_dates(data, blocked):
    """Usuń daty, w których oba kluby mogłyby grać tylko w tej samej roli.

    Przy pauzie żaden klub nie jest gospodarzem. Zakaz gry u siebie
    dopuszcza więc pauzę, a wymóg gry u siebie ją wyklucza.
    """
    n = len(data["teams"])
    rounds = n - 1 + n % 2
    home = [set() for _ in range(rounds)]
    away = [set() for _ in range(rounds)]
    for field in ("home_required", "home_forbidden"):
        required = field == "home_required"
        for rule in data.get(field, []):
            club = rule["team"]
            for number in rule["rounds"]:
                leg, t = divmod(number - 1, rounds)
                # Wiosenny gospodarz jesienią jest gościem i odwrotnie.
                plays_home = required if leg == 0 else not required
                roles = home if plays_home else away
                roles[t].add(club)
                if required and n % 2:
                    blocked.setdefault(frozenset((club, None)), set()).add(t)

    for t in range(rounds):
        for clubs in (home[t], away[t]):
            for pair in combinations(clubs, 2):
                blocked.setdefault(frozenset(pair), set()).add(t)


def try_byes(n, pairs, banned, byes, until, *, data=None):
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
    # W większych ligach najpierw ważymy skojarzenia, bo sam CP-SAT
    # rzadko uzgadnia wszystkie kolejki w czasie tej próby.
    if n > 17:
        preferences = stadium_preferences(data, pairs, layers) if data else ()
        streaks = streak_preferences(data, pairs) if data and n >= 25 else ()
        dates = likely_dates(n, pairs, layers, until, preferences=preferences, streaks=streaks)
        if dates:
            return dates
    return supported_dates(n, pairs, layers, until)


def stadium_preferences(data, pairs, layers):
    """Zmieniaj wagi meczów i pauz wyłącznie w dostępnych skojarzeniach."""
    import numpy as np

    if not data.get("home_forbidden"):
        return ()
    clubs = {name: i for i, name in enumerate(data["teams"])}
    n = len(clubs)
    # Ostatnia kolumna to fikcyjny przeciwnik reprezentujący pauzę.
    fixed = np.zeros((n, n + 1), dtype=bool)
    for field in ("home_forbidden", "home_required"):
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                fixed[(day - 1) % n, clubs[rule["team"]]] = True

    # Ten sam mecz może występować w wielu gałęziach grafu kolejki.
    # Interesuje nas, czy występuje w przynajmniej jednej z nich.
    active = np.zeros(n * len(pairs), dtype=bool)
    for _, _, edges in layers:
        active[edges] = True
    active = active.reshape(n, -1)

    a, b = np.asarray(pairs).T
    # Wymóg gry u siebie wyklucza pauzę już w restrict_stadium_dates.
    # Przy zakazie klub może wyjechać albo pauzować.
    bye = active & fixed[:, a] & (b == n)
    # Pozostałe mecze dwóch klubów z ustalonymi rolami mają zgodne role.
    paired = active & fixed[:, a] & fixed[:, b]
    if not paired.any():
        return (np.where(bye, 0.05, 1.0).ravel(),) if bye.any() else ()
    pair_weights = np.where(paired, 2.0, 1.0)
    if not bye.any():
        return (pair_weights.ravel(),)

    # Zakaz gry u siebie może również wynikać z zaplanowanej pauzy.
    # Po dwóch próbach preferujących wyjazd sprawdzamy neutralną pauzę,
    # a następnie słabszą preferencję wyjazdu i preferencję pauzy.
    return (
        np.where(bye, 0.05, pair_weights).ravel(),
        np.where(bye, 0.05, 1.0).ravel(),
        pair_weights.ravel(),
        np.where(bye, 0.5, pair_weights).ravel(),
        np.where(bye, 2.0, pair_weights).ravel(),
    )
