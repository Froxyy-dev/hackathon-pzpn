# SPDX-License-Identifier: MIT
"""K23. Zmiany gospodarzy z niezależnym świadkiem wykonalności."""

from random import Random

from check import validate

from .leagues import matchings, measure, orient


def generate(n, seed):
    rng = Random(seed)
    names = [f"Klub {i}" for i in range(n)]
    plan = matchings(n, rng)
    old = orient(plan, names, 1, rng)
    past = {(g["round"], g["home"], g["away"]) for g in old}
    data = dict(
        schema_version="1.0",
        teams=names,
        legs=1,
        allow_byes=bool(n % 2),
        scored=["K23"],
        mode="in_season",
        previous_schedule=old,
        played_rounds=6,
        tv_picks=[],
    )
    # Inny porządek zmiennych daje drugi poprawny przydział gospodarzy.
    rng.shuffle(plan)
    plan = [(t, b, a) if rng.getrandbits(1) else (t, a, b) for t, a, b in plan]
    witness = orient(plan, names, 1, rng, past)
    changed = [g for g in witness if (g["round"], g["home"], g["away"]) not in past]
    for _ in range(100):
        sample = rng.sample(changed, 2 + seed % 5)
        pins = len(sample) if seed % 2 else 1
        data["new_tv_picks"] = [
            dict(id=f"T{i}", teams=[g["home"], g["away"]], home=g["home"], round=g["round"])
            for i, g in enumerate(sample[:pins])
        ]
        data["home_forbidden"] = [
            dict(id=f"B{i}", team=g["away"], rounds=[g["round"]])
            for i, g in enumerate(sample[pins:])
        ]
        # Interesują nas tylko przypadki, gdzie same wymuszone zamiany nie wystarczą.
        flips = {(g["round"], g["away"]) for g in sample}
        direct = [
            dict(round=g["round"], home=g["away"], away=g["home"])
            if (g["round"], g["home"]) in flips
            else g
            for g in old
        ]
        try:
            validate(data, direct)
        except ValueError:
            measure(data, witness)
            return data
    raise RuntimeError(f"Brak przypadku wymagającego dodatkowej zamiany dla {seed}")
