# SPDX-License-Identifier: MIT
"""Sprawdź, czy zmiana identyfikatorów i permutacja wejść wpływa na wyniki."""
import argparse
from copy import deepcopy
from pathlib import Path
from random import Random
import sys
from time import monotonic

from solver import solve, HARD


def permute(original, rng):
    data = deepcopy(original)
    tokens = [f"Klub-{rng.getrandbits(48):012x}" for _ in data["teams"]]
    ids, names = {}, dict(zip(data["teams"], tokens))
    data["teams"] = tokens
    rng.shuffle(data["teams"])
    for game in data.get("previous_schedule", []):
        for key in ("home", "away"):
            game[key] = names[game[key]]
    for field in HARD + ("new_tv_picks",):
        if field not in data:
            continue
        rng.shuffle(data[field])
        for item in data[field]:
            label = f"id-{rng.getrandbits(48):012x}"
            ids[label], item["id"] = item["id"], label
            for key in ("home", "team"):
                if item.get(key) is not None:
                    item[key] = names[item[key]]
            if "teams" in item:
                item["teams"] = [names[t] for t in item["teams"]]
                rng.shuffle(item["teams"])
            if "matches" in item:
                item["matches"] = [[names[t] for t in pair] for pair in item["matches"]]
                rng.shuffle(item["matches"])
            if "rounds" in item:
                rng.shuffle(item["rounds"])
    return data, {v: k for k, v in names.items()}, ids


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package", type=Path)
    cli.add_argument("--seeds", type=int, default=3)
    args = cli.parse_args()
    if args.seeds < 1:
        cli.error("Liczba powtórzeń musi być dodatnia.")
    sys.path.insert(0, str(args.package.resolve()))
    from validator import load_json, validate
    folder = args.package / "tests"
    cases = load_json(folder / "index.json")
    failures = 0
    for seed in range(args.seeds):
        rng = Random(8917+seed)
        passed = complete = 0
        longest = (0, None)
        for row in cases:
            original = load_json(folder / row["input"])
            data, names, ids = permute(original, rng)
            t = monotonic()
            answer = solve(data)
            longest = max(longest, (monotonic() - t, row["test"]))
            # Przywróć oryginalne nazwy wyłącznie na potrzeby oceny.
            for game in answer.get("matches", []):
                for key in ("home", "away"):
                    game[key] = names[game[key]]
            if "conflict" in answer:
                answer["conflict"] = [ids[i] for i in answer["conflict"]]
            report = validate(original, answer, load_json(folder / row["expected"]))
            passed += (report["verdict"] == "PASS")
            if report["verdict"] == "PASS" and all(
                    v["score"] == 1 for v in report["conditions"].values()):
                complete += 1
            else:
                print("Do sprawdzenia", seed, row["test"], report["verdict"], flush=True)
                failures += 1
        print(f"Seed {8917+seed} • PASS {passed}/{len(cases)}, pełna ocena {complete}/{len(cases)}, "
              f"najdłużej {longest[1]} {longest[0]:.3f} s", flush=True)
    return int(failures > 0)


if __name__ == "__main__":
    sys.exit(main())
