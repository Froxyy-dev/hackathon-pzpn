# SPDX-License-Identifier: MIT
"""Pierwszy terminarz K3 w pełnym modelu CP-SAT."""

from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .bounds import forced_breaks, repeated_endpoints
from .model import SUCCESS, engine
from .quality import Quality


class K3Quality(Quality):
    """Próby uruchamiane przez planning.solve_k3.

    Każda próba dokłada ograniczenia do kopii modelu. Metoda consider
    sprawdza znaleziony plan i zachowuje go do dalszej optymalizacji.
    """

    def alternating_block(self):
        """Szukaj n/2 kolejek o wspólnej naprzemienności wszystkich klubów."""
        x = self.x
        half = x.n // 2
        fixed = self.fixed_phases()
        picks = [
            ((p["round"] - 1) % x.r, *map(x.idx.get, p["teams"])) for p in x.d.get("tv_picks", [])
        ]
        for start in range(x.r - half + 1):
            stop = start + half
            # Przy braku przerw faza klubu w całym przedziale jest stała.
            known = [{v for t, v in row if start <= t < stop} for row in fixed]
            if any(len(values) > 1 for values in known):
                continue
            edges = [[] for _ in x.names]
            for t, i, j in picks:
                if start <= t < stop:
                    edges[i].append(j)
                    edges[j].append(i)
            # Mecz TV łączy kluby o przeciwnych fazach.
            roles = [None] * x.n
            stack = [(i, v) for i, values in enumerate(known) for v in values]
            while stack:
                i, v = stack.pop()
                if roles[i] is None:
                    roles[i] = v
                    stack.extend((j, 1 - v) for j in edges[i])
                elif roles[i] != v:
                    break
            else:
                if roles.count(0) == roles.count(1) == half:
                    return start, roles
        return None

    def block_start(self, until, bounds):
        """Sprawdź układ dwugrupowy w osobnym modelu ze wszystkimi regułami."""
        x = self.x
        block = self.alternating_block()
        if block is None:
            return False
        start, roles = block
        stop = start + x.n // 2
        model = x.model.clone()
        for i, phase in enumerate(roles):
            for t in range(start, stop):
                model.add(x.h[i][t] == (phase + t) % 2)
        # Każdy ma dokładnie n/2 możliwych rywali w tym przedziale.
        # Bez powtórzeń musi spotkać wszystkich z przeciwnej grupy.
        for i, j in x.pairs:
            if roles[i] != roles[j]:
                model.add_exactly_one(x.meet[i, j][start:stop])
        outside = []
        for row, bound in zip(self.first, bounds):
            model.add(sum(row) <= max(2, bound))
            # Pomijamy też obie granice bloku. Pułap n-4 to próba
            # uzyskania małej liczby przerw w pozostałych kolejkach.
            count = sum(row[: max(0, start - 1)]) + sum(row[stop:])
            model.add(count <= 1)
            outside.append(count)
        model.add(sum(outside) <= x.n - 4)
        model.minimize(sum(self.counts))
        if monotonic() >= until:
            return False
        solver = engine(until - monotonic())
        solver.parameters.cp_model_probing_level = 0
        solver.parameters.max_presolve_iterations = 1
        solver.parameters.stop_after_first_solution = True
        if solver.solve(model) not in SUCCESS:
            return False
        self.consider(x.extract(solver.value))
        return True

    def dense_start(self, until):
        """Pełny model K3 z minimalizacją przerw i relaksacją liniową."""
        self.prepare()
        model = self.x.model.clone()
        model.minimize(sum(self.counts))
        if monotonic() >= until:
            return cp.UNKNOWN
        probe = engine(until - monotonic())
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        probe.parameters.linearization_level = 2
        status = probe.solve(model)
        if status in SUCCESS:
            self.consider(self.x.extract(probe.value))
        return status

    def paired_start(self, until, *, flexible_clubs=None, retry_until=None):
        """Połącz kolejki w pary. W ich obrębie każdy klub zmienia rolę.

        Zero elastycznych klubów oznacza próbę osiągnięcia minimum.
        W pozostałych próbach wybrane kluby mogą mieć drugą przerwę.
        """
        x = self.x
        phases = self.fixed_phases()
        bounds = forced_breaks(phases)
        if max(bounds) > 1:
            return False
        doubles, extra = repeated_endpoints(phases, bounds, x.r)
        if flexible_clubs is None:
            flexible_clubs = max(x.n // 4, doubles)
        if doubles > flexible_clubs:
            return False
        # Pierwszeństwo mają kluby, które inaczej miałyby identyczne role.
        order = sorted(range(x.n), key=lambda i: (i not in extra, bounds[i], len(phases[i])))
        flexible = set(order[:flexible_clubs])
        # Nieparzysta liczba kolejek zostawia jedną bez pary na końcu
        # lub na początku. Zwykle obie próby dzielą jeden budżet czasu.
        for offset in (0, 1):
            if monotonic() >= until:
                break
            if any(
                t % 2 == offset and u == t + 1 and a != b
                for row in phases
                for (t, a), (u, b) in zip(row, row[1:])
            ):
                continue
            if not self.prepared:
                self.prepare()
            model = x.model.clone()
            for i, row in enumerate(self.first):
                if flexible:
                    model.add(sum(row) <= 1 + (i in flexible))
                else:
                    model.add_at_most_one(row)
                model.add_bool_and([~v for v in row[offset::2]])
            if flexible:
                model.minimize(sum(self.counts))
            else:
                # Zostaje (n-2)/2 granic między parami kolejek.
                # Dwie przerwy na każdej dają łącznie minimum n-2.
                # Przy jednej przerwie na klub lustro kosztuje 3(n-2).
                for column in zip(*(row[1 - offset :: 2] for row in self.first)):
                    model.add(sum(column) == 2)
                if x.n % 4 == 0:
                    constrain_phase_order(model, x, self.first, offset)
            probe = engine(until - monotonic())
            probe.parameters.cp_model_probing_level = 0
            probe.parameters.max_presolve_iterations = 1
            probe.parameters.stop_after_first_solution = True
            status = probe.solve(model)
            if status in SUCCESS:
                self.consider(x.extract(probe.value))
                return True
            # Po wyczerpaniu czasu pierwszego układu spróbuj również
            # wariantu z pojedynczą kolejką na początku. Szybki dowód
            # sprzeczności pozostawia drugiemu układowi zwykły budżet.
            if offset == 0 and not flexible and status == cp.UNKNOWN and retry_until is not None:
                until = retry_until
        return False

    def start_limits(self, bounds, until, short_budget, fixed_pairs):
        """Kolejne limity, udziały w pozostałym czasie i tryb presolve."""
        if (
            self.x.scored == {"K3"}
            and self.x.n >= 20
            and self.matches is None
            and max(bounds) > 1
            and 3 * len(fixed_pairs) <= len(self.x.pairs)
        ):
            # Zostaw czas na próbę z zapasem jednej przerwy względem
            # wymuszeń każdego klubu. Przy stałym limicie dwóch przerw
            # klub z dwiema wymuszonymi nie ma już swobody.
            attempts = []
            if not short_budget:
                attempts.append(([1] * self.x.n, 0.23, True))
            attempts.append(([2] * self.x.n, 0.48, True))
            attempts.append(([max(2, b + 1) for b in bounds], 1.0, True))
            return attempts
        # Najpierw próbujemy jednej przerwy na klub. W pośrednim
        # wariancie drugą dopuszczamy tylko tam, gdzie ustalone role
        # wymuszają już przynajmniej jedną. Żaden limit nie może zejść
        # poniżej wymuszonej liczby przerw danego klubu.
        attempts = []
        if not short_budget:
            attempts.append(([1] * self.x.n, 0.27, False))
        if until - monotonic() >= 1.65 and 0 in bounds and any(bounds):
            adaptive = [2 if bound else 1 for bound in bounds]
            # Dodatkowa próba z ciaśniejszym limitem dla części klubów.
            # Tylko przy bound == 1 wybór między 1 a 2 zmienia ograniczenie.
            if until - monotonic() >= 1.95 and bounds.count(1) >= 2:
                groups = {i % 2 for i, bound in enumerate(bounds) if bound == 1}
                # Pomiń duplikat wariantu adaptacyjnego lub już użytej jedynki.
                if 0 in groups and (short_budget or 1 in groups):
                    partial = [limit if i % 2 else 1 for i, limit in enumerate(adaptive)]
                    attempts.append((partial, 0.23, True))
            attempts.append((adaptive, 0.42, True))
        # Pozostały czas oddaj limitowi 2. Limit 3 sprawdzamy tylko wtedy,
        # gdy poprzednia próba skończyła się wcześniej, np. po dowodzie.
        attempts.append(([2] * self.x.n, 1.0, False))
        attempts.append(([3] * self.x.n, 1.0, True))
        return attempts

    @staticmethod
    def limit_breaks(model, row, known, bound, limit):
        """Ogranicz liczbę zmian fazy w pierwszej rundzie ligi parzystej."""
        slack = max(0, limit - bound)
        if slack >= 2 or not known:
            model.add(sum(row) <= bound + slack)
            return
        # W przedziale między znanymi fazami liczba zmian ma ustaloną
        # parzystość. Przy zapasie poniżej dwóch musi być minimalna.
        for (t, a), (u, b) in zip(known, known[1:]):
            if a == b:
                model.add_bool_and([~v for v in row[t:u]])
            else:
                model.add_exactly_one(row[t:u])
        # Tylko poza skrajnymi ustalonymi rolami może zostać jedna zmiana.
        ends = row[: known[0][0]] + row[known[-1][0] :]
        if slack:
            model.add_at_most_one(ends)
        else:
            model.add_bool_and([~v for v in ends])

    def bounded_start(self, until, short_budget=False):
        """Szukaj pierwszego terminarza z limitem przerw na klub w jesieni."""
        if not self.prepared:
            self.prepare()
        bounds = self.forced_breaks()
        fixed_pairs = {frozenset(p["teams"]) for p in self.x.d.get("tv_picks", [])}
        now = monotonic()
        # Przy nielicznych transmisjach prostszy model zwykle ma więcej
        # swobody. Obie grupy muszą mieć parzystą liczbę drużyn.
        if (
            self.x.n >= 16
            and self.x.n % 4 == 0
            and until - now >= 1.5
            and 4 * len(fixed_pairs) >= len(self.x.pairs)
        ):
            if self.block_start(now + min(0.45, 0.22 * (until - now)), bounds):
                return True
        attempts = self.start_limits(bounds, until, short_budget, fixed_pairs)
        dense = 2 * len(fixed_pairs) >= len(self.x.pairs)
        # W krótkim trybie pomijamy pierwszy, najciaśniejszy limit.
        # Przy luźniejszych limitach stała kolejność może zużyć cały czas.
        prefer_alternation = (
            not short_budget and not dense and self.matches is None and max(bounds) > 1
        )
        phases = self.fixed_phases()
        for limits, fraction, fast_presolve in attempts:
            if monotonic() >= until:
                break
            model = self.x.model.clone()
            for row, known, bound, limit in zip(self.first, phases, bounds, limits):
                self.limit_breaks(model, row, known, bound, limit)
            remaining = until - monotonic()
            solver = engine(remaining * fraction)
            solver.parameters.cp_model_probing_level = 0
            # K3: przy luźniejszym limicie w dużej lidze kolejne przebiegi
            # presolve zabierają sporą część czasu na pierwszy terminarz.
            if self.x.n >= 16 and fast_presolve:
                solver.parameters.max_presolve_iterations = 1
            # Przy wielu wymuszonych rolach próbuj najpierw zachować
            # naprzemienność każdego klubu. CP-SAT może cofnąć każdą
            # decyzję, gdy uniemożliwia ona przypisanie terminów parom.
            if dense or prefer_alternation:
                model.minimize(sum(self.counts))
                solver.parameters.stop_after_first_solution = True
            if prefer_alternation:
                # Najpierw chroń naprzemienność klubów z najmniejszą
                # liczbą wymuszonych przerw. Remisy rozstrzyga kolejność wejścia.
                clubs = sorted(range(self.x.n), key=bounds.__getitem__)
                breaks = [flag for i in clubs for flag in self.first[i]]
                model.add_decision_strategy(breaks, cp.CHOOSE_FIRST, cp.SELECT_MIN_VALUE)
                solver.parameters.search_branching = cp.FIXED_SEARCH
            status = solver.solve(model)
            if status in SUCCESS:
                self.consider(self.x.extract(solver.value))
                return True
            # Po dowodzie sprzeczności rozluźnij limit. Po wyczerpaniu
            # czasu zmień też kolejność decyzji na domyślną.
            if status == cp.UNKNOWN:
                prefer_alternation = False
        return False

    def forced_start(self, until):
        """Dopuść dwie dodatkowe przerwy względem wymuszeń każdego klubu."""
        if not self.prepared:
            self.prepare()
        # Pomiędzy ustalonymi rolami można zmienić fazę i wrócić do
        # poprzedniej. Taki ruch wymaga dwóch przerw ponad minimum.
        model = self.x.model.clone()
        for row, bound in zip(self.first, self.forced_breaks()):
            model.add(sum(row) <= max(3, bound + 2))
        probe = engine(until - monotonic())
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        if probe.solve(model) not in SUCCESS:
            return False
        self.consider(self.x.extract(probe.value))
        return True

    def open_start(self, until):
        """K3. Znieś indywidualne limity, nadal minimalizując sumę przerw."""
        model = self.x.model.clone()
        model.minimize(sum(self.counts))
        probe = engine(0.58 * (until - monotonic()))
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        if probe.solve(model) not in SUCCESS:
            return False
        games = self.x.extract(probe.value)
        if until - monotonic() > 0.15:
            other = self.reorient(games, until)
            if other and validate(self.x.d, other)["breaks"] < validate(self.x.d, games)["breaks"]:
                games = other
        self.consider(games)
        return True


def constrain_phase_order(model, season, breaks, offset):
    """Wzmocnij próbę minimum, gdy każdy klub ma najwyżej jedną przerwę.

    Blok to para kolejek lub pojedyncza kolejka na końcu albo początku.
    Porównujemy fazę każdego klubu z jego fazą w środku pierwszej rundy.
    Wyprowadzenie znajduje się w docs/ALGORYTM.md w sekcji o fazach K3.
    """
    blocks = season.n // 2
    center = (season.r // 2 + offset) // 2
    changed = []
    for row in breaks:
        # Przerwa na granicy bloków zmienia fazę. Między danym blokiem
        # a środkiem może wystąpić najwyżej jedna taka zmiana.
        boundaries = row[1 - offset :: 2]
        flags = []
        for block in range(blocks):
            flag = model.new_bool_var("")
            flags.append(flag)
            left, right = sorted((block, center))
            model.add(sum(boundaries[left:right]) == flag)
        changed.append(flags)

    # Liczymy kolejki, a nie bloki. Pojedyncza kolejka ma wagę jeden.
    ranks = []
    for flags in changed:
        rank = model.new_int_var(0, blocks - 1, "")
        model.add(rank == sum(flags[(t + offset) // 2] for t in range(season.r)))
        ranks.append(rank)

    # Przy remisie kierunek jest dowolny. Zespoły z tej samej grupy
    # w środku rundy mają różne rangi od 0 do n/2 - 1.
    higher = {}
    for i, j in season.pairs:
        first = model.new_bool_var("")
        higher[i, j] = first
        model.add(ranks[i] >= ranks[j]).only_enforce_if(first)
        model.add(ranks[i] <= ranks[j]).only_enforce_if(~first)

    for t in range(season.r):
        block = (t + offset) // 2
        if block == center:
            continue
        model.add(sum(row[block] for row in changed) == 2 * abs(block - center))
        # Jeżeli w terminie meczu faza jednego klubu różni się od jego
        # środkowej fazy, drugi zachowuje swoją i ma mniejszą rangę.
        for i, j in season.pairs:
            game = season.meet[i, j][t]
            model.add_bool_or([~game, ~changed[i][block], higher[i, j]])
            model.add_bool_or([~game, ~changed[j][block], ~higher[i, j]])
