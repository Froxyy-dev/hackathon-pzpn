"""Przekazywanie trudnych instancji syntetycznych do rankingu."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from solver import solve
from stress import measure, odd_instance, split_instance
from verify_group_constraints import mixed, stadiums
from verify_partial_groups import partial
from verify_repair_runs import broadcasts

OUT = Path(__file__).resolve().parent / "out/challenge"


def enqueue(data, games, family, seed, description, evidence):
    measure(data, games)
    category, = data["scored"]
    name = f"{category}_{family}_{len(data['teams'])}_{seed}"
    dest = OUT / "candidates/live" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(id=name, category=category, family=family, seed=seed,
                description=description, evidence=evidence, expected_status="FEASIBLE")
    if dest.exists():
        if json.loads((dest / "input.json").read_text()) != data:
            raise ValueError(f"Kolizja {name}")
        return
    with TemporaryDirectory(dir=OUT) as tmp:
        folder = Path(tmp) / name
        folder.mkdir()
        for key, obj in dict(input=data, meta=meta, witness=dict(status="FEASIBLE", matches=games)).items():
            (folder / f"{key}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n")
        folder.rename(dest)
    print("dodano", name, flush=True)


def repair(seed, n, density, evidence, instance=None):
    data, games, dates = instance or broadcasts(seed, n, density)
    enqueue(data, games, f"broadcast{density}", seed,
            f"Po sześciu kolejkach zamknięcia stadionów i po {density} transmisji "
            f"w każdej z {len(dates)} zmienianych kolejek.", evidence)


def recent():
    for seed in [90002, 91026, 91036, 92034, 92076, 92020, 92059]:
        density = 3 if seed < 91000 else 4 if seed < 92000 else 5+seed%3
        repair(seed, 25, density, "verify_repair_runs.broadcasts, seria gęstych transmisji")
    for n, seed in [(25,79000), (24,79001), (25,83001), (24,83003)]:
        data = mixed(n,seed) if seed < 83000 else partial(n,seed,.2)
        _, games = odd_instance("K4",seed,n) if n%2 else split_instance("K3",seed,n)
        enqueue(data, games, "mixed" if seed < 83000 else "partial", seed,
                "Ograniczenia terminów par, ról i transmisji w podzielonej lidze.",
                "verify_group_constraints.mixed lub verify_partial_groups.partial(0.2)")
    for seed in [77056, 77085, 78193]:
        data = stadiums(25, seed)
        enqueue(data, solve(data, 3)["matches"], "stadiums", seed,
                "Dwie rundy z pauzami, wymuszone role i transmisje.",
                "verify_group_constraints.stadiums")


def loop(start, count):
    for seed in range(start, start+count):
        n = 25 if seed%4 else 16
        density = 2+seed%5
        case = broadcasts(seed,n,density)
        data, games, _ = case
        cost = measure(data, games)
        trace = []
        t = monotonic()
        def publish(answer):
            trace.append((round(monotonic()-t, 4), measure(data,answer["matches"])))
        try:
            answer = solve(data,4,publish)
            result = measure(data,answer["matches"])
            if trace and result > min(x[1] for x in trace):
                raise ValueError("utrata lepszego wyniku")
            first, value = trace[0] if trace else (round(monotonic()-t,4), result)
            evidence = f"4 s, pierwszy po {first} s, zmiany {value} → {result}, konstrukcja {cost}"
            keep = first >= 1.5 or result > cost or value-result >= 10
        except Exception as exc:
            keep, evidence = True, repr(exc)
        print(seed,n,density,evidence,flush=True)
        if keep:
            repair(seed,n,density,evidence,case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",type=int,default=93000)
    parser.add_argument("--count",type=int,default=0)
    args = parser.parse_args()
    if args.count:
        loop(args.start,args.count)
    else:
        recent()
