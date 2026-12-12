# SPDX-License-Identifier: MIT
"""Kontrola startu dwugrupowego i powrotu do pełnego modelu."""
from time import monotonic

from solver.k3 import K3Quality
from solver import Season, solve
from stress import check_schedule, split_instance


def boundary_swap(n, seed):
    data, games = split_instance("K3", seed, n)
    half, r = n//2, n-1
    # Przenosimy pierwszą kolejkę międzygrupową do części wewnętrznej.
    swap = {half-1: half, half: half-1}
    picks = []
    hosts = {g["home"] for g in games if g["round"] == half-1}
    moved = None
    for g in games:
        leg, t = divmod(g["round"]-1, r)
        g["round"] = leg*r + swap.get(t+1, t+1)
        if leg:
            continue
        pair = [g["home"], g["away"]]
        if t+1 == half and g["home"] in hosts:
            moved = pair
        if t+1 not in swap:
            picks.append(dict(id=f"tv{len(picks)}", teams=pair, round=g["round"], home=g["home"]))
    # Każda para międzygrupowa musiałaby grać w bloku. Ta jedna nie może.
    data = dict(teams=data["teams"], legs=data["legs"], scored=["K3"], tv_picks=picks,
                home_required=[dict(id="host", team=moved[0], rounds=[half-1])],
                forbidden_match=[dict(id="ban", teams=moved, rounds=list(range(half, n)))])
    check_schedule(data, games)
    return data


def main():
    for n in (16, 20, 24):
        for seed in range(22000, 22008):
            data = boundary_swap(n, seed)
            relaxed = dict(data, forbidden_match=[])
            control = K3Quality(Season(relaxed), lambda _: None)
            control.prepare()
            if not control.block_start(monotonic()+1, control.forced_breaks()):
                raise RuntimeError(f"Brak rozwiązania kontrolnego {n}, {seed}")
            check_schedule(relaxed, control.matches)
            q = K3Quality(Season(data), lambda _: None)
            q.prepare()
            block = q.alternating_block()
            if block is None or block[0] != n//2-1:
                raise RuntimeError(f"Brak oczekiwanego bloku {n}, {seed}")
            if q.block_start(monotonic()+1, q.forced_breaks()):
                raise RuntimeError("Niedozwolony mecz międzygrupowy")
            result = solve(data, 4)
            if result["status"] != "FEASIBLE":
                raise RuntimeError(f"Brak powrotu do zwykłego modelu {n}, {seed}")
            check_schedule(data, result["matches"])
        print(n, "8/8", flush=True)


if __name__ == "__main__":
    main()
