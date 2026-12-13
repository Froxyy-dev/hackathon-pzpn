"""Reguły sezonu z formularza i czatu w prezentacji LockedIn."""

import itertools
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import openai_rules
from kolejka.model import Season
from ortools.sat.python import cp_model as cp

ROOT = Path(__file__).resolve().parent
original = json.loads(
    (ROOT / "public" / "fixtures.js").read_text().split("=", 1)[1].rstrip(";\n")
)[1]
teams = sorted(itertools.chain.from_iterable(original[0]))
types = {
    "home": 1,
    "away": 1,
    "tv": 2,
    "ban": 2,
    "security": 2,
    "separate": 4,
    "logic": 2,
}
lock = threading.Lock()
model = None


def valid(rule):
    kind = rule["kind"]
    clubs = rule["clubs"]
    if (
        kind not in types
        or len(clubs) != types[kind]
        or not set(clubs) <= set(teams)
        or len(set(clubs)) != len(clubs)
    ):
        raise ValueError("Sprawdź nazwy i liczbę różnych klubów w regule.")
    if kind == "logic":
        roles = rule.get("roles")
        if (
            rule.get("op") not in ("and", "or", "implies")
            or not isinstance(roles, list)
            or len(roles) != 2
            or not set(roles) <= {"home", "away"}
        ):
            raise ValueError("Sprawdź operator i role drużyn.")
        if type(rule["round"]) is int and rule["round"] == 0:
            return rule
    if type(rule["round"]) is not int or not 1 <= rule["round"] <= 34:
        raise ValueError("Wybierz kolejkę od 1 do 34.")
    return rule


def season_input(rules):
    """Przetłumacz pola formularza na format solvera konkursowego."""
    data = {"teams": teams, "legs": 2, "max_streak": 3}
    for index, raw in enumerate(rules):
        rule = valid(raw)
        clubs, k = rule["clubs"], rule["round"]
        if rule["kind"] == "logic":
            continue
        field, params = {
            "tv": ("tv_picks", {"teams": clubs, "home": clubs[0], "round": k}),
            "home": ("home_required", {"team": clubs[0], "rounds": [k]}),
            "away": ("home_forbidden", {"team": clubs[0], "rounds": [k]}),
            "ban": ("forbidden_match", {"teams": clubs, "rounds": [k]}),
            "security": ("security_pairs", {"teams": clubs}),
            "separate": (
                "separated_matches",
                {"matches": [clubs[:2], clubs[2:]], "min_gap": 1},
            ),
        }[rule["kind"]]
        data.setdefault(field, []).append(dict(id=str(index), **params))
    return data


def rounds_for(rule):
    return [rule["round"] - 1] if rule["round"] else range(34)


def add_logic(season, rule, gate):
    sides = {"home": season.h, "away": season.a}
    for k in rounds_for(rule):
        left, right = [
            sides[role][season.idx[club]][k]
            for club, role in zip(rule["clubs"], rule["roles"])
        ]
        if rule["op"] == "implies":
            season.model.add_implication(left, right).only_enforce_if(gate)
        elif rule["op"] == "or":
            season.model.add_bool_or([left, right]).only_enforce_if(gate)
        else:
            season.model.add_bool_and([left, right]).only_enforce_if(gate)


def schedule(rules, diagnose=False):
    season = Season(season_input(rules))
    model = season.model
    for index, rule in enumerate(rules):
        if rule["kind"] == "logic":
            gate = model.new_bool_var("")
            season.gates[str(index)] = gate
            add_logic(season, rule, gate)
    for gate in season.gates.values():
        if diagnose:
            model.add_assumption(gate)
        else:
            model.add(gate == 1)
    # Pary historyczne są wyłącznie podpowiedzią startową.
    for k, games in enumerate(original):
        pairs = {tuple(sorted(pair)) for pair in games}
        for (i, j), meetings in season.meet.items():
            model.add_hint(meetings[k], int((teams[i], teams[j]) in pairs))
        for i, club in enumerate(teams):
            model.add_hint(season.h[i][k], int(club in dict(games)))
    engine = cp.CpSolver()
    engine.parameters.max_time_in_seconds = 8
    engine.parameters.num_workers = 1 if diagnose else 2
    status = engine.solve(model)
    if status == cp.INFEASIBLE:
        if diagnose:
            core = set(engine.sufficient_assumptions_for_infeasibility())
            return {
                "conflict": sorted(
                    int(i) for i, gate in season.gates.items() if gate.index in core
                )
            }
        return {
            "error": "Reguły się wykluczają. Sprawdź gospodarzy, serie, kolejki i rewanże."
        }
    if status not in (cp.FEASIBLE, cp.OPTIMAL):
        return {
            "error": "Upłynął czas obliczeń. Nie udało się rozstrzygnąć, czy istnieje plan."
        }
    result = [[] for _ in range(season.total)]
    for game in season.extract(engine.value):
        result[game["round"] - 1].append((game["home"], game["away"]))
    for club in teams:
        run = "".join("H" if club in dict(g) else "A" for g in result)
        assert "HHHH" not in run and "AAAA" not in run
    assert all(set(result[k + 17]) == {(b, a) for a, b in result[k]} for k in range(17))
    assert all(sorted(t for p in games for t in p) == teams for games in result)
    assert len(set(itertools.chain(*result))) == 306
    for r in rules:
        c, k, kind = r["clubs"], r["round"] - 1, r["kind"]
        if kind == "logic":
            for index in rounds_for(r):
                hosts = dict(result[index])
                a, b = [
                    (club in hosts) == (role == "home")
                    for club, role in zip(c, r["roles"])
                ]
                assert {"implies": not a or b, "and": a and b, "or": a or b}[r["op"]]
        if kind in ("home", "away"):
            assert (c[0] in dict(result[k])) == (kind == "home")
        if kind == "tv":
            assert tuple(c) in result[k]
        if kind == "ban":
            assert all(set(p) != set(c) for p in result[k])
        if kind == "security":
            assert all(not set(c) <= set(dict(g)) for g in result)
        if kind == "separate":
            for g in result:
                sets = [set(p) for p in g]
                assert not (set(c[:2]) in sets and set(c[2:]) in sets)
    return {"rounds": result}


def interpret(text):
    global model
    with lock:
        if model is None or model.poll() is not None:
            model = subprocess.Popen(
                [os.environ.get("NODE", "node"), str(ROOT / "assistant.mjs")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
            )
        print(json.dumps({"text": text, "teams": teams}), file=model.stdin, flush=True)
        while line := model.stdout.readline():
            if line.startswith("RESULT "):
                r = json.loads(line[7:])
                if r.get("kind") == "unknown":
                    raise ValueError(
                        "Nie rozpoznano reguły. Podaj kluby i numer kolejki lub wybierz formularz."
                    )
                return valid(r)
    raise ValueError(
        "Model nie jest gotowy. Skorzystaj z formularza lub spróbuj ponownie."
    )


def provider():
    if openai_rules.api_key():
        return "OpenAI · GPT-4.1 mini"
    ai = Path(os.getenv("AI_DIR", Path.home() / ".local/share/lockedin-demo/ai"))
    if (
        (ai / "qwen.gguf").is_file()
        and (ai / "node_modules/node-llama-cpp").is_dir()
        and shutil.which(os.getenv("NODE", "node"))
    ):
        return "Qwen lokalnie"
    return None


def handle(path, data):
    if path == "/plan":
        return schedule(data["rules"], diagnose=data.get("diagnose") is True)
    name = provider()
    if path == "/provider":
        return {"provider": name}
    if not name:
        return {"error": "Brak modelu. Skorzystaj z parsera lub formularza."}
    text = data["text"][:320].strip()
    key = openai_rules.api_key()
    rule = valid(openai_rules.translate(text, teams, key)) if key else interpret(text)
    return dict(rule, provider=name)
