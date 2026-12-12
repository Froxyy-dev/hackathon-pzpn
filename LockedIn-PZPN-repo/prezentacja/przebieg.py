"""Przykład ze slajdów. Uruchom z repozytorium poleceniem python prezentacja/przebieg.py."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from check import validate
from server import suggest_pick
from solver import solve


def main():
    data = json.loads((ROOT / "examples/conflict.json").read_text())
    ids = solve(data, seconds=4).get("conflict", [])
    if set(ids) != {"TV1", "TV2", "TV3", "TV4"}:
        raise ValueError(f"Nieoczekiwany konflikt {ids}")
    print("Sprzeczność przy aktywnych TV1–TV4 i B1. Rdzeń", ", ".join(sorted(ids)))
    for field in ("security_pairs", "tv_picks"):
        for removed in data[field]:
            remaining = [p for p in data[field] if p != removed]
            variant = dict(data, **{field: remaining})
            status = solve(variant, seconds=4)["status"]
            print(f'  bez {removed["id"]}  {status}')
            expected = "INFEASIBLE_PROVEN" if field == "security_pairs" else "FEASIBLE"
            if status != expected:
                raise ValueError("Nie udało się potwierdzić wyniku próby.")
    print("Sugestia panelu", suggest_pick(data, ids))
    print("Sprawdzamy zmianę TV3 z kolejki 1 na 2 i włączamy cel K5.")
    for p in data["tv_picks"]:
        if p["id"] == "TV3":
            p["round"] = 2
    data["scored"] = ["K5"]
    costs = []

    def report(answer):
        if answer["status"] != "FEASIBLE":
            raise ValueError(answer)
        games = sorted(answer["matches"], key=lambda g: g["round"])
        costs.append(validate(data, games)["breaks"])
        roles = " ".join("D" if g["home"] == "Polonia" else "W" for g in games
                         if "Polonia" in (g["home"], g["away"]))
        print(f"  Przerwy w lidze {costs[-1]:2}    Polonia   {roles}")
        if len(costs) == 1:
            for t in (1, 2, 5):
                pairs = [g["home"] + "–" + g["away"] for g in games if g["round"] == t]
                print(f'    K{t}   ' + "   ".join(pairs))

    solve(data, seconds=5, on_result=report)
    if not costs or costs[-1] != 6:
        raise ValueError(f"Nie osiągnięto dolnej granicy w tym przebiegu. Wyniki {costs}")


if __name__ == "__main__":
    main()
