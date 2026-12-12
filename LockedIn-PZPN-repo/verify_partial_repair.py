"""Próby K23, w których nie da się przełożyć całych kolejek."""
from argparse import ArgumentParser
from itertools import combinations
from random import Random

from verify_generalization import matchings, measure, orient
from verify_repair_starts import trial


def mix(plan, n, rng):
    # W każdej parze kolejek zamieniamy tylko część par. Pauzę
    # traktujemy jak mecz z dodatkowym klubem w grafie pomocniczym.
    rounds = list(range(7,n+n%2))
    candidates = list(combinations(rounds,2))
    rng.shuffle(candidates)
    result = list(plan)
    trades = 0
    for a,b in candidates:
        selected = [(t,i,j) for t,i,j in result if t in (a,b)]
        adj = [set() for _ in range(n+n%2)]
        for t,i,j in selected:
            adj[i].add(j)
            adj[j].add(i)
        if n%2:
            for i in range(n):
                if len(adj[i]) == 1:
                    adj[i].add(n)
                    adj[n].add(i)
        part = {rng.randrange(n)}
        stack = list(part)
        while stack:
            i = stack.pop()
            stack.extend(adj[i]-part)
            part.update(adj[i])
        if len(part) == len(adj):
            continue
        result = [(a+b-t if t in (a,b) and i in part else t,i,j) for t,i,j in result]
        trades += 1
        if trades >= len(rounds):
            break
    return result


def partial_repair(n,seed):
    rng = Random(seed)
    names = [f"Klub {i}" for i in rng.sample(range(10000),n)]
    plan = matchings(n,rng)
    old = orient(plan,names,1,rng)
    base = dict(schema_version="1.0",teams=names,legs=1,allow_byes=bool(n%2),scored=[])
    measure(base,old)
    past = {(g["round"],g["home"],g["away"]) for g in old}
    for _ in range(50):
        current = mix(plan,n,rng)
        try:
            games = orient(current,names,1,rng,past)
        except ValueError:
            continue
        future = [i for i,g in enumerate(games) if g["round"]>6]
        moved = [i for i in future if games[i]["round"] != old[i]["round"]]
        rng.shuffle(moved)
        split = next(((i,j) for i in moved for j in future if old[i]["round"] == old[j]["round"]
                      and games[i]["round"] != games[j]["round"]),None)
        if not split:
            continue
        more = [i for i in moved if i not in split]
        chosen = [*split,*more[:n-2]]
        closed = [g for g in games if g["round"]>6 and any(
            t==g["round"] and a==g["away"] for t,a,b in past)]
        if len(closed) < n//2:
            continue
        data = dict(base,mode="in_season",played_rounds=6,previous_schedule=old,scored=["K23"])
        data["new_tv_picks"] = [dict(id=f"v{k}",teams=[games[i]["away"],games[i]["home"]],
                                      round=games[i]["round"],home=games[i]["home"])
                                for k,i in enumerate(chosen)]
        data["home_forbidden"] = [dict(id=f"x{k}",team=g["away"],rounds=[g["round"]])
                                  for k,g in enumerate(rng.sample(closed,n//2))]
        rng.shuffle(names)
        measure(data,games)
        return data,games
    raise RuntimeError(f"Brak poprawnej konstrukcji dla {seed}")


if __name__ == "__main__":
    from solver import solve, remap_rounds
    from time import monotonic
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--count",type=int,default=10)
    cli.add_argument("--start",type=int,default=108000)
    cli.add_argument("--seconds",type=float,default=4)
    cli.add_argument("--feed",action="store_true")
    args = cli.parse_args()
    for seed in range(args.start,args.start+args.count):
        for n in (25,16):
            d,w = partial_repair(n,seed)
            assert remap_rounds(d,monotonic()+1) is None
            ref = measure(d,w)
            try:
                first,cost,last = trial(solve,d,args.seconds)
                note = f"{first} s, zmiany {cost} → {last}, konstrukcja {ref}"
                keep = first > args.seconds/2 or last > ref
            except ValueError as exc:
                note,keep = str(exc),True
            print(seed,n,note,flush=True)
            if args.feed and keep:
                from feed_cases import enqueue
                enqueue(d,w,"partial_repair",seed,
                        "Nowe transmisje przenoszą mecze tej samej kolejki na różne terminy.",note)
