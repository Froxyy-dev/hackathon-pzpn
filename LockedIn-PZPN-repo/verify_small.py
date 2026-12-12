# SPDX-License-Identifier: MIT
"""Porównaj CP-SAT z wyczerpującym przeglądem 384 kalendarzy dla n=4."""
from collections import Counter
from itertools import permutations, product
from random import Random

from solver import HARD, solve
from check import validate


def enumerate_matches(legs):
    for rounds in permutations([("AB", "CD"), ("AC", "BD"), ("AD", "BC")]):
        for orientation in product([-1, 1], repeat=6):
            games = []
            for r, pairs in enumerate(rounds):
                for j, pair in enumerate(pairs):
                    a, b = pair[::orientation[2*r+j]]
                    games.append(dict(round=r+1, home=a, away=b))
                    if legs == 2:
                        games.append(dict(round=r+4, home=b, away=a))
            yield games


def exists(data, choices):
    for games in choices:
        try:
            validate(data, games)
        except ValueError:
            continue
        return True
    return False


def subset(data, keys):
    result = dict(data)
    for key in HARD:
        result[key] = [x for x in data.get(key, []) if x["id"] in keys]
    return result


def random_case(legs, rng):
    teams = list("ABCD")
    data = dict(teams=teams, legs=legs, max_streak=rng.randint(1, 3), scored=["K19", "K20"])
    for i in range(rng.randint(1, 5)):
        key = rng.choice(HARD)
        pair = rng.sample(teams, 2)
        r = rng.randint(1, 3*legs)
        row = dict(id=str(i))
        if key == "tv_picks":
            row.update(teams=pair, round=r)
            home = rng.choice(pair+[None])
            if home:
                row["home"] = home
        if key == "security_pairs":
            row.update(teams=pair)
        if key == "forbidden_match":
            row.update(teams=pair, rounds=[r])
        if key == "security_groups":
            row.update(teams=rng.sample(teams, 3), max_home=rng.randint(1, 2))
        if key in ("home_required", "home_forbidden"):
            row.update(team=pair[0], rounds=[r])
        if key == "separated_matches":
            row.update(matches=[pair, rng.sample(teams, 2)], min_gap=rng.randint(1, 3))
        data.setdefault(key, []).append(row)
    return data


if __name__ == "__main__":
    rng = Random(577)
    stats = Counter()
    for legs in (1, 2):
        possible = list(enumerate_matches(legs))
        for test in range(75):
            d = random_case(legs, rng)
            out = solve(d, seconds=1)
            stats[out["status"]] += 1
            good = exists(d, possible)
            assert out["status"] == ("FEASIBLE" if good else "INFEASIBLE_PROVEN"), (d, out)
            if not good:
                ids = set(out["conflict"])
                assert not exists(subset(d, ids), possible), (d, out)
                for key in ids:
                    assert exists(subset(d, ids-{key}), possible), (d, out)
    print(dict(stats))
