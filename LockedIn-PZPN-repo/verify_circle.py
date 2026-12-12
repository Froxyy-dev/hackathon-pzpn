# SPDX-License-Identifier: MIT
"""Kontrola rekonstrukcji koła na niezależnych permutacjach kolejek."""
from random import Random
from time import monotonic

from solver import permuted_circle
from stress import check_schedule
from verify_fresh import circle


def shuffled(n, seed):
    rng = Random(seed)
    teams = [f"Club {i}" for i in range(n)]
    r = n - 1
    legs = 1 + seed % 2
    games = circle(teams, legs)
    rng.shuffle(teams)
    order = list(range(r))
    rng.shuffle(order)
    for game in games:
        leg, t = divmod(game["round"] - 1, r)
        game["round"] = leg*r + order[t] + 1
    # Izolujemy dowolną permutację od warunku serii. Pełny stress --dense
    # sprawdza standardowy limit trzech kolejnych meczów w tej samej roli.
    data = dict(teams=teams, legs=legs, scored=["K3"], max_streak=legs*r, tv_picks=[])
    for i, g in enumerate(rng.sample(games[:n*r//2], n*r//3)):
        second = legs == 2 and rng.randrange(2)
        pair = [g["home"], g["away"]]
        rng.shuffle(pair)
        pick = dict(id=f"tv{i}", teams=pair, round=g["round"] + second*r)
        if i % 2:
            pick["home"] = g["away"] if second else g["home"]
        data["tv_picks"].append(pick)
    check_schedule(data, games)
    return data


def main():
    for n in (16, 20, 24):
        hits = 0
        for seed in range(16000, 16032):
            data = shuffled(n, seed)
            games = permuted_circle(data, monotonic()+1)
            if games:
                check_schedule(data, games)
                hits += 1
        print(n, hits, "/ 32")
        if hits != 32:
            raise RuntimeError("Niepełna rekonstrukcja")
        first = data["tv_picks"][1]
        data["home_forbidden"] = [dict(id="blocked", team=first["home"], rounds=[first["round"]])]
        if permuted_circle(data, monotonic()+1) is not None:
            raise RuntimeError("Sprzeczność TV i zamknięcia stadionu")


if __name__ == "__main__":
    main()
