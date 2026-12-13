# SPDX-License-Identifier: MIT
"""Zróżnicowane ograniczenia pochodzące ze znanego planu."""

import random

from check import validate

from .leagues import circle

SIZES = {"K3": (16, 20, 24), "K4": (9, 17, 25), "K23": (16, 25)}


def check_schedule(data, games):
    if data.get("mode") == "in_season":
        validate(
            dict(
                teams=data["teams"],
                legs=1,
                allow_byes=data.get("allow_byes", False),
                tv_picks=data.get("tv_picks", []),
            ),
            data["previous_schedule"],
        )
    return validate(data, games)


def instance(kind, seed, size=None):
    rng = random.Random(seed)
    n = SIZES[kind][-1] if size is None else size
    if n not in SIZES[kind]:
        raise ValueError(f"{kind} does not support {n} teams")
    legs = 1 if kind == "K23" else 1 + seed % 2
    teams = [f"T{i}" for i in range(n)]
    games = [g for g in circle(teams + [None] * (n % 2), legs) if g["home"] and g["away"]]
    rng.shuffle(teams)
    data = dict(teams=teams, legs=legs, allow_byes=bool(n % 2), scored=[kind])
    if kind == "K3" and seed % 4 >= 2:
        # Shuffle rounds while retaining the mirror and a valid streak bound.
        order = list(range(n - 1))
        rng.shuffle(order)
        for t in order:
            u = (t + 1) % (n - 1)
            dates = list(range(n - 1))
            dates[t], dates[u] = dates[u], dates[t]
            candidate = []
            for game in games:
                leg, index = divmod(game["round"] - 1, n - 1)
                candidate.append(dict(game, round=1 + dates[index] + leg * (n - 1)))
            try:
                validate(data, candidate)
            except ValueError:
                continue
            games = candidate
            break
    if kind == "K23":
        data.update(mode="in_season", previous_schedule=games, played_rounds=6)
        last = n - 1 + n % 2
        first = rng.randrange(8, last)
        for r in [first, *range(7, last)]:
            candidate = [
                dict(g, round=2 * r + 1 - g["round"]) if g["round"] in (r, r + 1) else g
                for g in games
            ]
            try:
                validate(data, candidate)
            except ValueError:
                continue
            games = candidate
            break
        else:
            raise ValueError(f"No valid adjacent swap for seed {seed}")
        pick = rng.choice([g for g in games if g["round"] == r])
        data["new_tv_picks"] = [
            dict(id="new", round=r, home=pick["home"], teams=[pick["home"], pick["away"]])
        ]
    old_picks = games
    if kind == "K23":
        old_picks = [game for game in games if game["round"] not in (r, r + 1)]
    data["tv_picks"] = [
        dict(id=f"tv{i}", teams=[g["home"], g["away"]], round=g["round"], home=g["home"])
        for i, g in enumerate(rng.sample(old_picks, n))
    ]
    data["home_forbidden"] = [
        dict(id=f"closed{i}", team=g["away"], rounds=[g["round"]])
        for i, g in enumerate(rng.sample(games, n))
    ]
    check_schedule(data, games)
    return data, games


def mixed_instance(kind, seed, size=None):
    """Combine constraints derived from a verified witness and overlapping security groups."""
    data, games = instance(kind, seed, size)
    return add_constraints(data, games, seed)


def add_constraints(data, games, seed):
    rng = random.Random(seed + 50000)
    teams = data["teams"]
    n = len(teams)
    rounds = n - 1 + n % 2
    hosts = [set() for _ in range(rounds * data["legs"])]
    dates = {}
    for g in games:
        hosts[g["round"] - 1].add(g["home"])
        pair = tuple(sorted((g["home"], g["away"])))
        dates.setdefault(pair, []).append(g["round"])
    data["security_groups"] = []
    for i in range(n):
        group = rng.sample(teams, 4)
        limit = max(len(row.intersection(group)) for row in hosts)
        if limit < len(group):
            data["security_groups"].append(dict(id=f"group{i}", teams=group, max_home=limit))
    data["home_required"] = [
        dict(id=f"host{i}", team=g["home"], rounds=[g["round"]])
        for i, g in enumerate(rng.sample(games, n))
    ]
    data["forbidden_match"] = []
    data["separated_matches"] = []
    for i, pair in enumerate(rng.sample(list(dates), 2 * n)):
        other = rng.choice(list(dates))
        allowed = [r for r in range(1, len(hosts) + 1) if r not in dates[pair]]
        data["forbidden_match"].append(
            dict(id=f"ban{i}", teams=list(pair), rounds=rng.sample(allowed, 4))
        )
        gap = min(abs(a - b) for a in dates[pair] for b in dates[other])
        if gap >= 3 and set(pair).isdisjoint(other):
            data["separated_matches"].append(
                dict(id=f"gap{i}", matches=[list(pair), list(other)], min_gap=min(gap, 6))
            )
    check_schedule(data, games)
    return data, games


def split_instance(kind, seed, size=None):
    """Two independent round robins followed by a bipartite factorization."""
    n = size or SIZES["K3"][-1]
    if kind != "K3" or n not in SIZES["K3"]:
        raise ValueError("Split leagues require 16, 20 or 24 clubs in K3")
    rng = random.Random(seed)
    teams = [f"T{i}" for i in range(n)]
    half = n // 2
    left, right = teams[:half], teams[half:]
    games = circle(left, 1) + circle(right, 1)
    rng.shuffle(left)
    rng.shuffle(right)
    for offset in range(half):
        for i, club in enumerate(left):
            a, b = club, right[(i + offset) % half]
            if offset % 2:
                a, b = b, a
            games.append(dict(round=half + offset, home=a, away=b))
    return group_constraints(kind, seed, rng, teams, games)


def shuffled_instance(kind, seed, size=None):
    """Przetasuj wszystkie kolejki, a potem dobierz gospodarzy bez serii HHHH i AAAA."""
    from ortools.sat.python import cp_model as cp

    if kind not in ("K3", "K4") or (size is not None and size not in SIZES[kind]):
        raise ValueError("Shuffled leagues require a supported size for K3 or K4")
    n = size or SIZES[kind][-1]
    rounds = n - 1 + n % 2
    rng = random.Random(seed)
    teams = [f"C{i}" for i in range(n)]
    legs = 1 + seed % 2
    order = list(range(1, rounds + 1))
    rng.shuffle(order)
    games = [g for g in circle(teams + [None] * (n % 2), 1) if g["home"] and g["away"]]
    # Osobny model generatora ustala wyłącznie role w znanych parach.
    model = cp.CpModel()
    roles = {a: [None] * rounds for a in teams}
    decisions = []
    for g in games:
        g["round"] = t = order[g["round"] - 1]
        keep = model.new_bool_var("")
        roles[g["home"]][t - 1] = keep
        roles[g["away"]][t - 1] = ~keep
        decisions.append(keep)
    for row in roles.values():
        if legs == 2:
            row = row + [~v if v is not None else None for v in row]
        for t in range(len(row) - 3):
            if any(v is None for v in row[t : t + 4]):
                continue
            model.add_bool_or(row[t : t + 4])
            model.add_bool_or(~v for v in row[t : t + 4])
    probe = cp.CpSolver()
    probe.parameters.num_search_workers = 1
    probe.parameters.max_time_in_seconds = 2
    if probe.solve(model) not in (cp.OPTIMAL, cp.FEASIBLE):
        raise ValueError(f"No valid orientation for seed {seed}, size {n}")
    for g, keep in zip(games, decisions):
        if not probe.value(keep):
            g["home"], g["away"] = g["away"], g["home"]
    rng.shuffle(teams)
    count = round(len(games) * (48, 90, 135, 188, 234)[seed // 2 % 5] / 276)
    picks = []
    for i, g in enumerate(rng.sample(games, count)):
        pick = dict(id=f"v{i}", teams=[g["home"], g["away"]], round=g["round"])
        if rng.random() < 0.25:
            pick["home"] = g["home"]
        picks.append(pick)
    if legs == 2:
        games += [dict(round=g["round"] + rounds, home=g["away"], away=g["home"]) for g in games]
    data = dict(teams=teams, legs=legs, scored=[kind], tv_picks=picks)
    if n % 2:
        data["allow_byes"] = True
    return add_constraints(data, games, seed)


def dense_instance(kind, seed, size=None, *, random_density=False):
    """Lock a large fraction of first-leg pairings, sometimes through the mirror."""
    if kind != "K3":
        raise ValueError("Dense broadcasts require K3")
    generate = split_instance if seed % 4 < 2 else mixed_instance
    data, games = generate(kind, seed, size)
    rng = random.Random(seed + (9000 if random_density else 81000))
    r = len(data["teams"]) - 1
    fixtures = [g for g in games if g["round"] <= r]
    fraction = (0.4, 0.7, 0.9, 1.0)[seed // 4 % 4]
    count = round(len(fixtures) * fraction)
    if random_density:
        count = rng.randint((len(fixtures) + 1) // 2, len(fixtures))
    data["tv_picks"] = []
    for i, g in enumerate(rng.sample(fixtures, count)):
        mirror = data["legs"] == 2 and rng.randrange(2)
        teams = [g["home"], g["away"]]
        rng.shuffle(teams)
        pick = dict(id=f"tv{i}", teams=teams, round=g["round"] + mirror * r)
        fixed_host = rng.random() < 0.45 if random_density else rng.randrange(3) == 0
        if fixed_host:
            pick["home"] = g["away"] if mirror else g["home"]
        data["tv_picks"].append(pick)
    check_schedule(data, games)
    return data, games


def group_constraints(kind, seed, rng, teams, games):
    n = len(teams)
    rounds = n - 1 + n % 2
    legs = 1 + seed % 2
    if legs == 2:
        games += [dict(round=g["round"] + rounds, home=g["away"], away=g["home"]) for g in games]
    rng.shuffle(teams)
    data = dict(
        teams=teams,
        legs=legs,
        scored=[kind],
        tv_picks=[
            dict(id=f"tv{i}", teams=[g["home"], g["away"]], round=g["round"], home=g["home"])
            for i, g in enumerate(rng.sample(games, n))
        ],
        home_forbidden=[
            dict(id=f"closed{i}", team=g["away"], rounds=[g["round"]])
            for i, g in enumerate(rng.sample(games, n))
        ],
    )
    if n % 2:
        data["allow_byes"] = True
    return add_constraints(data, games, seed)


def repair_block(seed, size=25, length=8):
    """Przesuń cały blok kolejnych terminów i narzuć jedną transmisję w każdym."""
    data, _ = instance("K23", seed, size)
    rng = random.Random(seed)
    old = data["previous_schedule"]
    last = max(g["round"] for g in old)
    played = data["played_rounds"]
    if not 2 <= length <= last - played:
        raise ValueError(f"Expected 2 to {last - played} future rounds")
    start = rng.randint(played + 1, last - length + 1)
    dates = list(range(start, start + length))
    # Parzyste przesunięcie często zachowuje naprzemienne role w kole.
    shifts = list(range(2, length, 2))
    rng.shuffle(shifts)
    for shift in shifts + list(range(1, length, 2)):
        move = dict(zip(dates, dates[shift:] + dates[:shift]))
        games = [dict(g, round=move.get(g["round"], g["round"])) for g in old]
        try:
            validate(dict(teams=data["teams"], allow_byes=bool(size % 2)), games)
        except ValueError:
            continue
        break
    else:
        raise ValueError(f"No valid rotation for {seed}, {size}, {length}")

    def pick(game, i):
        return dict(
            id=str(i), teams=[game["home"], game["away"]], round=game["round"], home=game["home"]
        )

    unchanged = [g for g in old if g["round"] not in move]
    data["tv_picks"] = [pick(g, i) for i, g in enumerate(rng.sample(unchanged, 12))]
    data["new_tv_picks"] = [
        pick(rng.choice([g for g in games if g["round"] == t]), i) for i, t in enumerate(dates, 100)
    ]
    closed = rng.choice([g for g in games if g["round"] in move])
    data["home_forbidden"] = [dict(id="new", team=closed["away"], rounds=[closed["round"]])]
    rng.shuffle(old)
    check_schedule(data, games)
    return data, games
