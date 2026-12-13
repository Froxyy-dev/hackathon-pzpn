# SPDX-License-Identifier: MIT
"""Konstrukcje lig i pomiar kosztu bez odwołań do kodu wyszukiwania."""

from random import Random

from ortools.sat.python import cp_model as cp

from check import validate


def measure(data, games):
    stats = validate(data, games)
    if data.get("mode") != "in_season":
        return stats["breaks"]
    previous = {
        frozenset((g["home"], g["away"])): (g["round"], g["home"])
        for g in data["previous_schedule"]
    }
    return sum(
        previous[frozenset((g["home"], g["away"]))] != (g["round"], g["home"]) for g in games
    )


def circle(teams, legs):
    """Metoda kołowa. Ostatni klub jest nieruchomy, pozostałe obracają się."""
    n = len(teams)
    r = n - 1
    games = []
    for t in range(r):
        for d in range(n // 2):
            a = (t + d) % r
            b = (t - d) % r if d else r
            reverse = d % 2 == 0 if d else t % 2 == 1
            if reverse:
                a, b = b, a
            games.append({"round": t + 1, "home": teams[a], "away": teams[b]})
    if legs == 2:
        games += [{"round": g["round"] + r, "home": g["away"], "away": g["home"]} for g in games]
    return games


def matchings(n, rng):
    # Usuwamy z grafu pełnego kolejne skojarzenia doskonałe.
    # Gdy reszta nie daje się rozłożyć, zaczynamy od nowa.
    size = n + n % 2
    for _ in range(300):
        edges = [set(range(size)) - {i} for i in range(size)]
        plan = []
        for t in range(1, size):
            attempts = 0

            def match(left):
                nonlocal attempts
                if not left:
                    return []
                attempts += 1
                if attempts > 500:
                    return None
                a = min(sorted(left), key=lambda x: (len(edges[x] & left), rng.random()))
                candidates = sorted(edges[a] & left)
                rng.shuffle(candidates)
                for b in candidates:
                    rest = match(left - {a, b})
                    if rest is not None:
                        return [(a, b)] + rest
                return None

            pairs = match(set(range(size)))
            if pairs is None:
                break
            for a, b in pairs:
                edges[a].remove(b)
                edges[b].remove(a)
                if max(a, b) < n:
                    plan.append((t, a, b))
        else:
            return plan
    raise RuntimeError("Brak rozkładu grafu")


def orient(plan, names, legs, rng, past=None):
    r = len(names) - 1 + len(names) % 2
    model = cp.CpModel()
    roles = [[None] * r for _ in names]
    decisions = []
    for t, a, b in plan:
        bit = model.new_bool_var("")
        roles[a][t - 1], roles[b][t - 1] = bit, ~bit
        decisions.append(bit)
        if past and t <= 6:
            model.add(bit == int((t, names[a], names[b]) in past))
    for row in roles:
        if legs == 2:
            row += [~v if v is not None else None for v in row]
        for j in range(len(row) - 3):
            block = row[j : j + 4]
            if all(x is not None for x in block):
                model.add_linear_constraint(sum(block), 1, 3)
    probe = cp.CpSolver()
    probe.parameters.num_search_workers = 1
    probe.parameters.random_seed = rng.randrange(100000)
    probe.parameters.max_time_in_seconds = 2
    if probe.solve(model) not in (cp.OPTIMAL, cp.FEASIBLE):
        raise ValueError("Brak orientacji")
    games = []
    for (t, a, b), bit in zip(plan, decisions):
        if not probe.value(bit):
            a, b = b, a
        games.append(dict(round=t, home=names[a], away=names[b]))
    if legs == 2:
        games += [dict(round=g["round"] + r, home=g["away"], away=g["home"]) for g in games]
    return games


def generate(cat, n, seed):
    rng = Random(seed)
    names = [f"Łąka {v}" for v in rng.sample(range(10000), n)]
    legs = 1 if cat == "K23" else 1 + seed % 2
    data = dict(schema_version="1.0", teams=names, scored=[cat], legs=legs, allow_byes=bool(n % 2))
    plan = matchings(n, rng)
    games = orient(plan, names, legs, rng)

    def picks(pool, count, prefix):
        result = []
        for i, g in enumerate(rng.sample(pool, count)):
            pair = [g["home"], g["away"]]
            rng.shuffle(pair)
            p = dict(id=f"{prefix}{i}", teams=pair, round=g["round"])
            if rng.random() < 0.55:
                p["home"] = g["home"]
            result.append(p)
        return result

    if cat == "K23":
        past = {(g["round"], g["home"], g["away"]) for g in games}
        data["tv_picks"] = picks([g for g in games if g["round"] <= 6], n, "p")
        measure(dict(data, scored=[]), games)
        data.update(previous_schedule=games, mode="in_season", played_rounds=6)
        order = list(range(7, n + n % 2))
        # Pierwsza permutacja może wymusić niedozwoloną serię na
        # granicy rozegranych kolejek. Szukamy wykonalnego świadka.
        for _ in range(100):
            rng.shuffle(order)
            changed = [(t if t <= 6 else order[t - 7], a, b) for t, a, b in plan]
            try:
                games = orient(changed, names, legs, rng, past)
            except ValueError:
                continue
            break
        else:
            raise RuntimeError(f"Brak wykonalnej permutacji dla {seed}")
        future = [g for g in games if g["round"] > 6]
        data["new_tv_picks"] = picks(future, n, "v")
        closures = [
            g
            for g in future
            if any(
                old["round"] == g["round"] and old["home"] == g["away"]
                for old in data["previous_schedule"]
            )
        ]
        data["home_forbidden"] = [
            dict(id=f"x{i}", team=g["away"], rounds=[g["round"]])
            for i, g in enumerate(rng.sample(closures, n // 2))
        ]
    else:
        data["tv_picks"] = picks(games, n * (1 + seed % 3), "v")
        data["home_required"] = [
            dict(id=f"h{i}", team=g["home"], rounds=[g["round"]])
            for i, g in enumerate(rng.sample(games, n))
        ]
        data["home_forbidden"] = [
            dict(id=f"x{i}", team=g["away"], rounds=[g["round"]])
            for i, g in enumerate(rng.sample(games, n))
        ]
        data["forbidden_match"] = []
        r = n - 1 + n % 2
        for i, g in enumerate(rng.sample(games, n)):
            dates = [t for t in range(1, legs * r + 1) if (t - g["round"]) % r]
            data["forbidden_match"].append(
                dict(id=f"b{i}", teams=[g["away"], g["home"]], rounds=rng.sample(dates, r // 2))
            )
    rng.shuffle(names)
    measure(data, games)
    return data, games
