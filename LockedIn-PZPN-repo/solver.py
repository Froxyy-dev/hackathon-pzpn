#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Terminarz PZPN 2026.

Zacznij od solve(). Dla nowego sezonu schedule_season() wybiera konstrukcję
lub pełny model Season. W trakcie sezonu repair() zachowuje rozegrane mecze.
Numery kolejek w JSON zaczynają się od 1, indeksy zmiennych CP-SAT od 0.
Wszystkie terminy zakończenia obliczeń mierzymy zegarem monotonicznym.
"""
from time import monotonic
START = monotonic()
import argparse
import json
import os
import sys
from random import Random
from pathlib import Path
import tempfile
from itertools import combinations

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from ortools.sat.python import cp_model as cp
from check import validate

HARD = ("tv_picks", "security_pairs", "security_groups", "home_forbidden",
        "home_required", "forbidden_match", "separated_matches")
SUCCESS = (cp.OPTIMAL, cp.FEASIBLE)


def atomic_save(path, answer):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                         encoding="utf-8", suffix=".tmp") as f:
            tmp = f.name
            json.dump(answer, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if tmp:
            Path(tmp).unlink(missing_ok=True)


def solve(data, seconds=None, on_result=None):
    """Rozwiąż jedno zadanie. Każdy zapis przez on_result może być ostatnim."""
    if seconds is None:
        seconds = time_budget(data)
    end = monotonic() + seconds
    result = {"status": "UNKNOWN"}

    def publish(answer):
        nonlocal result
        result = answer
        if on_result:
            on_result(answer)

    if len(data["teams"]) % 2 and not data.get("allow_byes", False):
        publish({"status": "INVALID_INPUT",
                 "reason": "Nieparzysta liczba drużyn wymaga allow_byes=true (H1)."})
    elif seconds > 0:
        if data.get("mode") == "in_season":
            if data.get("previous_schedule") and data.get("legs", 1) == 1:
                repair(data, end, publish)
        else:
            schedule_season(data, end, seconds, publish)
    return result


def schedule_season(data, end, seconds, publish):
    """Od szybkich dowodów i konstrukcji do pełnego modelu terminarza."""
    scored = data.get("scored")
    odd = len(data["teams"]) % 2 == 1
    blocks = []
    initial = None
    strategy = None

    if scored == ["K3"] or (scored == ["K4"] and odd):
        conflict = structural_conflict(data, blocks)
        if conflict:
            publish({"status": "INFEASIBLE_PROVEN", "conflict": conflict})
            return

        initial, strategy = construct_schedule(data, blocks, end, seconds)
        if initial:
            cost = publish_schedule(data, initial, publish)
            if scored == ["K4"] or strategy == "rotation":
                return
            minimum = (len(data["teams"]) - 2) * (3 if data.get("legs") == 2 else 1)
            if strategy == "sparse_circle" and cost == minimum:
                return
            if strategy in ("sparse_circle", "permuted_circle") and end - monotonic() > 0.2:
                initial = improve_hosts(data, initial, cost, end, publish)
            if end - monotonic() <= 2:
                return

    season = Season(data)
    if season.scored == {"K3"} and not odd and (initial or end - monotonic() > 2):
        if solve_k3(season, initial, strategy, end, publish):
            return
        # Próby z limitem przerw włączyły reguły na stałe. Odtwórz model
        # z przełącznikami, aby móc wskazać identyfikatory konfliktu.
        season = Season(data)

    games = hard_search(season, end, publish)
    if games is not None:
        quality = Quality(season, publish)
        quality.consider(games)
        quality.improve(end)


def structural_conflict(data, blocks):
    """Zwróć identyfikatory sprzecznych reguł lub zapamiętaj możliwe podziały ligi."""
    if data.get("scored") == ["K4"]:
        conflict = bye_conflict(data) or group_conflict(data)
        if conflict:
            return conflict
    return opponent_conflict(data) or overfull_conflict(data, blocks)


def construct_schedule(data, blocks, end, seconds):
    """Zwróć pierwszy plan i nazwę konstrukcji. Brak planu uruchamia pełny model."""
    n = len(data["teams"])
    streak = data.get("max_streak", 3)
    mirrored = data.get("legs", 1) == 2
    large_k3 = data.get("scored") == ["K3"] and n >= 16 and n % 2 == 0
    odd_k4 = data.get("scored") == ["K4"] and n % 2 == 1
    even_rotation = large_k3 and streak >= (3 if mirrored else 2)
    odd_rotation = odd_k4 and streak >= (2 if mirrored else 1)

    if odd_k4 and data.get("forbidden_match") and end - monotonic() > 0.3:
        # Przy dodatkowych ograniczeniach zostaw więcej czasu na pełny model.
        dates_only = not any(data.get(k) for k in HARD if k not in ("tv_picks", "forbidden_match"))
        now = monotonic()
        remaining = end - now
        budget = 0.78 * remaining if dates_only else min(2.0, 0.3 * remaining)
        games = restricted_schedule(data, now + budget)
        if games:
            return games, "restricted_dates"

    if blocks:
        games = split_schedule(data, *blocks[0], min(end, monotonic() + 0.25))
        if games:
            return games, "groups"

    if even_rotation:
        games = sparse_circle(data, min(end, monotonic() + min(0.1, seconds * 0.04)))
        if games:
            return games, "sparse_circle"

    if even_rotation or odd_rotation:
        until = monotonic() + min(seconds * 0.12, 1.5)
        games = rotation(data, until, 0)
        if even_rotation and not games and monotonic() < until:
            games = rotation(data, until, 1)
        if games:
            return games, "rotation"

    many_fixed = data.get("separated_matches") or len(data.get("tv_picks", [])) >= n
    if (odd_k4 or even_rotation) and n >= 9 and many_fixed and end - monotonic() > 0.1:
        candidate = group_from_roles(data)
        if candidate and candidate not in blocks[:1]:
            games = split_schedule(data, *candidate, min(end, monotonic() + 0.25))
            if games:
                return games, "groups"

    if large_k3 and end - monotonic() > 0.3:
        games = permuted_circle(data, min(end, monotonic() + 0.25))
        if games:
            return games, "permuted_circle"
    return None, None


def publish_schedule(data, games, publish):
    """Sprawdź terminarz poza modelem i zapisz rzeczywisty koszt."""
    cost = validate(data, games)["breaks"]
    publish(dict(status="FEASIBLE", matches=games, penalties={"breaks": cost}, conflict=[]))
    return cost


def improve_hosts(data, games, cost, end, publish):
    """Przy zachowanych datach akceptuj tylko poprawne zmiany zmniejszające koszt."""
    other = orient_dates(data, games, min(end, monotonic() + 0.6), minimize_breaks=True)
    if not other:
        return games
    try:
        improved = validate(data, other)["breaks"]
    except ValueError:
        return games
    if improved >= cost:
        return games
    publish(dict(status="FEASIBLE", matches=other, penalties={"breaks": improved}, conflict=[]))
    return other


def solve_k3(season, initial, strategy, end, publish):
    """Próbuj kolejnych pułapów przerw. False oznacza potrzebę pełnego wyszukiwania."""
    quality = Quality(season, publish)
    if initial:
        quality.consider(initial, published=True)

    # Transmisje tej samej pary w obu rundach liczymy raz.
    picks = season.d.get("tv_picks", [])
    fixed = {frozenset(p["teams"]) for p in picks}
    remaining = end - monotonic()
    if remaining > 2 and 3 * len(fixed) >= 2 * len(season.pairs):
        status = quality.dense_start(monotonic() + min(4.5, 0.32 * remaining))
        if status == cp.OPTIMAL:
            return True
        if status == cp.FEASIBLE:
            quality.improve(end)
            return True
        remaining = end - monotonic()

    if not initial and season.n >= 16 and len(fixed) < 3 * season.n and remaining > 5:
        started = quality.paired_start(min(end - 3, monotonic() + 1.45))
        if not started and quality.prepared and end - monotonic() > 7:
            started = quality.paired_start(monotonic() + 1.25, relaxed=True)
        if started:
            quality.improve(end)
            return True
        remaining = end - monotonic()

    # Najpierw spróbuj ograniczyć przerwy każdej drużyny. Gdy mamy już
    # opublikowany plan, możemy poświęcić więcej czasu na ciasny limit.
    cap = 4.6 if strategy == "sparse_circle" else 2.6
    until = monotonic() + min(cap, 0.45 * remaining)
    found = quality.bounded_start(until, short_budget=remaining < 7)
    if not found and not initial:
        remaining = end - monotonic()
        if season.n >= 16 and remaining > 3:
            found = quality.forced_start(monotonic() + min(1.55, 0.28 * remaining))
        if not found and len(picks) >= 3 * season.n and end - monotonic() > 1.6:
            found = quality.open_start(monotonic() + min(1.25, 0.255 * (end - monotonic())))
    if not found and not initial:
        return False
    quality.improve(end)
    return True


# Pełny model CP-SAT i wyjaśnianie sprzeczności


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
        self.total = legs*r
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
            model.add(sum(home[i][t] for i in range(n)) == n//2)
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
                model.add_bool_or([~v for v in row[t:t+limit+1]])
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
                        model.add(row[t-1] == int(field == "home_required")).only_enforce_if(enabled)
                elif field == "forbidden_match":
                    row = self.pair(rule["teams"])
                    for t in rule["rounds"]:
                        model.add(row[(t-1) % r] == 0).only_enforce_if(enabled)
                elif field == "separated_matches":
                    x, y = map(self.pair, rule["matches"])
                    # Dwie rundy tworzą odległość cykliczną w obrębie jesieni.
                    for a in range(r):
                        for b in range(r):
                            gap = abs(a-b)
                            if self.legs == 2:
                                gap = min(gap, r-gap)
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
            games.append(dict(round=t+1, home=a, away=b))
            if self.legs == 2:
                games.append(dict(round=t+1+self.r, home=b, away=a))
        games.sort(key=lambda x: x["round"])
        return games


def engine(seconds, workers=1, seed=42):
    s = cp.CpSolver()
    p = s.parameters
    if workers > 1 and sys.platform == "linux":
        # Przy ograniczonej przestrzeni adresowej domyślny stos pthread
        # może być większy niż budżet całego procesu. CP-SAT z jednym
        # pracownikiem nie musi wtedy tworzyć puli wątków.
        import resource
        space = resource.getrlimit(resource.RLIMIT_AS)[0]
        stack = resource.getrlimit(resource.RLIMIT_STACK)[0]
        if space != resource.RLIM_INFINITY and stack != resource.RLIM_INFINITY and workers*stack >= space:
            workers = 1
    p.num_search_workers = workers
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
        s = engine(end-monotonic())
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


# Jakość terminarza i limity przerw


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
            # Przy ustalonej co najmniej połowie par cel kieruje wyborem ról
            # już w pierwszym wyszukiwaniu. Publikujemy od razu po trafieniu.
            if dense:
                model.minimize(sum(self.counts))
                solver.parameters.stop_after_first_solution = True
            if solver.solve(model) in SUCCESS:
                self.consider(self.x.extract(solver.value))
                return True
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


# Konstrukcje kołowe i odtwarzanie kolejności rund


def rotation(data, until, flip_pivot):
    """Dopasuj kluby do pozycji w terminarzu kołowym z minimalną liczbą przerw."""
    teams = data["teams"]
    n = len(teams)
    odd = n % 2
    r = n - 1 + odd
    model = cp.CpModel()
    position = {team: model.new_int_var(0, n-1, "") for team in teams}
    model.add_all_different(list(position.values()))
    pivot = {}
    for team, pos in position.items():
        fixed = model.new_bool_var("")
        pivot[team] = fixed
        model.add(pos == r).only_enforce_if(fixed)
        model.add(pos != r).only_enforce_if(~fixed)

    # Pozycja r jest nieruchoma. W nieparzystej lidze zastępuje ją pauza.
    # Pozostałe pozycje tworzą pary t+d i t-d modulo r.
    pattern = []
    homes = []
    reverse = model.new_bool_var("")
    for t in range(r):
        row = [0] * n
        for d in range(odd, r // 2 + 1):
            a, b = (t + d) % r, (t - d) % r if d else r
            if (d if d else t + flip_pivot) % 2:
                a, b = b, a
            row[a] = 1
            pattern.append((t, a, b))
        homes.append(row)

    roles = {}
    def home(team, t):
        if odd:
            # Zespół na pozycji t pauzuje w obu rundach niezależnie od reverse.
            if (team, t) not in roles:
                leg, index = divmod(t, r)
                values = [1 - reverse if v != leg else reverse for v in homes[index]]
                values[index] = 0
                role = model.new_bool_var("")
                model.add_element(position[team], values, role)
                roles[team, t] = role
            return roles[team, t]
        if t >= r:
            return ~home(team, t-r)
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
            t = model.new_int_var(0, r-1, "")
            dates[key] = t
            model.add(t == position[b]).only_enforce_if(pivot[a])
            model.add(t == position[a]).only_enforce_if(pivot[b])
            wrap = model.new_int_var(-1, 1, "")
            model.add(position[a] + position[b] == 2*t + r*wrap).only_enforce_if(
                [~pivot[a], ~pivot[b]])
        return dates[key]

    for pick in data.get("tv_picks", []):
        t = pick["round"] - 1
        model.add(date(pick["teams"]) == t % r)
        if pick.get("home") is not None:
            model.add(home(pick["home"], t) == 1)
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for t in rule["rounds"]:
                model.add(home(rule["team"], t-1) == int(field == "home_required"))
    legs = data.get("legs", 1)
    for field in ("security_pairs", "security_groups"):
        for rule in data.get(field, []):
            for t in range(r * legs):
                model.add(sum(home(team, t) for team in rule["teams"]) <= rule.get("max_home", 1))
    for rule in data.get("forbidden_match", []):
        for t in rule["rounds"]:
            model.add(date(rule["teams"]) != (t-1) % r)
    for rule in data.get("separated_matches", []):
        a, b = map(date, rule["matches"])
        gap = model.new_int_var(0, r-1, "")
        model.add_abs_equality(gap, a-b)
        model.add(gap >= rule["min_gap"])
        if legs == 2:
            model.add(gap <= r-rule["min_gap"])
    solver = engine(until-monotonic())
    if solver.solve(model) not in SUCCESS:
        return None
    names = {solver.value(pos): name for name, pos in position.items()}
    games = []
    for leg in range(legs):
        for t, a, b in pattern:
            if solver.value(reverse) != leg:
                a, b = b, a
            games.append(dict(round=t+1+leg*r, home=names[a], away=names[b]))
    return games



def sparse_circle(data, until):
    """Przy rzadkich transmisjach wyznaczaj pozycje całych składowych grafu TV."""
    teams = data["teams"]
    n = len(teams)
    r = n-1
    legs = data.get("legs", 1)
    picks = data.get("tv_picks", [])
    if n % 2 or not n//2 <= len(picks) < 2*r-3:
        return None
    idx = {a:i for i, a in enumerate(teams)}
    edges = [[] for _ in teams]
    rules = [[] for _ in teams]
    for pick in picks:
        i, j = (idx[a] for a in pick["teams"])
        t = pick["round"]-1
        edges[i].append((j, t%r))
        edges[j].append((i, t%r))
        if pick.get("home") is not None:
            rules[idx[pick["home"]]].append((t%r, t<r))
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field,[]):
            for number in rule["rounds"]:
                rules[idx[rule["team"]]].append(((number-1)%r, (field=="home_required") == (number<=r)))
    # Po wybraniu pozycji korzenia pozostałe pozycje w spójnej
    # składowej są wymuszone przez znane terminy spotkań.
    seen = set()
    parts = []
    for i in sorted(range(n), key=lambda a:-len(edges[a])):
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
        row = [(2*c-p) % r for p in range(r)] + [c]
        row[c] = r
        opponents.append(row)
        # Zmiana wzorca odwraca tylko gospodarza meczu z klubem r.
        rotating = sum(1 << p for p in range(r) if (p-c) % r % 2)
        for flip in (0, 1):
            host = r if (c+flip) % 2 else c
            patterns[flip].append(rotating | (1 << host))
    all_positions = (1 << n)-1
    pos = [-1]*n

    def search(k, used):
        # Pokrycie dokładne. Każda składowa zajmuje rozłączny zbiór pozycji.
        if monotonic() >= until:
            return None
        if k == len(options):
            names = {p:a for p, a in zip(pos, teams)}
            games = []
            for t, c in enumerate(centers):
                for p in range(n):
                    if (homes[c] >> p & 1) != reverse:
                        games.append(dict(round=t+1, home=names[p], away=names[opponents[c][p]]))
            if legs == 2:
                games += [dict(round=g["round"]+r, home=g["away"], away=g["home"]) for g in games]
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
                games = search(k+1, used | mask)
                if games:
                    return games
        return None

    # Najpierw porządek naturalny, potem jedna zamiana kolejek,
    # zaczynając od sąsiednich. Obie orientacje dla każdej kolejności.
    swaps = [(0, 0)] + [(i, (i+d) % r) for d in range(1, r//2+1) for i in range(r)]
    for left, right in swaps:
        centers = list(range(r))
        centers[left], centers[right] = right, left
        for flip, reverse in ((0, 0), (0, 1), (1, 0), (1, 1)):
            homes = patterns[flip]
            if monotonic() >= until:
                return None
            domains = [all_positions]*n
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
                    assigned = {root:p}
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
                options.sort(key=lambda x:(len(x[1]),-len(x[0])))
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
        pos[k] = -sum(a*b for a, b in zip(pos, basis[k])) % modulus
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
        pos = [(a + weight*b) % r for a, b in zip(pos, part)]
    pos[pivot] = r
    if len(set(pos)) == r + 1:
        return pos


def permuted_circle(data, until):
    """Dodatkowy start K3 przy wielu transmisjach i przestawionych kolejkach."""
    teams = data["teams"]
    r = len(teams) - 1
    picks = data.get("tv_picks", [])
    if len(picks) < 2*r - 3:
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
            c = pos[j] if i == pivot else pos[i] if j == pivot else (pos[i]+pos[j])*((r+1)//2) % r
            centers.append(c)
        if len(set(centers)) != r:
            continue
        if None in centers:
            centers[centers.index(None)] = next(iter(set(range(r)) - set(centers)))
        # Skala odwracalna modulo r zachowuje sumy. Przesunięcie wpływa
        # wyłącznie na gospodarza spotkania z nieruchomym klubem.
        for scale in range(1, r):
            coords = [p*scale % r if p != r else r for p in pos]
            if len(set(coords)) != r + 1:
                continue
            names = {p: team for p, team in zip(coords, teams)}
            for shift in range(r):
                if monotonic() >= until:
                    return best
                for flip in (0, 1):
                    def home(i, t):
                        c = centers[t]*scale % r
                        if i == pivot or coords[i] == c:
                            return bool(((c+shift) % r) % 2 ^ flip) == (i == pivot)
                        return bool((coords[i]-c) % r % 2)
                    if any(home(i, t) != h for i, t, h in required):
                        continue
                    games = []
                    for leg in range(data.get("legs", 1)):
                        for t, center in enumerate(centers):
                            c = center*scale % r
                            for d in range(r//2 + 1):
                                a, b = (c+d) % r, (c-d) % r if d else r
                                reverse = d % 2 == 0 if d else ((c+shift) % r) % 2 ^ flip
                                if reverse != leg:
                                    a, b = b, a
                                games.append(dict(round=1+t+leg*r, home=names[a], away=names[b]))
                    try:
                        breaks = validate(data, games)["breaks"]
                    except ValueError:
                        continue
                    if breaks < cost:
                        best, cost = games, breaks
        if best is not None:
            break
    return best


# Naprawa terminarza po rozpoczęciu sezonu (K23)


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
    total = len(roles)-1+len(roles)%2
    excluded = {}
    for team, row in roles.items():
        for start in range(max(1, played-limit+1), total-limit+1):
            window = range(start, start+limit+1)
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
    count = len(rounds) * (len(teams)//2)
    forced = {}
    for pick in picks:
        pair = frozenset(pick["teams"])
        if forced.setdefault(pair, pick["round"]) != pick["round"]:
            return count+1, None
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
    rows = [None] * (4*len(edges))
    active = original = 0
    pair_masks = {}
    for i, (a, b, old) in enumerate(edges):
        pair = frozenset((a, b))
        for j, t in enumerate([old]+[v for v in rounds if v != old]):
            if forced.get(pair, t) != t or t in forbidden.get(pair, ()):
                continue
            index = 4*i+j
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
            remove[i] = slots[a, t] | slots[b, t] | (15 << (i//4*4))
    for a, b, gap in gaps:
        for t in rounds:
            for u in rounds:
                if abs(t-u) < gap and (a, t) in pair_masks and (b, u) in pair_masks:
                    left, right = pair_masks[a,t], pair_masks[b,u]
                    remove[left.bit_length()-1] |= right
                    remove[right.bit_length()-1] |= left

    best, plan, nodes = count+1, None, 0
    selected = []
    ones = ((1 << len(rows))-1)//15  # 0x111...1

    def search(active, todo, kept):
        nonlocal best, plan, nodes
        nodes += 1
        if nodes > 3000 or monotonic() >= deadline:
            return
        if count - kept - (active & original).bit_count() >= best:
            return
        if not todo:
            best, plan = count-kept, selected.copy()
            return
        # Sumujemy cztery płaszczyzny bitowe. Wynik 0–4 mieści się
        # w czterech bitach, więc nie ma przeniesień między meczami.
        counts = ((active & ones) + ((active >> 1) & ones)
                  + ((active >> 2) & ones) + ((active >> 3) & ones))
        low, middle, high = counts & ones, (counts >> 1) & ones, (counts >> 2) & ones
        if (low | middle | high) != todo:
            return
        # Najmniej opcji, potem wymuszone przeniesienie, potem indeks.
        group = (low & ~middle) or (middle & ~low) or middle or high
        priority = group & ~active or group
        edge = priority & -priority
        options = active & (edge*15)
        while options:
            bit = options & -options
            options ^= bit
            index = bit.bit_length()-1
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
    must_change = {(g["home"], g["away"]) for g in data["previous_schedule"]
                   if (g["home"], g["round"]) in blocked or (g["away"], g["round"]) in required}
    seen = set()
    for extra in options:
        rounds = sorted(affected | {extra})
        limits = trade_limits(data, previous, rounds)
        cost, plan = round_trade(schedules, data["tv_picks"], rounds, data["teams"], deadline, limits)
        costs[extra] = cost
        if plan:
            moved = frozenset((a, b, t) for a, b, t in plan if b is not None
                              and previous[frozenset((a, b))] != t)
            # Dwa terminy dodatkowe mogą dać identyczny przydział dat.
            # Zmienioną i przeniesioną parę liczymy tylko raz.
            if moved not in seen:
                lower = len(must_change.union((a, b) for a, b, t in moved))
                plans.append((lower, extra, plan))
                seen.add(moved)
    return sorted(options, key=costs.get), sorted(plans, key=lambda p: p[0])


def repair_hosts(data):
    """Przy stałych terminach szukaj naprawy z dowodem minimalności."""
    picks = data.get("tv_picks", []) + data.get("new_tv_picks", [])
    dates = {frozenset((g["home"], g["away"])): g["round"]
             for g in data["previous_schedule"]}
    if any(dates.get(frozenset(p["teams"])) != p["round"] for p in picks):
        return None
    required = {(pick["round"], pick["home"]) for pick in picks
                if pick.get("home") is not None}
    required.update((r, rule["team"]) for rule in data.get("home_required", [])
                    for r in rule["rounds"])
    blocked = {(r, rule["team"]) for rule in data.get("home_forbidden", [])
               for r in rule["rounds"]}
    games = []
    for game in data["previous_schedule"]:
        r, home, away = game["round"], game["home"], game["away"]
        if (r, home) in blocked or (r, away) in required:
            home, away = away, home
        games.append(dict(round=r, home=home, away=away))
    # Każdy odwrócony mecz musiał zmienić termin lub gospodarza.
    # Jeśli taki zestaw wystarcza, liczba zmian jest optymalna.
    try:
        metrics = validate(data, games)
    except ValueError:
        # Gdy trzeba zmienić dokładnie jedną wskazaną parę, jedyną
        # naprawą o koszcie 1 jest jej odwrócenie (kolejki są pełne).
        # Jeśli to zawiodło, każda poprawna naprawa za 2 jest optymalna.
        forced = [g for g, old in zip(games, data["previous_schedule"])
                  if g["home"] != old["home"]]
        if len(forced) != 1 or forced[0]["round"] <= data["played_rounds"]:
            return None
        target = forced[0]
        clubs = {target["home"], target["away"]}
        # Dodatkowa zamiana blisko wymuszonej może przerwać serię H6.
        for game in games:
            distance = abs(game["round"] - target["round"])
            if not 0 < distance <= data.get("max_streak", 3):
                continue
            if game["round"] <= data["played_rounds"] or clubs.isdisjoint((game["home"], game["away"])):
                continue
            game["home"], game["away"] = game["away"], game["home"]
            try:
                metrics = validate(data, games)
                break
            except ValueError:
                game["home"], game["away"] = game["away"], game["home"]
        else:
            return None
    games.sort(key=lambda game: game["round"])
    return dict(status="FEASIBLE", matches=games,
                penalties={"breaks": metrics["breaks"]}, conflict=[])


def limit_runs(model, row, limit):
    for start in range(len(row) - limit):
        block = row[start:start+limit+1]
        if all(v is not None for v in block):  # pauza przerywa serię
            model.add_bool_or(block)
            model.add_bool_or(~v for v in block)


def role_rules(model, data, roles):
    """Reguły dotyczące gospodarza przy znanym układzie par i pauz."""
    total = len(next(iter(roles.values())))

    def home(team, t):
        role = roles[team][t-1]
        return 0 if role is None else role

    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        if pick.get("home") is not None:
            model.add(home(pick["home"], pick["round"]) == 1)
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for t in rule["rounds"]:
                model.add(home(rule["team"], t) == int(field == "home_required"))
    for field in ("security_pairs", "security_groups"):
        for rule in data.get(field, []):
            for t in range(1, total+1):
                model.add(sum(home(a, t) for a in rule["teams"]) <= rule.get("max_home", 1))


def orient_dates(data, games, until, *, minimize_breaks=False):
    """Przy stałych datach dobierz role. Cel liczby przerw stosujemy tylko w parzystej lidze."""
    teams = data["teams"]
    r = len(teams) - 1 + len(teams) % 2
    legs = data.get("legs", 1)
    model = cp.CpModel()
    roles = {a: [None] * r for a in teams}
    fixtures = []
    for game in games:
        t = game["round"] - 1
        if t >= r:
            continue
        a, b = game["home"], game["away"]
        keep = model.new_bool_var("")
        roles[a][t], roles[b][t] = keep, ~keep
        fixtures.append((t, a, b, keep))
    costs = []
    for row in roles.values():
        if legs == 2:
            row.extend([~v if v is not None else None for v in row])
        limit_runs(model, row, data.get("max_streak", 3))
        if not minimize_breaks:
            continue
        # Przerwa jesienią powtarza się w rewanżach. Styk liczymy raz.
        for t in range(1, r+legs-1):
            cost = model.new_bool_var("")
            model.add(row[t-1] != row[t]).only_enforce_if(~cost)
            costs.append(cost * (legs if t < r else 1))
    role_rules(model, data, roles)
    if minimize_breaks:
        model.minimize(sum(costs))
    probe = engine(until-monotonic())
    probe.parameters.cp_model_probing_level = 0
    if minimize_breaks:
        probe.parameters.linearization_level = 2
    if probe.solve(model) not in SUCCESS:
        return None
    result = []
    for t, a, b, keep in fixtures:
        if not probe.value(keep):
            a, b = b, a
        result.append(dict(round=t+1, home=a, away=b))
    if legs == 2:
        result += [dict(round=g["round"]+r, home=g["away"], away=g["home"]) for g in result]
    return result


def orient_plan(data, plan, until, *, max_seconds=0.06):
    """Ustal gospodarzy dla znanych terminów. Jedna zmienna na parę."""
    model = cp.CpModel()
    assigned = {frozenset((a, b)): t for a, b, t in plan if b is not None}
    n = len(data["teams"])
    roles = {a: [None] * (n - 1 + n % 2) for a in data["teams"]}
    fixtures, flips = [], []
    moved = 0
    for old in data["previous_schedule"]:
        a, b = old["home"], old["away"]
        t = assigned.get(frozenset((a, b)), old["round"])
        keep = model.new_bool_var("")
        roles[a][t-1], roles[b][t-1] = keep, ~keep
        fixtures.append((t, a, b, keep))
        if old["round"] <= data["played_rounds"]:
            model.add(keep == 1)
        elif t == old["round"]:
            flips.append(~keep)
        else:
            # Przeniesiona para kosztuje jeden niezależnie od gospodarza.
            moved += 1

    for row in roles.values():
        limit_runs(model, row, data.get("max_streak", 3))
    role_rules(model, data, roles)

    flip_count = sum(flips)
    model.minimize(flip_count)
    probe = engine(min(max_seconds, until - monotonic()))
    # Przy znanych parach krótki budżet ma wystarczyć na wyszukanie ról.
    # Ogranicz wstępne upraszczanie i próby wartości zmiennych.
    probe.parameters.cp_model_probing_level = 0
    probe.parameters.max_presolve_iterations = 1
    probe.parameters.optimize_with_core = True
    if probe.solve(model) not in SUCCESS:
        return None
    games = []
    for t, a, b, keep in fixtures:
        if not probe.value(keep):
            a, b = b, a
        games.append(dict(round=t, home=a, away=b))
    games.sort(key=lambda g: g["round"])
    # Model ról nie koduje ponownie np. odstępów ani terminów transmisji.
    # Błąd kandydata odrzuca ten układ, nie przesądza o całej lidze.
    try:
        metrics = validate(data, games)
    except ValueError:
        return None
    # objective_value jest float i może zwrócić np. 1.9999999999999996.
    cost = moved + probe.value(flip_count)
    return cost, dict(status="FEASIBLE", matches=games,
                      penalties={"breaks": metrics["breaks"]}, conflict=[])


def restrict_forced_runs(model, data, meetings, rounds):
    """Odrzuć daty wymuszające zbyt długą serię już przed wyborem gospodarzy."""
    # W meczu klubu z zamkniętym stadionem gospodarzem musi być rywal.
    # W razie pauzy żadna z dwóch ról nie występuje.
    mandatory = {}
    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        if pick.get("home") is not None:
            for a in pick["teams"]:
                mandatory[a, pick["round"]] = a == pick["home"]
    closed = {(rule["team"], t) for rule in data.get("home_forbidden", [])
              for t in rule["rounds"] if t in rounds}
    if not closed:
        return
    for g in data["previous_schedule"]:
        if g["round"] <= data["played_rounds"]:
            mandatory[g["home"], g["round"]] = True
            mandatory[g["away"], g["round"]] = False
    for rule in data.get("home_required", []):
        for t in rule["rounds"]:
            mandatory[rule["team"], t] = True
    conditional = {}
    for pair, row in meetings.items():
        a, b = pair
        for t, var in row.items():
            for x, y in ((a, b), (b, a)):
                if (x, t) in closed:
                    conditional.setdefault((x, t, False), []).append(var)
                    conditional.setdefault((y, t, True), []).append(var)

    # Każda lista dla jednego klubu i jednej kolejki zawiera
    # wykluczające się spotkania. Jej suma jest zatem zerem albo jedynką.
    limit = data.get("max_streak", 3)
    total = len(data["teams"])-1+len(data["teams"])%2
    for a in data["teams"]:
        for home in (False, True):
            for start in range(1, total-limit+1):
                forced = 0
                literals = []
                for t in range(start, start+limit+1):
                    if (a, t) in mandatory:
                        if mandatory[a, t] != home:
                            break
                        forced += 1
                    elif (a, t, home) in conditional:
                        literals.extend(conditional[a, t, home])
                    else:
                        break
                else:
                    model.add(sum(literals) <= limit-forced)


def repair_dates(data, affected, until, *, allow_feasible=False, ceiling=None, count_changes=False):
    """Zwróć dolną granicę i pełny przydział dat, jeszcze bez wyboru gospodarzy."""
    rounds = sorted(affected)
    previous = {frozenset((g["home"], g["away"])): g["round"]
                for g in data["previous_schedule"]}
    forbidden, gaps = trade_limits(data, previous, rounds)
    # Pary poza oknem zachowują daty. Konflikt dwóch takich terminów
    # wyklucza tylko tę próbę naprawy.
    for rule in data.get("separated_matches", []):
        a, b = [previous[frozenset(pair)] for pair in rule["matches"]]
        if a not in affected and b not in affected and abs(a-b) < rule["min_gap"]:
            return None
    if any(t not in affected and t in forbidden.get(pair, ()) for pair, t in previous.items()):
        return None
    model = cp.CpModel()
    slots = {(team, t): [] for team in data["teams"] for t in rounds}
    meetings, costs = {}, []
    forced = 0
    closed = {(rule["team"], t) for rule in data.get("home_forbidden", [])
              for t in rule["rounds"]}
    required = {(rule["team"], t) for rule in data.get("home_required", [])
                for t in rule["rounds"]}
    for g in data["previous_schedule"]:
        a, b, old = g["home"], g["away"], g["round"]
        if old not in affected:
            continue
        pair = frozenset((a, b))
        row = meetings[pair] = {}
        for t in rounds:
            var = row[t] = model.new_bool_var("")
            slots[a, t].append(var)
            slots[b, t].append(var)
            if t in forbidden.get(pair, ()):
                model.add(var == 0)
        model.add_exactly_one(row.values())
        # Gdy pierwotna rola jest zabroniona, koszt zmiany tej pary
        # wynosi 1 niezależnie od terminu. Przesunięcie nic nie dopłaca.
        if count_changes and ((a, old) in closed or (b, old) in required):
            forced += 1
        else:
            costs.append(~row[old])

    # Pauzę w oknie może dostać jedynie zespół, który już w nim pauzował.
    byes = {t: [] for t in rounds}
    for team in data["teams"]:
        needs_bye = len(slots[team, rounds[0]]) < len(rounds)
        for t in rounds:
            choices = slots[team, t]
            if needs_bye and t not in forbidden.get(frozenset((team, None)), ()):
                bye = model.new_bool_var("")
                choices.append(bye)
                byes[t].append(bye)
            model.add_exactly_one(choices)
    if len(data["teams"]) % 2:
        for choices in byes.values():
            model.add_exactly_one(choices)

    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        pair = frozenset(pick["teams"])
        if pair in meetings:
            if pick["round"] not in affected:
                return None
            model.add(meetings[pair][pick["round"]] == 1)
        elif previous[pair] != pick["round"]:
            return None
    for a, b, gap in gaps:
        for t in rounds:
            for u in rounds:
                if abs(t-u) < gap:
                    model.add_bool_or([~meetings[a][t], ~meetings[b][u]])
    if allow_feasible and len(rounds) >= 10:
        restrict_forced_runs(model, data, meetings, rounds)
    cost = forced + sum(costs)
    if ceiling is not None:
        model.add(cost < ceiling)
    model.minimize(cost)
    remaining = until-monotonic()
    # Przy wielu możliwych terminach utrzymywanie starej daty po
    # kolei może ugrzęznąć. Zostaw część tego samego budżetu na
    # niezależny dobór kolejności decyzji przez CP-SAT.
    retry = (allow_feasible and len(rounds) >= 10 and remaining >= 0.5
             and len(data.get("new_tv_picks", [])) < 2*len(rounds))
    probe = engine(remaining * (0.53 if retry else 1))
    if allow_feasible and len(rounds) >= 10:
        # Duży model liniowy może nie zdążyć znaleźć przydziału. Najpierw
        # próbuj zachować kolejne pierwotne daty, potem rozstrzygaj nowe.
        if costs:
            model.add_decision_strategy(costs, cp.CHOOSE_FIRST, cp.SELECT_MIN_VALUE)
        probe.parameters.search_branching = cp.FIXED_SEARCH
    elif allow_feasible:
        # Przy mniejszych oknach relaksacja liniowa dobrze prowadzi
        # wyszukiwanie nawet przed dowodem optimum.
        probe.parameters.linearization_level = 2
    else:
        probe.parameters.optimize_with_core = True
    probe.parameters.cp_model_probing_level = 0
    status = probe.solve(model)
    if retry and status == cp.UNKNOWN and until-monotonic() > 0.05:
        probe = engine(until-monotonic())
        probe.parameters.cp_model_probing_level = 0
        probe.parameters.max_presolve_iterations = 1
        status = probe.solve(model)
    if status != cp.OPTIMAL and not (allow_feasible and status == cp.FEASIBLE):
        return None
    plan = [(a, b, t) for (a, b), row in meetings.items() for t, var in row.items()
            if probe.value(var)]
    # Koszt znalezionego przydziału przy FEASIBLE może być wyższy od
    # granicy. Tylko porównanie z granicą pozwala pominąć lokalny model.
    return round(probe.best_objective_bound), plan


def remap_rounds(data, until):
    """Przenieś całe kolejki, jeśli narzucone daty tworzą częściową permutację."""
    old = {frozenset((g["home"], g["away"])):g["round"] for g in data["previous_schedule"]}
    dates = {}
    for pick in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        source = old[frozenset(pick["teams"])]
        target = pick["round"]
        if source != target and min(source, target) <= data["played_rounds"]:
            return None
        if dates.setdefault(source, target) != target:
            return None
    if len(set(dates.values())) != len(dates):
        return None
    # Domknij każdą otwartą ścieżkę w cykl. Pozostałe kolejki
    # zostają na swoich miejscach, łącznie z pauzami i historią.
    for start in sorted(set(dates) - set(dates.values())):
        end = dates[start]
        while end in dates:
            end = dates[end]
        dates[end] = start
    plan = [(g["home"], g["away"], dates[g["round"]]) for g in data["previous_schedule"]
            if dates.get(g["round"], g["round"]) != g["round"]]
    if plan and monotonic() < until:
        return orient_plan(data, plan, until, max_seconds=0.18)
    return None


def repair_rounds(data):
    """Zbierz terminy TV oraz kolejki, w których stare pary są niedozwolone."""
    previous = {frozenset((g["home"], g["away"])): g["round"]
                for g in data["previous_schedule"]}
    picks = data.get("new_tv_picks", [])
    affected = {pick["round"] for pick in picks}
    affected.update(previous[frozenset(pick["teams"])] for pick in picks)
    # Zamknięcie obu stadionów wyklucza nawet odwrócenie gospodarza.
    # Takiej kolejki nie można zamrozić w lokalnym modelu naprawy.
    future = sorted({t for t in previous.values() if t > data["played_rounds"]})
    forbidden, _ = trade_limits(data, previous, future)
    affected.update(t for pair, t in previous.items()
                    if t > data["played_rounds"] and t in forbidden.get(pair, ()))
    return affected


def repair(data, end, publish):
    """K23. Zamroź historię i maksymalizuj liczbę zachowanych spotkań."""
    updated = dict(data, tv_picks=data.get("tv_picks", []) + data.get("new_tv_picks", []))
    direct = repair_hosts(data)
    if direct:
        publish(direct)
        return
    picks = data.get("new_tv_picks", [])
    affected = repair_rounds(data)
    # Przed budową pełnego modelu spróbuj osobno ustalić daty i gospodarzy.
    options = sorted({g["round"] for g in data["previous_schedule"]
                      if g["round"] > data["played_rounds"] and g["round"] not in affected})
    early = None
    remaining = end - monotonic()
    exact_window = False
    if remaining > 2 and len(affected) >= 4 and min(affected) > data["played_rounds"]:
        large = len(affected) > 6 or (len(affected) == 6 and len(data["teams"]) >= 20)
        budget = min(1.05, 0.18*remaining) if len(affected) > 6 else min(0.35, 0.06*remaining)
        dates = repair_dates(data, affected, monotonic() + budget,
                             allow_feasible=large, count_changes=large)
        if dates:
            lower, plan = dates
            candidate = orient_plan(data, plan, min(end, monotonic()+0.17), max_seconds=0.15)
            # Zapisz poprawną naprawę przed budową pełnego modelu.
            # Tylko osiągnięcie granicy pozwala pominąć lokalny etap.
            if candidate:
                early = candidate
                exact_window = candidate[0] == lower
                publish(candidate[1])
    elif remaining > 1.4 and options:
        options, plans = repair_options(updated, affected, options,
                                        monotonic() + min(0.12, remaining * 0.05))
        until = monotonic() + min(0.16, remaining * 0.08)
        for lower, _, plan in plans:
            if monotonic() >= until or (early and lower >= early[0]):
                break
            candidate = orient_plan(data, plan, until)
            if candidate and (not early or candidate[0] < early[0]):
                early = candidate
        # Pierwszy przydział dat może wymagać drogich zamian gospodarzy.
        # Publikujemy po sprawdzeniu konkurencyjnych układów w limicie.
        if early:
            publish(early[1])

    if not early and len(affected) >= 4 and end-monotonic() > 0.1:
        early = remap_rounds(data, min(end, monotonic()+0.24))
        if early:
            publish(early[1])

    season = Season(updated)
    model = season.model
    for gate in season.gates.values():
        model.add(gate == 1)
    changes = []
    outside = []
    selected = {name for pick in picks for name in pick["teams"]}
    unrelated = []
    for game in data["previous_schedule"]:
        t = game["round"] - 1
        home = season.idx[game["home"]]
        slot = season.pair([game["home"], game["away"]])[t]
        host = season.h[home][t]
        if t < data["played_rounds"]:
            model.add(slot == 1)
            model.add(host == 1)
        else:
            changed = model.new_bool_var("")
            model.add_bool_and([slot, host]).only_enforce_if(~changed)
            model.add_bool_or([~slot, ~host, ~changed])
            model.add_hint(slot, 1)
            model.add_hint(host, 1)
            changes.append(changed)
            if game["round"] not in affected:
                outside.append((game["round"], slot))
                if game["home"] not in selected and game["away"] not in selected:
                    unrelated.append(slot)
    change_count = sum(changes)
    model.minimize(change_count)

    best = early[0] if early else len(changes) + 1

    class RepairResult(cp.CpSolverSolutionCallback):
        def on_solution_callback(self):
            nonlocal best
            cost = self.value(change_count)
            if cost >= best:
                return
            games = season.extract(self.value)
            best = cost
            metrics = validate(data, games)
            publish(dict(status="FEASIBLE", matches=games,
                         penalties={"breaks": metrics["breaks"]}, conflict=[]))

    remaining = end - monotonic()
    if remaining > 1 and outside:
        if not exact_window and best > 5 and monotonic() < end:
            # Gdy plan zawodzi, wróć do samych terminów TV. Po sukcesie
            # spróbuj innych par w tych samych kolejkach.
            local = model.clone()
            extra = options.pop(0) if early and len(affected) < 4 else None
            local.add_bool_and([slot for number, slot in outside if number != extra])
            if best <= len(changes):
                local.add(sum(changes) < best)
            probe = engine(min(1.0, (end - monotonic()) * 0.18))
            probe.parameters.optimize_with_core = True
            probe.solve(local, RepairResult())
        if best == 0:
            return

    # Dodatkowa kolejka może skrócić cykl zmian wymuszonych w
    # terminach TV. Próby lokalne nigdy nie rozstrzygają sprzeczności.
    remaining = end - monotonic()
    if season.n >= 20 and affected and remaining > 2:
        cutoff = monotonic() + min(2.3, remaining * 0.48)
        for extra in options:
            if monotonic() >= cutoff or best <= 5:
                break
            if (len(affected) == 6 and min(affected) > data["played_rounds"]
                    and best <= len(changes)):
                # Ogranicz liczbę zmienionych dat kosztem poprawnej odpowiedzi.
                # Zmiana gospodarza może ten koszt jedynie zwiększyć.
                dates = repair_dates(data, affected | {extra}, min(cutoff, monotonic()+0.15),
                                     allow_feasible=True, ceiling=best)
                if dates and monotonic() < cutoff:
                    candidate = orient_plan(data, dates[1], cutoff)
                    if candidate and candidate[0] < best:
                        best = candidate[0]
                        publish(candidate[1])
                continue
            local = model.clone()
            local.add_bool_and([slot for number, slot in outside if number != extra])
            local.add(sum(changes) < best)
            probe = engine(min(0.18, cutoff - monotonic()))
            probe.parameters.cp_model_probing_level = 0
            probe.solve(local, RepairResult())

    # Po próbach ograniczających kolejki dopuść zmiany w dowolnej
    # przyszłej kolejce dla drużyn objętych nowymi transmisjami.
    remaining = end - monotonic()
    if selected and unrelated and season.n >= 20 and remaining > 1 and best > 5:
        local = model.clone()
        local.add_bool_and(unrelated)
        local.add(sum(changes) < best)
        probe = engine(min(1.0, remaining * 0.3))
        probe.parameters.cp_model_probing_level = 0
        probe.solve(local, RepairResult())

    # Przy zapisanej odpowiedzi dowód niewykonalności oznacza jedynie,
    # że nie istnieje lepsza naprawa.
    has_result = best <= len(changes)
    # Jeśli okno obejmuje całą przyszłość, pozostaw pełny model
    # bez cięcia według kosztu wstępnej permutacji. Callback i tak
    # przyjmie tylko poprawę aktualnego wyniku.
    if has_result and outside:
        model.add(sum(changes) < best)
    solver = engine(end - monotonic(), workers=2)
    solver.parameters.linearization_level = 2
    if solver.solve(model, RepairResult()) == cp.INFEASIBLE and not has_result:
        publish({"status": "INFEASIBLE_PROVEN"})


def time_budget(data):
    scored = data.get("scored", [])
    if data.get("mode") == "in_season" or "K23" in scored:
        return 17.0
    if {"K3", "K4"}.intersection(scored):
        return 18.5
    return 9.1 if len(data["teams"]) <= 8 else 55


# Skojarzenia przy ograniczonej dostępności terminów (K4)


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
                if size == 0:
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
    return [np.asarray(layer, dtype=np.int32).T.copy() for layer in layers]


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
    # Liczba ścieżek do węzła od korzenia jego kolejki.
    prefix = [1]*n
    levels = []
    for layer in reversed(layers):
        parent, child, edge = layer.tolist()
        levels.append((prefix, parent, child, edge))
        counts = [0]*(1+max(child))
        for i, j in zip(parent, child):
            counts[j] += prefix[i]
        prefix = counts
    # Przy wyborze meczu znamy liczbę prefiksów. Połącz każdy z nich
    # z każdym dokończeniem zawierającym dany drugi mecz.
    together = [{} for _ in range(n)]
    totals = [1]*n
    suffix = [{} for _ in range(n)]
    for prefix, parent, child, edge in reversed(levels):
        if monotonic() >= until:
            return None
        sums = [0]*len(prefix)
        rows = [{} for _ in prefix]
        for i, j, e in zip(parent, child, edge):
            t, k = divmod(e, size)
            sums[i] += totals[j]
            row = rows[i]
            row[k] = row.get(k, 0) + totals[j]
            joint = together[t]
            count = prefix[i]
            for other, value in suffix[j].items():
                row[other] = row.get(other, 0) + value
                key = (k, other) if k < other else (other, k)
                joint[key] = joint.get(key, 0) + count*value
        totals, suffix = sums, rows
    return suffix, together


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
    probe = engine(until-monotonic())
    probe.parameters.cp_model_probing_level = 0
    if probe.solve(model) in SUCCESS:
        return [next(t for t, v in row if probe.value(v)) for row in played]
    return None


def restricted_schedule(data, until):
    """K4. Uzgodnij skojarzenia kolejek, gdy pary mają mało dostępnych dat."""
    import numpy as np

    teams = data["teams"]
    n = len(teams)
    if n % 2 == 0 or n > 25:
        return None
    blocked = {}
    for rule in data.get("forbidden_match", []):
        blocked.setdefault(frozenset(rule["teams"]), set()).update(
            (t-1) % n for t in rule["rounds"])
    for pick in data.get("tv_picks", []):
        blocked.setdefault(frozenset(pick["teams"]), set()).update(
            t for t in range(n) if t != (pick["round"]-1) % n)
    # Ostatni wierzchołek reprezentuje pauzę. Limit dotyczy średniej
    # liczby dopuszczalnych terminów rzeczywistych spotkań.
    names = teams + [None]
    pairs = list(combinations(range(n+1), 2))
    banned = [blocked.get(frozenset((names[a], names[b])), ()) for a, b in pairs]
    if 4*sum(map(len, banned)) < n*(n-1)*(2*n-9):
        return None
    try:
        layers = matching_layers(n, pairs, banned, until)
    except TimeoutError:
        return None
    if not layers:
        return None

    def finish(dates):
        if len({(t, i) for t, pair in zip(dates, pairs) for i in pair}) != n*(n+1):
            return None
        plan = [dict(round=t+1, home=names[a], away=names[b])
                for t, (a, b) in zip(dates, pairs) if b != n]
        result = orient_dates(data, plan, until)
        if result:
            try:
                validate(data, result)
            except ValueError:
                return None
        return result

    weights = np.ones(n*len(pairs))
    for _ in range(60):
        if monotonic() >= until:
            break
        q = matching_marginals(n, layers, weights).reshape(n, -1)
        if q.max(axis=0).min() > 0.5:
            # Dwie pary z tym samym klubem w tej samej kolejce nie mogą
            # mieć jednocześnie udziału ponad połowę. Sprawdź też pokrycie
            # jawnie przed przekazaniem dat do modelu ustalającego role.
            return finish(q.argmax(axis=0).tolist())
        # Propagacja przekonań. Każda para wybiera dokładnie jedną datę.
        # Usuń wpływ starej wagi i zsumuj szanse w pozostałych kolejkach.
        odds = q / np.maximum(1e-10, 1-q) / weights.reshape(n, -1)
        others = (odds.sum(axis=0)-odds).ravel()
        weights = np.sqrt(weights / np.maximum(1e-10, others))
        np.clip(weights, 1e-10, 1e10, out=weights)
    if until - monotonic() > 0.1:
        dates = supported_dates(n, pairs, layers, until)
        if dates:
            return finish(dates)
    return None


# Dowody sprzeczności i rozkład ligi na grupy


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
            closed[number-1].setdefault(rule["team"], rule["id"])

    # Jeżeli obie daty pary lustrzanej są niedostępne, klub musi
    # pauzować. Każdy mecz wymagałby roli gospodarza w jednej z dat.
    for t in range(len(closed)-n):
        for club in teams:
            if club in closed[t] and club in closed[t+n]:
                reason = (closed[t][club], closed[t+n][club])
                for other in teams:
                    if other != club:
                        busy[t].setdefault(other, reason)

    # Każda kolejka wymaga dokładnie n//2 gospodarzy. Gdy zostaje
    # dokładnie tyle otwartych stadionów, żaden z tych klubów nie pauzuje.
    limit = n - n//2
    for t, blocked in enumerate(closed):
        if len(blocked) > limit:
            return sorted(set(list(blocked.values())[:limit+1]))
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
            ids = {rule for r in rounds for team in teams if team not in clubs
                   for rule in busy[r][team]}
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
                leg, t = divmod(number-1, rounds)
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
    if min(row.bit_count() for row in graph) >= size//2:
        return None
    full = (1 << size)-1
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
        if 2*prefix.bit_count() >= size:
            break
        cuts.add(prefix)
    for i, row in enumerate(graph):
        for j in range(i):
            if not (row >> j & 1):
                cuts.add(row & graph[j])
    for removed in sorted(cuts, key=lambda x: (x.bit_count(), x)):
        k = removed.bit_count()
        if 2*k >= size:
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
                front = (front | graph[bit.bit_length()-1]) & rest
            odd += parity
            if odd > k:
                return removed
            if odd + rest.bit_count() <= k:
                break
    return None


def round_conflict(teams, blocked):
    """K3/K4. Pauzę reprezentuje dodatkowy wierzchołek grafu skojarzeń."""
    clubs = list(teams) + [None]*(len(teams)%2)
    idx = {club: i for i, club in enumerate(clubs)}
    full = (1 << len(clubs))-1
    for t in range(len(clubs)-1):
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
            return sorted({key for i, club in enumerate(teams) if not (removed >> i & 1)
                           for rival, reason in blocked[club][t].items()
                           if not (removed >> idx[rival] & 1) for key in reason})
    return None


def opponent_conflict(data):
    """Czy każdy klub osobno może przypisać kolejkom wszystkich rywali i pauzę?"""
    teams = data["teams"]
    n = len(teams)
    rounds = n - 1 + n % 2
    rivals = {a: [b for b in teams if b != a] + [None]*(n % 2) for a in teams}
    blocked = {a: [{} for _ in range(rounds)] for a in teams}

    def ban(a, b, t, reason):
        blocked[a][t].setdefault(b, reason)
        blocked[b][t].setdefault(a, reason)

    for rule in data.get("forbidden_match", []):
        a, b = rule["teams"]
        for number in rule["rounds"]:
            ban(a, b, (number-1) % rounds, (rule["id"],))
    for pick in data.get("tv_picks", []):
        t = (pick["round"]-1) % rounds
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


def paired_roles(data, games):
    """Minimalne przerwy w rodzinie z naprzemiennymi rolami w parach kolejek."""
    teams = data["teams"]
    n = len(teams)
    bits = {a: 1 << i for i, a in enumerate(teams)}
    r = n-1
    legs = data.get("legs", 1)
    pairs = [[] for _ in range(r)]
    for g in games:
        if g["round"] <= r:
            pairs[g["round"]-1].append(bits[g["home"]] | bits[g["away"]])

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
                    stack.extend((b, 1-color) for b in adj.pop(a))
            masks = [m | p for m in masks for p in parts]
        return masks

    # Bit koduje gospodarza w kolejce nieparzystej i gościa w parzystej.
    # Odległość Hamminga jest liczbą przerw między kolejnymi wzorami.
    rows = [patterns(pairs[t]+pairs[t+1]) for t in range(0, r-1, 2)]
    best = None
    # Globalne odwrócenie ról nie zmienia kosztu. Obejmuje drugą połowę masek.
    for start in rows[0][:len(rows[0])//2]:
        paths = {start: (0, (start,))}
        for row in rows[1:]:
            paths = {m: min((cost+(m ^ prev).bit_count(), path+(m,))
                            for prev, (cost, path) in paths.items()) for m in row}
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
            score = legs*(cost+(prev ^ last).bit_count()) + (legs-1)*(start ^ last).bit_count()
            if best is None or score < best[0]:
                best = score, path+(last,)
    masks = best[1]
    result = []
    for g in games:
        t = g["round"]-1
        a, b = g["home"], g["away"]
        if bool(masks[(t % r)//2] & bits[a]) == bool(t % 2):
            a, b = b, a
        result.append(dict(round=t+1, home=a, away=b))
    return result


def fit_group_slots(data, games, group, left, right, until):
    """Przypisz kluby do miejsc szablonu dwugrupowego na podstawie transmisji."""
    teams = data["teams"]
    n = len(teams)
    r = n-1+n%2
    slots = left + [a for a in right if a is not None]
    index = {a: i for i, a in enumerate(slots)}
    plan = [[] for _ in range(r)]
    idle = [set(range(n)) for _ in range(r)]
    for game in games:
        t = game["round"]-1
        if t < r:
            a, b = index[game["home"]], index[game["away"]]
            plan[t].extend(((a, b), (b, a)))
            idle[t].difference_update((a, b))
    model = cp.CpModel()
    positions = [model.new_int_var(0, n-1, "") for a in teams]
    pos = dict(zip(teams, positions))
    model.add_all_different(positions)
    for a in sorted(group):
        model.add(pos[a] < len(left))
    for pick in data.get("tv_picks", []):
        a, b = pick["teams"]
        model.add_allowed_assignments([pos[a], pos[b]], plan[(pick["round"]-1) % r])
    # Obaj rywale nie mogą mieć wykluczonej tej samej roli.
    no_home, no_away, must_play = role_exclusions(data, r)
    for t in range(r):
        for a in must_play[t]:
            for missing in idle[t]:
                model.add(pos[a] != missing)
        for excluded in (no_home[t], no_away[t]):
            for a, b in combinations(excluded, 2):
                model.add_forbidden_assignments([pos[a], pos[b]], plan[t])
    probe = engine(min(0.12, until-monotonic()))
    probe.parameters.cp_model_probing_level = 0
    if probe.solve(model) not in SUCCESS:
        return None
    rename = {slots[probe.value(pos[a])]: a for a in teams}
    return [dict(round=g["round"], home=rename[g["home"]], away=rename[g["away"]]) for g in games]


def fit_role_template(data, games, group, left, right, mask, until):
    """Przypisz kluby do miejsc o ustalonych rolach wewnątrz i pomiędzy grupami."""
    n = len(data["teams"])
    r = n-1+n%2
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
    home = [set() for _ in range(r*data.get("legs", 1))]
    for g in games:
        t = g["round"]-1
        i, j = index[g["home"]], index[g["away"]]
        home[t].add(i)
        if t < r:
            rows[t].extend(((i, j), (j, i)))
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                t = day-1
                choices = domain[block(t)][rule["team"]]
                if field == "home_required":
                    choices.intersection_update(home[t])
                else:
                    choices.difference_update(home[t])
    for pick in data.get("tv_picks", []):
        if pick.get("home") is not None:
            t = pick["round"]-1
            domain[block(t)][pick["home"]].intersection_update(home[t])

    if len(domain) == 2 and n % 2 == 0:
        # Obrót obu części międzygrupowych o tę samą liczbę pozycji
        # nie zmienia żadnej pary. Ustalmy jedno miejsce w pierwszej grupie.
        links = {a: set() for a in teams}
        for pick in data.get("tv_picks", []):
            if block(pick["round"]-1):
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
                allowed = set(range(side*h, min((side+1)*h, n)))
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
                    sides = {i//h for i in domain[1-k][a]}
                    choices.intersection_update([i for i in choices if i//h in sides])
                if not choices:
                    return None
                changed |= before != len(choices)
        for pick in data.get("tv_picks", []):
            t = (pick["round"]-1) % r
            x, y = (domain[block(t)][a] for a in pick["teams"])
            before = len(x)+len(y)
            x.intersection_update([i for i, j in rows[t] if j in y])
            y.intersection_update([j for i, j in rows[t] if i in x])
            changed |= before != len(x)+len(y)

    model = cp.CpModel()
    positions = [{a: model.new_int_var_from_domain(cp.Domain.from_values(sorted(s)), "")
                  for a, s in d.items()} for d in domain]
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
        t = (pick["round"]-1) % r
        pos = positions[block(t)]
        model.add_allowed_assignments([pos[a], pos[b]], options(a, b, t))
    for rule in data.get("forbidden_match", []):
        a, b = rule["teams"]
        for day in rule["rounds"]:
            t = (day-1) % r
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
                        model.add_allowed_assignments([positions[k][a], bit],
                                                      [(i, int(i in hosts)) for i in domain[k][a]])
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
            day = model.new_int_var(0, r-1, "")
            choices = []
            for k, pos in enumerate(positions):
                allowed = [(i, j, t) for t in range(r) if block(t) == k for i, j in options(a, b, t)]
                if allowed:
                    choices.append((k, pos, allowed))
            if not choices:
                model.add(False)
            if len(choices) == 2:
                inside = model.new_bool_var("")
            for k, pos, allowed in choices:
                if len(choices) == 1:
                    if k == 1 and len(cross) == h and cross[-1]-cross[0] == h-1 and (
                            max(domain[k][a]) < h <= min(domain[k][b]) or
                            max(domain[k][b]) < h <= min(domain[k][a])):
                        x, y = (a, b) if max(domain[k][a]) < h else (b, a)
                        wrap = model.new_bool_var("")
                        model.add(day == cross[0] + pos[y]-h-pos[x]+h*wrap)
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
        upper = r-gap if data.get("legs", 1) == 2 else r-1
        if gap > upper:
            return None
        diff = model.new_int_var(gap, upper, "")
        model.add_abs_equality(diff, a-b)
    if monotonic() >= until:
        return None
    probe = engine(until-monotonic())
    probe.parameters.cp_model_probing_level = 0
    if probe.solve(model) not in SUCCESS:
        return None
    names = [{slots[probe.value(pos[a])]:a for a in teams} for pos in positions]
    result = []
    for g in games:
        rename = names[block(g["round"]-1)]
        result.append(dict(round=g["round"], home=rename[g["home"]], away=rename[g["away"]]))
    try:
        validate(data, result)
    except ValueError:
        return None
    return result


def group_from_roles(data):
    """Czy znane role dopuszczają końcówkę z przesunięciami między grupami?"""
    n = len(data["teams"])
    h = (n+1)//2
    r = 2*h-1
    q = h-1+h%2
    sides = {}

    def record(a, day, away):
        leg, t = divmod(day-1, r)
        if t < q:
            return True
        # Pierwsze przesunięcie to h % 2. Kolejne zmieniają
        # gospodarza, podobnie jak przejście do rewanżów.
        side = (t-q + h%2 + leg + away) % 2
        return sides.setdefault(a, side) == side

    for pick in data.get("tv_picks", []):
        if pick.get("home") is not None:
            for a in pick["teams"]:
                if not record(a, pick["round"], a != pick["home"]):
                    return None
    for field in ("home_required", "home_forbidden"):
        if n%2 and field == "home_forbidden":
            continue  # Zamknięcie stadionu pozwala pauzować.
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                if not record(rule["team"], day, field == "home_forbidden"):
                    return None

    left = {a for a, side in sides.items() if not side}
    if not left or len(left) > h or len(sides)-len(left) > n-h or len(sides) < h//2:
        return None
    return left, (1<<q)-1


def split_schedule(data, group, mask, until):
    """Dwie równe grupy. W nieparzystej lidze dodajemy klub oznaczający pauzę."""
    teams = data["teams"]
    n = len(teams)
    h = (n+1)//2
    r = 2*h-1
    inside = [t for t in range(r) if mask & (1 << t)]
    outside = [t for t in range(r) if not mask & (1 << t)]
    left = [a for a in teams if a in group]
    right = [a for a in teams if a not in group] + [None]*(n % 2)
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
            for d in range(1, q//2+1):
                a, b = side[(i+d) % q], side[(i-d) % q]
                add(t, a, b, d % 2 == 0)
            if h % 2 == 0:
                a, b = side[i], side[-1]
                add(t, a, b, i % 2)
        if h % 2:
            add(t, left[i], right[i])
    for offset, t in enumerate(outside, h % 2):
        for i, a in enumerate(left):
            b = right[(i+offset) % h]
            add(t, a, b, offset % 2)

    games = [dict(round=t+1, home=a, away=b) for t, a, b in fixtures]
    if data.get("legs", 1) == 2:
        games += [dict(round=g["round"]+r, home=g["away"], away=g["home"]) for g in games]

    if (data.get("separated_matches") or len(data.get("tv_picks", [])) >= n) and monotonic() < until:
        candidate = fit_role_template(data, games, group, left, right, mask, until)
        if candidate:
            return candidate
    if data.get("tv_picks"):
        assigned = {frozenset((g["home"], g["away"])): g["round"] for g in games[:n*(n-1)//2]}
        if any(assigned[frozenset(p["teams"])] != (p["round"]-1) % r+1 for p in data["tv_picks"]):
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
            last = r*data.get("legs", 1)
            return [dict(g, round=last+1-g["round"]) for g in plan]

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


def overfull_conflict(data, blocks=None):
    """Czy w pewnym zbiorze kolejek trzeba rozegrać za wiele meczów grupy?"""
    n = len(data["teams"])
    rounds = n - 1 + n % 2
    all_dates = (1 << rounds)-1
    allowed, reasons = {}, {}
    for field in ("forbidden_match", "tv_picks"):
        for rule in data.get(field, []):
            pair = tuple(sorted(rule["teams"]))
            mask = allowed.get(pair, all_dates)
            if field == "tv_picks":
                mask &= 1 << ((rule["round"]-1) % rounds)
            else:
                for t in rule["rounds"]:
                    mask &= ~(1 << ((t-1) % rounds))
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
        if len(allowed) < q*(q//2):
            continue
        graph = {}
        for (a, b), mask in allowed.items():
            if mask & ~dates == 0:
                graph.setdefault(a, set()).add(b)
                graph.setdefault(b, set()).add(a)
        # Usuń luźno powiązane kluby, by nie zasłaniały ciasnej grupy.
        # Tylko jawna nierówność poniżej rozstrzyga niewykonalność.
        queue = [a for a in graph if len(graph[a]) <= q//2]
        while queue:
            a = queue.pop()
            for b in graph.pop(a):
                graph[b].remove(a)
                if len(graph[b]) == q//2:
                    queue.append(b)
        while graph:
            first = next(iter(graph))
            group, stack = {first}, [first]
            degree = 0
            while stack:
                row = graph.pop(stack.pop())
                degree += len(row)
                stack.extend(row-group)
                group.update(row)
            half = (n+1)//2
            if (blocks is not None and q == half-1+half%2 and q <= len(group) <= half
                    and degree == len(group)*(len(group)-1)):
                blocks.append((group, dates))
            if degree//2 > q*(len(group)//2):
                return sorted({key for (a, b), mask in allowed.items()
                               if a in group and b in group and mask & ~dates == 0
                               for key in reasons[a, b]})
    if blocks is not None and not blocks:
        # Już część par ograniczonych do tych samych terminów może
        # wskazać grupę. To tylko kandydat do konstrukcji, bez wniosków
        # o sprzeczności pozostałych układów.
        half = (n+1)//2
        q = half-1+half%2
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
            needed += max(0, m - n//2 + len(outside))
            ids.extend(outside)
        # Każdy z m klubów raz pauzuje i może spotkać każdy inny tylko raz.
        if needed - m > m*(m-1)//2:
            return sorted(ids)
    return None


# Uruchomienie z wiersza poleceń


def main():
    parser = argparse.ArgumentParser(description="Terminarz PZPN")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, help="Lokalny limit czasu całego procesu")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    budget = args.seconds if args.seconds is not None else time_budget(data)
    atomic_save(args.output, {"status": "UNKNOWN"})
    solve(data, seconds=START+budget-monotonic(), on_result=lambda a: atomic_save(args.output, a))


if __name__ == "__main__":
    main()
