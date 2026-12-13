"""Kontrola ścieżki prezentacji. Wymaga lokalnego serwera z ./demo/run."""

import json
import urllib.request
from itertools import chain

HOST = "http://127.0.0.1:8765"


def post(endpoint, payload):
    req = urllib.request.Request(
        HOST + endpoint,
        json.dumps(payload).encode(),
        {"Origin": HOST, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)


if __name__ == "__main__":
    motor = post("/ai", {"text": "Motor ma rozpocząć sezon u siebie"})
    assert (motor["kind"], motor["clubs"], motor["round"]) == ("home", ["Motor"], 1)
    rules = [
        motor,
        {"kind": "away", "clubs": ["Legia"], "round": 4},
        {"kind": "tv", "clubs": ["Lech", "Legia"], "round": 15},
        {"kind": "tv", "clubs": ["Jagiellonia", "Raków"], "round": 15},
    ]
    rounds = post("/plan", {"rules": rules})["rounds"]
    assert len(rounds) == 34
    assert len(set(map(tuple, chain.from_iterable(rounds)))) == 306
    assert "Motor" in dict(rounds[0]) and "Legia" not in dict(rounds[3])
    assert dict(rounds[14])["Lech"] == "Legia"
    assert dict(rounds[14])["Jagiellonia"] == "Raków"
    logic = post(
        "/ai",
        {"text": "Jeśli Motor gra u siebie w 1. kolejce, to Lech gra na wyjeździe."},
    )
    assert logic["kind"] == "logic" and logic["op"] == "implies" and logic["round"] == 1
    assert logic["clubs"] == ["Motor", "Lech"] and logic["roles"] == ["home", "away"]
    for op in ("implies", "and", "or"):
        rule = dict(logic, op=op)
        first = post("/plan", {"rules": rules + [rule]})["rounds"][0]
        if op != "or":
            assert "Lech" not in dict(first)
        conflict = [
            rule,
            {"kind": "away" if op == "or" else "home", "clubs": ["Motor"], "round": 1},
            {"kind": "home", "clubs": ["Lech"], "round": 1},
        ]
        assert "wykluczają" in post("/plan", {"rules": conflict})["error"]
    season = post("/plan", {"rules": [dict(logic, round=0)]})["rounds"]
    assert all("Motor" not in dict(g) or "Lech" not in dict(g) for g in season)
    assert "error" in post("/plan", {"rules": [dict(logic, op="invalid")]})
    rules.append({"kind": "away", "clubs": ["Motor"], "round": 1})
    assert "wykluczają" in post("/plan", {"rules": rules})["error"]
    print("OK · model, 306 spotkań, wymagania nadawcy, ⇒ ∧ ∨, cały sezon i konflikty")
