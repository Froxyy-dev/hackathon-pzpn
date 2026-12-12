# SPDX-License-Identifier: MIT
"""Porównaj wybór gospodarzy K3 z przeglądem wszystkich 64 orientacji czterech klubów."""
from itertools import product
from random import Random
from time import monotonic

from check import validate
from solver import Quality, Season
from verify_fresh import circle


def flipped(game, offset=0):
    return dict(round=game["round"] + offset, home=game["away"], away=game["home"])


def main():
    rng = Random(1616)
    teams = list("ABCD")
    base = circle(teams, 1)
    for legs in (1, 2):
        options = []
        for mask in product((False, True), repeat=len(base)):
            games = [flipped(g) if flag else g for flag, g in zip(mask, base)]
            if legs == 2:
                games += [flipped(g, 3) for g in games]
            options.append(games)
        feasible = 0
        for i in range(120):
            g = rng.choice(rng.choice(options))
            d = dict(teams=teams, legs=legs, scored=["K3"], max_streak=2+i%2,
                     tv_picks=[dict(id="tv", round=g["round"], teams=[g["home"], g["away"]],
                                    home=g["home"])])
            for key in ("home_required", "home_forbidden"):
                if rng.randrange(2):
                    d[key] = [dict(id=key, team=rng.choice(teams), rounds=[rng.randint(1, 3*legs)])]
            if i % 3 == 0:
                d["security_pairs"] = [dict(id="p", teams=rng.sample(teams, 2))]
            if i % 3 == 1:
                d["security_groups"] = [dict(id="g", teams=rng.sample(teams, 2), max_home=1)]
            costs = []
            for games in options:
                try:
                    costs.append(validate(d, games)["breaks"])
                except ValueError:
                    pass
            result = Quality(Season(d), None).reorient(rng.choice(options), monotonic()+1)
            if result is not None:
                feasible += 1
                if result not in options:
                    raise AssertionError("Zmieniono terminy par")
            expected = min(costs, default=None)
            actual = validate(d, result)["breaks"] if result is not None else None
            if actual != expected:
                raise AssertionError((i, d, expected, actual))
        print(legs, "rund,", feasible, "wykonalnych,", 120-feasible, "sprzecznych")


if __name__ == "__main__":
    main()
