# SPDX-License-Identifier: MIT
"""Ocena terminarza i poszukiwanie mniejszej liczby przerw."""

from random import Random
from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .bounds import break_lower_bound, fixed_phases, forced_breaks
from .model import SUCCESS, Season, engine
from .orientation import orient_dates


class Quality:
    """K3, K5–K8 i L5. Każde rozwiązanie porównujemy na podstawie niezależnej walidacji."""

    def __init__(self, season, publish):
        self.x, self.publish = season, publish
        self.minimum = (season.n - 2) * (3 if season.legs == 2 else 1) if season.n % 2 == 0 else 0
        self.minimize = bool({"K3", "K5", "L5"} & season.scored)
        self.bonus = {k: v for k, v in (("K6", 5), ("K7", 10), ("K8", 5)) if k in season.scored}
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
                self.publish(
                    dict(
                        status="FEASIBLE", matches=games, penalties={"breaks": breaks}, conflict=[]
                    )
                )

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
            for t in range(1, x.r + x.legs - 1):
                b = m.new_bool_var("")
                if x.n % 2 == 0:
                    m.add(h[t - 1] == h[t]).only_enforce_if(b)
                    m.add(h[t - 1] != h[t]).only_enforce_if(~b)
                else:
                    both = []
                    for row in (h, a):
                        g = m.new_bool_var("")
                        m.add_bool_and([row[t - 1], row[t]]).only_enforce_if(g)
                        m.add_bool_or([~row[t - 1], ~row[t], g])
                        both.append(g)
                    m.add(b == sum(both))
                flags.append(b)
            first = flags[: x.r - 1]
            self.first.append(first)
            total = sum(first) if x.legs == 1 else 2 * sum(first) + flags[-1]
            self.counts.append(total)
            if "K6" in self.want and flags:
                m.add(flags[0] == 0).only_enforce_if(self.want["K6"])
                m.add((first or flags)[-1] == 0).only_enforce_if(self.want["K6"])
            if "K7" in self.want:
                m.add(total <= x.d.get("max_breaks_per_team", x.total)).only_enforce_if(
                    self.want["K7"]
                )
            if "K8" in self.want:
                for indices in (range(x.r // 2), range(x.r // 2, x.r)):
                    diff = sum(h[t] - a[t] for t in indices)
                    m.add_linear_constraint(diff, -1, 1).only_enforce_if(self.want["K8"])
        if x.n % 2 == 0:
            # Najwyżej dwa zespoły mogą idealnie naprzemiennie grać H i A.
            m.add(sum(self.counts) >= self.minimum)
            m.add(sum(sum(row) for row in self.first) >= x.n - 2)
        self.prepared = True
        self.loss = sum(w * (1 - self.want[k]) for k, w in self.bonus.items()) * self.scale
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
                    for j in range(x.r - 1):
                        column = [row[j] for row in self.first]
                        if template:
                            m.add(sum(column) == (2 if j % 2 else 0))
                        else:
                            m.add(sum(column) == 2 * m.new_bool_var(""))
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
                        m.add(e == count - self.scale * (1 - z))
                        extra.append(e)
                        h, a = m.new_bool_var(""), m.new_bool_var("")
                        begins_home.append(h)
                        begins_away.append(a)
                        m.add(h + a == z)
                        m.add(h <= x.h[i][0])
                        m.add(a <= 1 - x.h[i][0])
                    m.add(sum(extra) <= slack)
                    m.add(sum(zero) <= 2)
                    m.add_at_most_one(begins_home)
                    m.add_at_most_one(begins_away)
        if monotonic() >= until:
            return cp.UNKNOWN
        # Przy trudniejszym pułapie dajemy drugiej próbie dodatkowe
        # implikacje. Potrafią przyspieszyć propagację po permutacji drużyn.
        retry = x.n >= 12 and x.n % 2 == 0 and not template and until - monotonic() > 0.7
        s = engine((until - monotonic()) * (0.50 if retry else 1))
        status = s.solve(m)
        if retry and status == cp.UNKNOWN and until - monotonic() > 0.1:
            fixed = {}
            for pick in x.d.get("tv_picks", []):
                i, j = map(x.idx.get, pick["teams"])
                t = (pick["round"] - 1) % x.r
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
                s = engine(until - monotonic(), seed=13)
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
        return fixed_phases(self.x.d)

    def forced_breaks(self):
        return forced_breaks(self.fixed_phases())

    def minimum_slack(self):
        """Nadwyżka wymuszona przez role względem granicy ligi parzystej."""
        if "K3" not in self.x.scored or self.x.n % 2:
            return 0
        phases = self.fixed_phases()
        if not any(phases):
            return 0
        return break_lower_bound(phases, self.x.r, self.x.legs) - self.minimum

    def reorient(self, games, until):
        """Parzyste K3. Przy ustalonych datach jeden bit wybiera gospodarza pary."""
        return orient_dates(self.x.d, games, until, minimize_breaks=True)

    def improve(self, end):
        """Sprawdź dolną granicę, spróbuj prostszych modeli, potem pełnego celu."""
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
        if (
            x.scored == {"K3"}
            and x.n >= 16
            and x.n % 2 == 0
            and self.matches
            and self.best[0] - floor >= 4
            and end - monotonic() > 2
        ):
            other = self.reorient(self.matches, monotonic() + 0.35)
            if other:
                self.consider(other)
                if self.best[0] <= floor:
                    return
        if floor == 0 and self.minimize and x.n >= 12 and x.n % 2 == 0 and "K6" not in self.want:
            self.target(min(end, monotonic() + min(1.2, 0.14 * (end - monotonic()))), template=True)
        if self.best[0] == 0 or monotonic() >= end:
            return
        if self.minimize and x.n % 2 == 0:
            if self.try_break_limits(floor, end):
                return
        else:
            self.target(min(end, monotonic() + 0.30 * (end - monotonic())))
        if self.best[0] > 0 and monotonic() < end:
            self.minimize_loss(floor, end)

    def try_break_limits(self, floor, end):
        """Zwróć True, gdy dalsza optymalizacja nie może obniżyć kosztu."""
        budget = end - monotonic()
        probe_end = monotonic() + 0.6 * budget
        step = min(4.0 if self.x.n >= 12 else 0.65, 0.115 * budget)
        # W K3 samo uproszczenie modelu potrafi zużyć większość krótkiej próby.
        if "K3" in self.x.scored:
            step = 0.26 * budget

        # Na każdej granicy kolejek liczby HH i AA są równe.
        # Sprawdzamy zatem wyłącznie parzyste nadwyżki ponad minimum.
        lower_limits_excluded = True
        for slack in range(floor, floor + 14, 2):
            if monotonic() >= probe_end or slack >= self.best[0]:
                break
            status = self.target(min(probe_end, monotonic() + step), slack=slack)
            if status == cp.UNKNOWN and "K3" in self.x.scored:
                status = self.retry_break_limit(slack, probe_end)
            if status in SUCCESS:
                # target wymaga wszystkich premii. Rezygnacja z jednej
                # kosztuje co najmniej tyle, ile najtańsza z nich.
                cheapest_penalty = min(self.bonus.values(), default=float("inf")) * self.scale
                return lower_limits_excluded and self.best[0] <= cheapest_penalty
            if status != cp.INFEASIBLE:
                lower_limits_excluded = False
        return False

    def retry_break_limit(self, slack, until):
        """Powtórz nierozstrzygniętą próbę K3 z inną kolejnością klubów."""
        teams = self.x.names.copy()
        Random(42).shuffle(teams)
        for order in (teams, self.x.names[::-1]):
            if until - monotonic() < 1:
                break
            status = self.retry_order(min(until, monotonic() + 2.9), slack, order)
            if status != cp.UNKNOWN:
                return status
        return cp.UNKNOWN

    def minimize_loss(self, floor, end):
        """Pozostały czas przeznacz na szukanie planów tańszych od zapisanego."""
        x = self.x
        m = x.model
        m.add(self.loss < self.best[0])
        m.minimize(self.loss)
        quality = self

        class Incumbent(cp.CpSolverSolutionCallback):
            def on_solution_callback(self):
                quality.consider(x.extract(self.value))
                if quality.best[0] <= floor:
                    self.stop_search()

        s = engine(end - monotonic(), workers=2)
        s.solve(m, Incumbent())
