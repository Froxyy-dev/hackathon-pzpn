# SPDX-License-Identifier: MIT
"""Ocena terminarza i poszukiwanie mniejszej liczby przerw."""
from random import Random
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .model import SUCCESS, Season, engine
from .orientation import orient_dates


class Quality:
    """K3, K5–K8 i L5. Każde rozwiązanie porównujemy na podstawie niezależnej walidacji."""

    def __init__(self, season, publish):
        self.x, self.publish = season, publish
        self.minimum = (season.n-2)*(3 if season.legs == 2 else 1) if season.n % 2 == 0 else 0
        self.minimize = bool({"K3", "K5", "L5"} & season.scored)
        self.bonus = {k: v for k, v in (("K6", 5), ("K7", 10), ("K8", 5))
                      if k in season.scored}
        # Przy łącznej ocenie brakuje prywatnego celu i odniesienia jury.
        self.scale = 3 if season.legs == 2 else 1
        self.best = (float("inf"), float("inf"))
        self.matches = None
        self.prepared = False

    def consider(self, games, *, published=False):
        metrics = validate(self.x.d, games)
        breaks = metrics["breaks"]
        missed = sum(w for key, w in self.bonus.items() if not metrics[key])
        cost = (breaks - self.minimum if self.minimize else 0) + self.scale * missed
        if (cost, breaks) < self.best:
            self.best = cost, breaks
            self.matches = games
            if not published:
                self.publish(dict(status="FEASIBLE", matches=games,
                                  penalties={"breaks": breaks}, conflict=[]))

    def prepare(self):
        x = self.x
        m = x.model
        m.clear_assumptions()
        for v in x.gates.values():
            m.add(v == 1)
        self.first, self.counts, self.want = [], [], {}
        for k in self.bonus:
            self.want[k] = m.new_bool_var(k)
        for i, (h, a) in enumerate(zip(x.h, x.a)):
            flags = []
            # Wiosna powtarza przerwy jesienne. Osobno liczymy granicę rund.
            for t in range(1, x.r + x.legs-1):
                b = m.new_bool_var("")
                if x.n % 2 == 0:
                    m.add(h[t-1] == h[t]).only_enforce_if(b)
                    m.add(h[t-1] != h[t]).only_enforce_if(~b)
                else:
                    both = []
                    for row in (h, a):
                        g = m.new_bool_var("")
                        m.add_bool_and([row[t-1], row[t]]).only_enforce_if(g)
                        m.add_bool_or([~row[t-1], ~row[t], g])
                        both.append(g)
                    m.add(b == sum(both))
                flags.append(b)
            first = flags[:x.r-1]
            self.first.append(first)
            total = sum(first) if x.legs == 1 else 2*sum(first) + flags[-1]
            self.counts.append(total)
            if "K6" in self.want and flags:
                m.add(flags[0] == 0).only_enforce_if(self.want["K6"])
                m.add((first or flags)[-1] == 0).only_enforce_if(self.want["K6"])
            if "K7" in self.want:
                m.add(total <= x.d.get("max_breaks_per_team", x.total)).only_enforce_if(self.want["K7"])
            if "K8" in self.want:
                for indices in (range(x.r//2), range(x.r//2, x.r)):
                    diff = sum(h[t] - a[t] for t in indices)
                    m.add_linear_constraint(diff, -1, 1).only_enforce_if(self.want["K8"])
        if x.n % 2 == 0:
            # Najwyżej dwa zespoły mogą idealnie naprzemiennie grać H i A.
            m.add(sum(self.counts) >= self.minimum)
            m.add(sum(sum(row) for row in self.first) >= x.n-2)
        self.prepared = True
        self.loss = sum(w*(1-self.want[k]) for k, w in self.bonus.items()) * self.scale
        if self.minimize:
            self.loss += sum(self.counts) - self.minimum

    def target(self, until, slack=0, template=False):
        """Zapytanie o pułap jakości. Niewykonalność nie dotyczy całej ligi."""
        x = self.x
        m = x.model.clone()
        for v in self.want.values():
            m.add(v == 1)
        if self.minimize:
            m.add(sum(self.counts) <= self.minimum + slack)
            if x.n % 2 == 0:
                if slack == 0:
                    # Przy dolnej granicy każdy ma 0 lub 1 przerwę jesienią.
                    # Dwa identyczne ciągi ról nie mogą zagrać ze sobą.
                    for row in self.first:
                        m.add_at_most_one(row)
                    for j in range(x.r-1):
                        column = [row[j] for row in self.first]
                        if template:
                            m.add(sum(column) == (2 if j % 2 else 0))
                        else:
                            m.add(sum(column) == 2*m.new_bool_var(""))
                else:
                    # Zespół z przerwami kosztuje co najmniej 1 (3 w lustrze).
                    # Nadwyżki ponad tę pierwszą opłatę mieszczą się w slack.
                    zero, extra, begins_home, begins_away = [], [], [], []
                    for i, count in enumerate(self.counts):
                        z = m.new_bool_var("")
                        zero.append(z)
                        m.add(count == 0).only_enforce_if(z)
                        m.add(count >= 1).only_enforce_if(~z)
                        e = m.new_int_var(0, slack, "")
                        m.add(e == count - self.scale*(1-z))
                        extra.append(e)
                        h, a = m.new_bool_var(""), m.new_bool_var("")
                        begins_home.append(h)
                        begins_away.append(a)
                        m.add(h+a == z)
                        m.add(h <= x.h[i][0])
                        m.add(a <= 1-x.h[i][0])
                    m.add(sum(extra) <= slack)
                    m.add(sum(zero) <= 2)
                    m.add_at_most_one(begins_home)
                    m.add_at_most_one(begins_away)
        if monotonic() >= until:
            return cp.UNKNOWN
        # Przy trudniejszym pułapie dajemy drugiej próbie dodatkowe
        # implikacje. Potrafią przyspieszyć propagację po permutacji drużyn.
        retry = x.n >= 12 and x.n % 2 == 0 and not template and until-monotonic() > 0.7
        s = engine((until-monotonic()) * (0.50 if retry else 1))
        status = s.solve(m)
        if retry and status == cp.UNKNOWN and until - monotonic() > 0.1:
            fixed = {}
            for pick in x.d.get("tv_picks", []):
                i, j = map(x.idx.get, pick["teams"])
                t = (pick["round"]-1) % x.r
                fixed[i, t], fixed[j, t] = j, i
            for i, j in x.pairs:
                # Para musi mieć przeciwne role przynajmniej w jednym
                # terminie, którego TV nie zajęła innym spotkaniem.
                witness = []
                for t in range(x.r):
                    if fixed.get((i, t), j) != j or fixed.get((j, t), i) != i:
                        continue
                    u = m.new_bool_var("")
                    m.add(x.h[i][t] != x.h[j][t]).only_enforce_if(u)
                    m.add(x.h[i][t] == x.h[j][t]).only_enforce_if(~u)
                    witness.append(u)
                m.add_bool_or(witness)
            if monotonic() < until:
                s = engine(until-monotonic(), seed=13)
                status = s.solve(m)
        if status in SUCCESS:
            self.consider(x.extract(s.value))
        return status

    def retry_order(self, until, slack, teams):
        # Kolejność tworzenia zmiennych zmienia przebieg przeszukiwania.
        # Ten sam pułap i ten sam zbiór reguł, niezależny model.
        alternate = Quality(Season(dict(self.x.d, teams=teams)), self.publish)
        alternate.best = self.best
        alternate.prepare()
        status = alternate.target(until, slack)
        if alternate.matches is not None:
            self.best = alternate.best
            self.matches = alternate.matches
        return status

    def fixed_phases(self):
        """Znane fazy klubów po sprowadzeniu rewanżów do jesieni."""
        x = self.x
        phases = [{} for _ in x.names]

        def record(team, number, home):
            leg, t = divmod(number - 1, x.r)
            phases[x.idx[team]][t] = (int(home) + t + leg) % 2

        for pick in x.d.get("tv_picks", []):
            if pick.get("home") is not None:
                for team in pick["teams"]:
                    record(team, pick["round"], team == pick["home"])
        for field in ("home_required", "home_forbidden"):
            for rule in x.d.get(field, []):
                for number in rule["rounds"]:
                    record(rule["team"], number, field == "home_required")

        # W terminie transmisji faza gościa jest przeciwna do fazy
        # gospodarza, nawet gdy TV ustala wyłącznie parę.
        for pick in x.d.get("tv_picks", []):
            i, j = map(x.idx.get, pick["teams"])
            t = (pick["round"] - 1) % x.r
            if t in phases[i]:
                phases[j].setdefault(t, 1-phases[i][t])
            if t in phases[j]:
                phases[i].setdefault(t, 1-phases[j][t])
        return [sorted(roles.items()) for roles in phases]

    def forced_breaks(self):
        """Każda zmiana fazy między ustalonymi rolami wymusza przerwę."""
        return [sum(a[1] != b[1] for a, b in zip(row, row[1:]))
                for row in self.fixed_phases()]

    def minimum_slack(self):
        """Nadwyżka wymuszona przez role względem granicy ligi parzystej."""
        if "K3" not in self.x.scored or self.x.n % 2:
            return 0
        bounds = self.forced_breaks()
        # Co najwyżej dwa kluby mogą mieć zero przerw. Pozostałe
        # płacą za co najmniej jedną, nawet przy braku ustalonych ról.
        required = [max(1, count) for count in bounds]
        if self.x.legs == 2:
            required = [2 * count + count % 2 for count in required]
        lower = sum(required) - min(2, bounds.count(0)) * self.scale
        return lower + lower % 2 - self.minimum

    def alternating_block(self):
        """Szukaj n/2 kolejek o wspólnej naprzemienności wszystkich klubów."""
        x = self.x
        half = x.n // 2
        fixed = self.fixed_phases()
        picks = [((p["round"]-1) % x.r, *map(x.idx.get, p["teams"]))
                 for p in x.d.get("tv_picks", [])]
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
                    stack.extend((j, 1-v) for j in edges[i])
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
        stop = start + x.n//2
        model = x.model.clone()
        for i, phase in enumerate(roles):
            for t in range(start, stop):
                model.add(x.h[i][t] == (phase+t) % 2)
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
            count = sum(row[:max(0, start-1)]) + sum(row[stop:])
            model.add(count <= 1)
            outside.append(count)
        model.add(sum(outside) <= x.n-4)
        model.minimize(sum(self.counts))
        if monotonic() >= until:
            return False
        solver = engine(until-monotonic())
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
        probe = engine(until-monotonic())
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        probe.parameters.linearization_level = 2
        status = probe.solve(model)
        if status in SUCCESS:
            self.consider(self.x.extract(probe.value))
        return status

    def paired_start(self, until, *, relaxed=False):
        """Spróbuj naprzemiennych ról w rozłącznych parach kolejek K3."""
        x = self.x
        phases = self.fixed_phases()
        bounds = self.forced_breaks()
        if max(bounds) > 1:
            return False
        # Dodatkowa przerwa w klubach o najmniejszej liczbie wymuszeń
        # daje więcej możliwości dobrania rywali w swobodnych terminach.
        order = sorted(range(x.n), key=lambda i: (bounds[i], len(phases[i])))
        allowance = x.n//2 if relaxed else x.n//4
        flexible = set(order[:allowance])
        # Nieparzysta liczba kolejek zostawia jedną bez pary na końcu
        # lub na początku. Obie próby dzielą jeden budżet czasu.
        for offset in (0, 1):
            if monotonic() >= until:
                break
            if any(t % 2 == offset and u == t+1 and a != b for row in phases
                   for (t, a), (u, b) in zip(row, row[1:])):
                continue
            if not self.prepared:
                self.prepare()
            model = x.model.clone()
            for i, row in enumerate(self.first):
                model.add(sum(row) <= 1 + (i in flexible))
                model.add_bool_and([~v for v in row[offset::2]])
            model.minimize(sum(self.counts))
            probe = engine(until-monotonic())
            probe.parameters.cp_model_probing_level = 0
            probe.parameters.max_presolve_iterations = 1
            probe.parameters.stop_after_first_solution = True
            if probe.solve(model) in SUCCESS:
                self.consider(x.extract(probe.value))
                return True
        return False

    def start_limits(self, bounds, until, short_budget, fixed_pairs):
        """Kolejne limity, udziały w pozostałym czasie i tryb presolve."""
        if (self.x.scored == {"K3"} and self.x.n >= 20 and self.matches is None
                and max(bounds) > 1 and 3*len(fixed_pairs) <= len(self.x.pairs)):
            # Zostaw czas na próbę z zapasem jednej przerwy względem
            # wymuszeń każdego klubu. Przy stałym limicie dwóch przerw
            # klub z dwiema wymuszonymi nie ma już swobody.
            attempts = []
            if not short_budget:
                attempts.append(([1]*self.x.n, 0.23, True))
            attempts.append(([2]*self.x.n, 0.48, True))
            attempts.append(([max(2, b+1) for b in bounds], 1.0, True))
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
        ends = row[:known[0][0]] + row[known[-1][0]:]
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
        if (self.x.n >= 16 and self.x.n % 4 == 0 and until - now >= 1.5
                and 4 * len(fixed_pairs) >= len(self.x.pairs)):
            if self.block_start(now + min(0.45, 0.22*(until-now)), bounds):
                return True
        attempts = self.start_limits(bounds, until, short_budget, fixed_pairs)
        dense = 2 * len(fixed_pairs) >= len(self.x.pairs)
        # W krótkim trybie pomijamy pierwszy, najciaśniejszy limit.
        # Przy luźniejszych limitach stała kolejność może zużyć cały czas.
        prefer_alternation = (not short_budget and not dense
                              and self.matches is None and max(bounds) > 1)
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
                breaks = [flag for row in self.first for flag in row]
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
            model.add(sum(row) <= max(3, bound+2))
        probe = engine(until-monotonic())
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
        probe = engine(0.58 * (until-monotonic()))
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

    def reorient(self, games, until):
        """Parzyste K3. Przy ustalonych datach jeden bit wybiera gospodarza pary."""
        return orient_dates(self.x.d, games, until, minimize_breaks=True)

    def improve(self, end):
        if self.best[0] == 0 or monotonic() >= end:
            return
        if not self.prepared:
            self.prepare()
        x = self.x
        floor = self.minimum_slack()
        if self.best[0] <= floor:
            return
        # Terminy opublikowanego wyniku zachowują wszystkie reguły dotyczące
        # par. W krótkim modelu optymalizujemy jedynie wybór gospodarzy.
        if (x.scored == {"K3"} and x.n >= 16 and x.n % 2 == 0
                and self.matches and self.best[0]-floor >= 4 and end-monotonic() > 2):
            other = self.reorient(self.matches, monotonic()+0.35)
            if other:
                self.consider(other)
                if self.best[0] <= floor:
                    return
        if floor == 0 and self.minimize and x.n >= 12 and x.n % 2 == 0 and "K6" not in self.want:
            self.target(min(end, monotonic()+min(1.2, 0.14*(end-monotonic()))), template=True)
        if self.best[0] == 0 or monotonic() >= end:
            return
        if self.minimize and x.n % 2 == 0:
            # Na granicy dwóch kolejek jest tyle samo HH co AA, więc suma
            # przerw całego sezonu jest parzysta. Zwiększamy limit o dwa.
            budget = end-monotonic()
            probe_end = monotonic() + 0.6*budget
            step = min(4.0 if x.n >= 12 else 0.65, 0.115*budget)
            # W dużych ligach samo uproszczenie modelu potrafi zużyć
            # większość krótkiej próby, zanim zacznie się przeszukiwanie.
            if "K3" in x.scored:
                step = 0.26 * budget
            complete = True
            for slack in range(floor, floor + 14, 2):
                if monotonic() >= probe_end or slack >= self.best[0]:
                    break
                st = self.target(min(probe_end, monotonic()+step), slack=slack)
                if st == cp.UNKNOWN and "K3" in x.scored:
                    teams = x.names.copy()
                    Random(42).shuffle(teams)
                    for order in (teams, x.names[::-1]):
                        if probe_end - monotonic() < 1:
                            break
                        st = self.retry_order(min(probe_end, monotonic() + 2.9), slack, order)
                        if st != cp.UNKNOWN:
                            break
                if st in SUCCESS:
                    # Poniżej najmniejszej kary warto najpierw spełnić
                    # wszystkie warunki binarne. Dalsze próby nic nie dadzą.
                    missed = min(self.bonus.values(), default=float("inf")) * self.scale
                    if complete and self.best[0] <= missed:
                        return
                    break
                if st != cp.INFEASIBLE:
                    complete = False
        else:
            self.target(min(end, monotonic()+0.30*(end-monotonic())))
        if self.best[0] == 0 or monotonic() >= end:
            return

        m = x.model
        m.add(self.loss < self.best[0])
        m.minimize(self.loss)
        quality = self

        class Incumbent(cp.CpSolverSolutionCallback):
            def on_solution_callback(self):
                quality.consider(x.extract(self.value))
                if quality.best[0] == 0:
                    self.stop_search()

        s = engine(end-monotonic(), workers=2)
        s.solve(m, Incumbent())
