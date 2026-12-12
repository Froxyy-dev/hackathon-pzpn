# SPDX-License-Identifier: MIT
"""K3 z osiągalną dolną granicą przerw. CP-SAT losuje układ par przy stałych rolach."""
from argparse import ArgumentParser
from itertools import combinations
from random import Random

from ortools.sat.python import cp_model as cp

from verify_fresh import circle
from verify_generalization import measure


def optimal(n, seed, legs, broadcasts, *, reverse=False):
    rng = Random(seed)
    teams = [f"Klub {i}" for i in rng.sample(range(10000), n)]
    # Koło daje jedynie role. Pary wyznacza osobny problem pokrycia dokładnego.
    home = {(g["home"], g["round"]) for g in circle(teams, 1)}
    model = cp.CpModel()
    slots = {(a, t): [] for a in teams for t in range(1, n)}
    options = []
    pairs = list(combinations(teams, 2))
    rng.shuffle(pairs)
    for a, b in pairs:
        dates = []
        for t in range(1, n):
            if ((a, t) in home) == ((b, t) in home):
                continue
            var = model.new_bool_var("")
            slots[a, t].append(var)
            slots[b, t].append(var)
            dates.append(var)
            options.append((var, t, a, b) if (a, t) in home else (var, t, b, a))
        model.add_exactly_one(dates)
    for choices in slots.values():
        model.add_exactly_one(choices)
    probe = cp.CpSolver()
    probe.parameters.num_search_workers = 1
    probe.parameters.random_seed = seed
    probe.parameters.max_time_in_seconds = 15
    probe.parameters.linearization_level = 0
    probe.parameters.cp_model_probing_level = 0
    status = probe.solve(model)
    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        raise RuntimeError((n, seed, probe.status_name(status)))
    games = [dict(round=t, home=a, away=b) for var, t, a, b in options if probe.value(var)]
    if legs == 2:
        games += [dict(round=g["round"]+n-1, home=g["away"], away=g["home"]) for g in games]
    rng.shuffle(teams)
    data = dict(schema_version="1.0", teams=teams, legs=legs, scored=["K3"], tv_picks=[])
    for i, g in enumerate(rng.sample(games, broadcasts)):
        pick = dict(id=f"t{i}", teams=[g["home"], g["away"]], round=g["round"])
        rng.shuffle(pick["teams"])
        if rng.random() < .5:
            pick["home"] = g["home"]
        data["tv_picks"].append(pick)
    if reverse:
        # Zmiana kierunku całego sezonu zachowuje lustro i liczbę przerw.
        # Sprawdza też terminarze z pojedynczą kolejką na początku.
        for item in games + data["tv_picks"]:
            item["round"] = legs*(n-1)+1-item["round"]
    # Tylko dwa kluby mogą grać idealnie naprzemiennie. W lustrze zespół
    # z jedną przerwą jesienią ma również przerwę na styku obu rund.
    assert measure(data, games) == (n-2)*(3 if legs == 2 else 1)
    return data, games


def first_plan(solve, data, seconds):
    """Przerwij po pierwszym zapisie, zachowując budżet pełnego uruchomienia."""
    from time import monotonic

    class Published(Exception):
        pass

    def stop(answer):
        if answer.get("status") != "FEASIBLE":
            raise ValueError(answer.get("status"))
        raise Published(monotonic() - start, answer)

    start = monotonic()
    try:
        solve(data, seconds, stop)
    except Published as saved:
        elapsed, answer = saved.args
        return round(elapsed, 4), measure(data, answer["matches"])
    raise ValueError("Brak pierwszego zapisu")


if __name__ == "__main__":
    from solver import solve
    from verify_repair_starts import trial
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--start", type=int, default=116000)
    cli.add_argument("--count", type=int, default=8)
    cli.add_argument("--size", type=int, choices=(16, 20, 24), default=24)
    cli.add_argument("--seconds", type=float, default=6)
    cli.add_argument("--feed", action="store_true")
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--first-only", action="store_true",
                     help="Przerwij po pierwszym planie, zanim solver rozpocznie poprawki")
    distribution = cli.add_mutually_exclusive_group()
    distribution.add_argument("--sparse", action="store_true",
                              help="Od n/2 do n/2+4 transmisji, co cztery ligi odwróć sezon")
    distribution.add_argument("--sweep", action="store_true",
                     help="Zmieniaj liczbę transmisji od n do n+25 co 5 oraz odwracaj co drugi blok czterech lig")
    args = cli.parse_args()
    varying = args.sweep or args.sparse
    if varying and args.reverse:
        cli.error("--sweep i --sparse samodzielnie zmieniają kierunek sezonu")
    failures = 0
    for seed in range(args.start, args.start+args.count):
        legs = 1 + (seed % 2 ^ seed // 4 % 2)
        reverse = bool(seed // 4 % 2) if varying else args.reverse
        if args.sparse:
            broadcasts = args.size // 2 + seed % 5
        elif args.sweep:
            broadcasts = args.size + 5 * (seed % 6)
        else:
            broadcasts = args.size * (1 + seed % 4)
        data, games = optimal(args.size, seed, legs, broadcasts, reverse=reverse)
        ref = measure(data, games)
        try:
            if args.first_only:
                first, cost = first_plan(solve, data, args.seconds)
                note = f"{first} s, pierwszy plan {cost}, optimum {ref}"
            else:
                first, value, cost = trial(solve, data, args.seconds)
                note = f"{first} s, przerwy {value} → {cost}, optimum {ref}"
            assert cost >= ref
            keep = cost > ref
        except ValueError as exc:
            failures += 1
            keep, note = True, str(exc)
        if varying:
            note = f"TV {broadcasts}, odwrócony {int(reverse)}, {note}"
        print(seed, legs, note, flush=True)
        if args.feed and keep:
            from feed_cases import enqueue
            family = "optimal_roles_reverse" if args.reverse else "optimal_roles_mixed"
            if args.sweep:
                family = "optimal_roles_sweep"
            elif args.sparse:
                family = "optimal_roles_sparse"
            enqueue(data, games, family, seed,
                    "Niezależne skojarzenia przy minimalnej liczbie przerw i transmisjach TV.", note)
    raise SystemExit(int(failures > 0))
