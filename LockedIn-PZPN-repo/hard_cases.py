"""Odtwarzanie syntetycznych testów etapu 2. Python 3.12, requirements.txt, python -B hard_cases.py."""
import json
from pathlib import Path

import stress
from pzpn2026.validator import PASS, validate

ROOT = Path(__file__).resolve().parent / "out/challenge/candidates/current"


def save(family, seed, data, games, description, evidence, **certificate):
    category, = data["scored"]
    size = len(data["teams"])
    name = f"{category}_{family}_{size}_{seed}"
    if category == "K23":
        # Zamknięcie faktycznie narusza poprzedni plan, a nowe transmisje dotyczą przyszłości.
        if (data["played_rounds"] != 6 or data["mode"] != "in_season" or data["legs"] != 1
                or not data["new_tv_picks"] or any(p["round"] <= 6 for p in data["new_tv_picks"])
                or not any(p["team"] == g["home"] and g["round"] in p["rounds"]
                           for p in data["home_forbidden"] for g in data["previous_schedule"])):
            raise ValueError(name)
    if certificate:
        check_proof(data, **certificate)
        witness = dict(status="INFEASIBLE_PROVEN", conflict=[p["id"] for p in data["tv_picks"]])
        # Walidator sprawdza odpowiedź względem statusu, sam nie dowodzi sprzeczności.
        report = validate(data, witness, dict(status=witness["status"]))
    else:
        witness = dict(status="FEASIBLE", matches=games)
        report = validate(data, witness)
    if report["verdict"] != PASS or size not in stress.SIZES[category]:
        raise ValueError((name, report))
    meta = dict(id=name, category=category, family=family, seed=seed,
                description=description, evidence=evidence, expected_status=witness["status"], **certificate)
    folder = ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    for key, obj in (("input", data), ("witness", witness), ("meta", meta)):
        (folder / f"{key}.json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def even_leagues():
    for seed, seconds, v1, v11 in [
        (15011, 20, 256, 150), (15042, 4, 194, 62), (17008, 20, 40, 32),
        (17009, 20, 92, 76), (17011, 20, 232, 86),
    ]:
        data, games = stress.dense_instance("K3", seed, 24)
        structure = "Dwie grupy po 12 klubów" if seed % 4 < 2 else "Zamiana sąsiednich kolejek"
        mirror = " i lustrzane rewanże" if data["legs"] == 2 else ""
        save("dense", seed, data, games, f"{structure}{mirror}. TV ustala terminy 110 par.",
             f"out/v1-study/results.csv, dense-{seed}-{seconds}. W próbie z limitem {seconds} s "
             f"v1 uzyskała {v1} przerw, v11 uzyskała {v11}.")

    for n, seed, generator, report, evidence in [
        (16, 12009, stress.split_instance, "k3-partial", "v4 i v5 uzyskały po 62 przerwy"),
        (24, 23011, stress.split_instance, "k3-block", "v7 uzyskała 94 przerwy, v8 uzyskała 76"),
        (20, 12005, stress.mixed_instance, "k3-partial", "v4 uzyskała 68 przerw, v5 uzyskała 60"),
        (24, 6123, stress.mixed_instance, "stress-6120", "po 5 s odnotowano 260 przerw"),
        (24, 6146, stress.mixed_instance, "stress-6120", "po 5 s odnotowano 140 przerw"),
    ]:
        data, games = generator("K3", seed, n)
        split = generator is stress.split_instance
        desc = ("Najpierw rozgrywki w dwóch grupach, potem spotkania między nimi."
                if split else "Terminy TV, odstępy między parami i ograniczenia gospodarzy.")
        save("split" if split else "mixed", seed, data, games, desc,
             f"reports/{report}.csv, seed {seed}, {evidence}. "
             f"Świadek ma {stress.measure(data, games)} przerw.")

    for n, seed, before, after in [(16, 87035, 86, 78), (20, 87030, 50, 44)]:
        data, games = stress.dense_instance("K3", seed, n, random_density=True)
        save("dense_random", seed, data, games,
             f"TV wyznacza terminy {len(data['tv_picks'])} par, tylko część ma ustalonego gospodarza.",
             f"reports/k3-dense-v24.csv, seed {seed}. V23 uzyskała {before} przerw, v24 uzyskała {after}.")


def shuffled():
    for category, n, seed, evidence in [
        ("K3", 16, 62013, "out/shuffle-16-v16.jsonl, pierwszy wynik po 3,17 s."),
        ("K3", 20, 63003, "out/shuffle-20-v16.jsonl, pierwszy wynik po 3,768 s."),
        ("K3", 24, 60012, "reports/k3-shuffled.csv, v15 uzyskała 226 przerw, v16 uzyskała 160."),
        ("K4", 25, 65011, "out/shuffle-25-v17.jsonl, pierwszy wynik po 0,891 s."),
        ("K4", 25, 65008, "out/shuffle-25-v17.jsonl, pierwszy wynik po 0,286 s."),
        ("K4", 25, 65005, "out/shuffle-25-v17.jsonl, pierwszy wynik po 0,384 s."),
    ]:
        data, games = stress.shuffled_instance(category, seed, n)
        save("shuffled", seed, data, games,
             f"Przetasowane kolejki i role dobrane przez CP-SAT. Liczba transmisji wynosi "
             f"{len(data['tv_picks'])}, liczba rund wynosi {data['legs']}.", evidence)


def check_proof(data, proof_type, rounds, teams, proof):
    """Dolne ograniczenie liczby meczów w grupie po wyłączeniu klubów zajętych przez TV."""
    group = set(teams)
    if not proof or len(set(rounds)) != len(rounds) or not group <= set(data["teams"]):
        raise ValueError("Niepoprawny certyfikat")
    required = 0
    for t in rounds:
        occupied = {a for p in data["tv_picks"] if p["round"] == t for a in p["teams"]}
        free = set(data["teams"]) - occupied
        if not 1 <= t <= len(data["teams"]) or not group <= free:
            raise ValueError(t)
        outside = len(free - group)
        if proof_type == "bye_hall" and outside:
            raise ValueError(free)
        required += max(0, (len(group) - outside) // 2)
    if proof_type == "bye_hall" and len(rounds) > len(group):
        return
    if proof_type == "pair_capacity" and required > len(group)*(len(group)-1)//2:
        return
    raise ValueError("Brak dowodu sprzeczności")


def odd_leagues():
    from verify_byes import instances

    for n, seed in [(9, 10500), (17, 10501), (25, 10535), (25, 36131)]:
        data, games = stress.odd_instance("K4", seed, n)
        source = "out/odd-v11-36000.jsonl" if seed == 36131 else "reports/k4-odd-groups.csv"
        save("odd", seed, data, games,
             "Dwie grupy z fikcyjnym klubem wyznaczającym pauzy. Grupy bezpieczeństwa ograniczają gospodarzy.",
             f"{source}, seed {seed}, {n} klubów. W historycznej próbie uzyskano FEASIBLE.")

    for n, seed in [(9, 10501), (17, 10500)]:
        data, _ = instances(n, seed)
        _, games = stress.odd_instance("K4", seed, n)
        save("bye_control", seed, data, games, "Dwie pełne kolejki TV wymuszają różne pauzy.",
             "Kontrola dodatnia z verify_byes.instances. Pełny terminarz potwierdza wykonalność.")

    for k in (10, 12):
        teams = [f"C{i}" for i in range(25)]
        m = k - 1
        picks = [dict(id=f"v{i}", teams=[g["home"], g["away"]], round=g["round"])
                 for i, g in enumerate(stress.circle(teams[m:], 1)) if g["round"] <= k]
        for near in (False, True):
            data = dict(teams=teams, legs=1, allow_byes=True, scored=["K4"],
                        tv_picks=picks[:-1] if near else picks)
            kind = "pair_capacity" if near else "bye_hall"
            if near:
                proof = (f"W pierwszych {m} kolejkach TV zajmuje cały zbiór poza grupą C0–C{m-1}. "
                         f"Liczba spotkań w grupie wynosi zatem {m} × {m//2} = {m*(m-1)//2}. To wyczerpuje wszystkie pary. "
                         f"W kolejce {k} ma tylko dwóch dostępnych rywali spoza grupy i jedną pauzę. "
                         f"Pozostałe {m-3} klubów musiałoby ponownie zagrać ze sobą, co jest zabronione.")
            else:
                proof = (f"W każdej z pierwszych {k} kolejek TV zajmuje wszystkie kluby poza C0–C{m-1}. "
                         f"Potrzeba {k} różnych pauzujących klubów, a dostępnych jest tylko {m}.")
            source = f"out/hall-v1/K4-{k}" + ("-near" if near else "")
            later = "UNKNOWN" if near else "INFEASIBLE_PROVEN"
            save(kind, k, data, None,
                 "Zwolniono jedną parę w ostatniej kolejce bloku." if near else
                 "Transmisje ograniczają zbiór klubów mogących pauzować.",
                 f"{source}, v1 zwróciła UNKNOWN, v11 zwróciła {later}. Parametr seed to długość bloku.",
                 proof_type=kind, proof=proof, rounds=list(range(1, k+1)), teams=teams[:m])


def repairs():
    for n, seed, length, result in [
        (25, 54002, 7, "v14 zwróciła UNKNOWN, kolejny wariant uzyskał 42 zmiany"),
        (25, 54005, 8, "v14 uzyskała 47 zmian, kolejny wariant 36"),
        (25, 54002, 16, "v14 uzyskała 91 zmian, kolejny wariant 76"),
        (25, 51004, 17, "pierwszy wynik v14 miał 204 zmiany, końcowy 93"),
        (25, 51000, 19, "pierwszy wynik v14 miał 92 zmiany, końcowy 89"),
        (16, 54000, 9, "pierwszy wynik v14 miał 53 zmiany, końcowy 37"),
    ]:
        data, games = stress.repair_block(seed, n, length)
        save(f"block{length}", seed, data, games,
             f"Rotacja kolejnych terminów. Długość bloku wynosi {length}. Każdy termin ma jedną nową transmisję.",
             f"reports/k23-block.csv, seed {seed}, blok {length}. W tej próbie {result}.")

    for n, seed, length, evidence in [
        (25, 30061, 6, "out/v1-study/results.csv, przy 6 s v1 uzyskała 52 zmiany, v11 uzyskała 36."),
        (25, 30094, 6, "out/v1-study/results.csv, przy 20 s v1 uzyskała 41 zmian, v11 uzyskała 31."),
        (16, 26004, 4, "out/v9-review-4-16.jsonl, pierwszy wynik miał 18 zmian."),
        (16, 26004, 5, "out/v9-review-5-16.jsonl, pierwszy wynik miał 26 zmian."),
        (16, 26000, 6, "out/v9-review-6-16.jsonl, pierwszy wynik miał 23 zmiany."),
    ]:
        data, games = stress.repair_cycle(seed, n, length)
        save(f"cycle{length}", seed, data, games,
             f"Liczba przyszłych kolejek w cyklu wynosi {length}. Nowe transmisje obejmują wszystkie poza jedną.",
             evidence)


if __name__ == "__main__":
    even_leagues()
    shuffled()
    odd_leagues()
    repairs()
