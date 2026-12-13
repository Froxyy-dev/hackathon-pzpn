# SPDX-License-Identifier: MIT
"""Zmienne sezonu, warunki twarde i redukcja konfliktu przez CP-SAT."""

import sys
from itertools import combinations
from time import monotonic

from ortools.sat.python import cp_model as cp


class Season:
    """Pełny model ligi wspólny dla wykonalności, jakości i naprawy.

    meet[i, j][t] oznacza mecz pary i < j w kolejce t pierwszej rundy.
    h[i][t] i a[i][t] oznaczają grę u siebie i na wyjeździe w całym sezonie.
    gates[id] pozwala wyłączyć jedną regułę przy szukaniu źródła konfliktu.
    """

    def __init__(self, data):
        self.d = data
        self.names = data["teams"]
        self.idx = {t: i for i, t in enumerate(self.names)}
        self.n = n = len(self.names)
        self.legs = legs = data.get("legs", 1)
        self.r = r = n - 1 + n % 2
        self.total = legs * r
        self.scored = set(data.get("scored", []))
        model = self.model = cp.CpModel()
        self.gates = {}
        self.pairs = list(combinations(range(n), 2))
        self.meet = {(i, j): [model.new_bool_var("") for _ in range(r)] for i, j in self.pairs}
        home = [[model.new_bool_var("") for _ in range(r)] for i in range(n)]
        if n % 2:
            away = [[model.new_bool_var("") for _ in range(r)] for i in range(n)]
            bye = [[model.new_bool_var("") for _ in range(r)] for i in range(n)]
            for i in range(n):
                model.add_exactly_one(bye[i])
                for t in range(r):
                    model.add_exactly_one([home[i][t], away[i][t], bye[i][t]])
        else:
            away = [[~h for h in row] for row in home]

        # H2 i H3. Każda para występuje raz w jesiennym skojarzeniu.
        for i, j in self.pairs:
            model.add_exactly_one(self.meet[i, j])
            for t, meeting in enumerate(self.meet[i, j]):
                model.add(home[i][t] + home[j][t] == 1).only_enforce_if(meeting)

        # Każdy klub ma w kolejce jeden mecz lub pauzę.
        for t in range(r):
            model.add(sum(home[i][t] for i in range(n)) == n // 2)
            if n % 2:
                model.add_exactly_one(bye[i][t] for i in range(n))
            for i in range(n):
                slot = [self.meet[min(i, j), max(i, j)][t] for j in range(n) if i != j]
                model.add_exactly_one(slot + ([bye[i][t]] if n % 2 else []))

        # Lustro używa tych samych zmiennych. Nie ma niezależnej decyzji wiosną.
        self.h = [h + a if legs == 2 else h for h, a in zip(home, away)]
        self.a = [a + h if legs == 2 else a for h, a in zip(home, away)]
        limit = data.get("max_streak", 3)
        for row in self.h + self.a:
            for t in range(self.total - limit):
                model.add_bool_or([~v for v in row[t : t + limit + 1]])
        self.add_inputs()

    def pair(self, names):
        return self.meet[tuple(sorted(self.idx[a] for a in names))]

    def add_inputs(self):
        """Każdy wpis ma jeden przełącznik, nawet jeśli dotyczy wielu kolejek."""
        model, r, idx = self.model, self.r, self.idx
        for field in HARD:
            for rule in self.d.get(field, []):
                name = rule["id"]
                if name not in self.gates:
                    self.gates[name] = model.new_bool_var("")
                enabled = self.gates[name]
                if field == "tv_picks":
                    t = rule["round"] - 1
                    model.add(self.pair(rule["teams"])[t % r] == 1).only_enforce_if(enabled)
                    if rule.get("home") is not None:
                        model.add(self.h[idx[rule["home"]]][t] == 1).only_enforce_if(enabled)
                elif field in ("security_pairs", "security_groups"):
                    group = [idx[a] for a in rule["teams"]]
                    cap = 1 if field == "security_pairs" else rule["max_home"]
                    for t in range(self.total):
                        model.add(sum(self.h[i][t] for i in group) <= cap).only_enforce_if(enabled)
                elif field in ("home_forbidden", "home_required"):
                    row = self.h[idx[rule["team"]]]
                    for t in rule["rounds"]:
                        model.add(row[t - 1] == int(field == "home_required")).only_enforce_if(
                            enabled
                        )
                elif field == "forbidden_match":
                    row = self.pair(rule["teams"])
                    for t in rule["rounds"]:
                        model.add(row[(t - 1) % r] == 0).only_enforce_if(enabled)
                elif field == "separated_matches":
                    x, y = map(self.pair, rule["matches"])
                    # Dwie rundy tworzą odległość cykliczną w obrębie jesieni.
                    for a in range(r):
                        for b in range(r):
                            gap = abs(a - b)
                            if self.legs == 2:
                                gap = min(gap, r - gap)
                            if gap < rule["min_gap"]:
                                model.add_bool_or([~x[a], ~y[b]]).only_enforce_if(enabled)

    def extract(self, value):
        """Odczytaj terminy i role oraz dopisz rewanże z zamianą gospodarzy."""
        games = []
        for i, j in self.pairs:
            t = next(k for k, y in enumerate(self.meet[i, j]) if value(y))
            a, b = self.names[i], self.names[j]
            if not value(self.h[i][t]):
                a, b = b, a
            games.append(dict(round=t + 1, home=a, away=b))
            if self.legs == 2:
                games.append(dict(round=t + 1 + self.r, home=b, away=a))
        games.sort(key=lambda x: x["round"])
        return games


def worker_count(workers):
    if workers > 1 and sys.platform == "linux":
        # Przy ograniczonej przestrzeni adresowej domyślny stos pthread
        # może być większy niż budżet całego procesu. CP-SAT z jednym
        # pracownikiem nie musi wtedy tworzyć puli wątków.
        import resource

        space = resource.getrlimit(resource.RLIMIT_AS)[0]
        stack = resource.getrlimit(resource.RLIMIT_STACK)[0]
        if (
            space != resource.RLIM_INFINITY
            and stack != resource.RLIM_INFINITY
            and workers * stack >= space
        ):
            workers = 1
    return workers


def engine(seconds, workers=1, seed=42):
    s = cp.CpSolver()
    p = s.parameters
    p.num_search_workers = worker_count(workers)
    p.max_time_in_seconds = max(0.001, seconds)
    p.random_seed = seed
    p.linearization_level = 0
    p.symmetry_level = 0
    return s


def hard_search(season, end, publish):
    m, gates = season.model, season.gates

    def run(ids):
        m.clear_assumptions()
        m.add_assumptions([gates[k] for k in ids])
        if monotonic() >= end:
            return cp.UNKNOWN, None
        s = engine(end - monotonic())
        # W K4 z pauzami wystarcza dowolny poprawny terminarz.
        # Zachowujemy założenia do raportowania konfliktu.
        if season.scored == {"K4"} and season.n % 2:
            s.parameters.cp_model_probing_level = 0
            s.parameters.max_presolve_iterations = 1
        status = s.solve(m)
        if status == cp.MODEL_INVALID:
            raise RuntimeError(s.solution_info())
        return status, s

    status, s = run(gates)
    if status in SUCCESS:
        return season.extract(s.value)
    if status != cp.INFEASIBLE:
        return None

    ids = list(gates)
    report = lambda group: publish({"status": "INFEASIBLE_PROVEN", "conflict": list(group)})
    report(ids)
    lookup = {v.index: k for k, v in gates.items()}
    raw = s.sufficient_assumptions_for_infeasibility()
    if all(i in lookup for i in raw):
        subset = list(dict.fromkeys(lookup[i] for i in raw))
        if len(subset) < len(ids) and run(subset)[0] == cp.INFEASIBLE:
            ids = subset
            report(ids)
    # Nieużyte bramki występują wyłącznie w implikacjach. Mogą przyjąć wartość 0.
    # Usuwamy wpis wyłącznie po nowym dowodzie UNSAT, nigdy po timeout.
    for key in ids.copy():
        if monotonic() >= end:
            break
        trial = [a for a in ids if a != key]
        verdict, _ = run(trial)
        if verdict == cp.INFEASIBLE:
            ids = trial
            report(ids)
        if verdict == cp.UNKNOWN:
            break
    return None


HARD = (
    "tv_picks",
    "security_pairs",
    "security_groups",
    "home_forbidden",
    "home_required",
    "forbidden_match",
    "separated_matches",
)


SUCCESS = (cp.OPTIMAL, cp.FEASIBLE)
