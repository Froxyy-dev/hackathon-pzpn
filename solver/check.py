# SPDX-License-Identifier: MIT
"""Niezależna kontrola terminarza. Nie korzysta z modelu ani bibliotek solvera."""

from itertools import combinations, groupby, product


def validate(data: dict, matches: list) -> dict:
    """Sprawdź pełny sezon i zwróć breaks, K6, K7, K8. Błędny wynik zgłoś przez ValueError."""
    teams = data["teams"]
    n = len(teams)
    legs = data.get("legs", 1)
    if n % 2 and not data.get("allow_byes", False):
        raise ValueError("H1 – liga z nieparzystą liczbą drużyn wymaga allow_byes.")
    offset = n - 1 + n % 2
    total = legs * offset
    if not isinstance(matches, list) or len(matches) != total * (n // 2):
        raise ValueError(f"H2 – sezon wymaga {total * (n // 2)} meczów.")

    # Kolejki liczymy od 1. Rola klubu w kolejce to 1 (dom), −1 (wyjazd) lub 0 (pauza).
    roles = {team: [0] * (total + 1) for team in teams}
    counts = [0] * (total + 1)
    # Każda nieuporządkowana para ma mapę z numeru kolejki na gospodarza.
    meetings = {frozenset(pair): {} for pair in combinations(teams, 2)}
    for i, match in enumerate(matches, 1):
        if not isinstance(match, dict):
            raise ValueError(f"Mecz nr {i} nie jest obiektem JSON.")
        r = match.get("round")
        h, a = match.get("home"), match.get("away")
        if type(r) is not int or not 1 <= r <= total:
            raise ValueError(f"Mecz nr {i} ma nieprawidłowy numer kolejki.")
        if h == a or h not in teams or a not in teams:
            raise ValueError(f"Mecz nr {i} ma nieprawidłową parę drużyn.")
        if roles[h][r] or roles[a][r]:
            raise ValueError(f"H2 – w kolejce {r} drużyna występuje więcej niż raz.")
        roles[h][r], roles[a][r] = 1, -1
        counts[r] += 1
        meetings[frozenset((h, a))][r] = h

    for r in range(1, total + 1):
        if counts[r] != n // 2:
            raise ValueError(f"H2 – kolejka {r} wymaga {n // 2} meczów.")
    for pair, games in meetings.items():
        name = " – ".join(sorted(pair))
        if len(games) != legs:
            raise ValueError(f"H3 – niewłaściwa liczba spotkań pary {name}.")
        if legs == 2:
            r, s = sorted(games)
            if s - r != offset or games[r] == games[s]:
                raise ValueError(f"K1 – para {name} nie ma lustrzanego rewanżu.")

    if data.get("mode") == "in_season":
        for game in data["previous_schedule"]:
            r = game["round"]
            pair = frozenset((game["home"], game["away"]))
            if r <= data["played_rounds"] and meetings[pair].get(r) != game["home"]:
                raise ValueError("K23 – zmieniono rozegrany mecz.")

    for item in data.get("tv_picks", []) + data.get("new_tv_picks", []):
        r = item["round"]
        games = meetings[frozenset(item["teams"])]
        if r not in games or (item.get("home") is not None and games[r] != item["home"]):
            raise ValueError(f"H4 – naruszony wybór TV {item['id']} w kolejce {r}.")

    for field, code in (("security_pairs", "H5"), ("security_groups", "K17")):
        for item in data.get(field, []):
            limit = 1 if field == "security_pairs" else item["max_home"]
            for r in range(1, total + 1):
                if sum(roles[t][r] == 1 for t in item["teams"]) > limit:
                    raise ValueError(f"{code} – za wielu gospodarzy w kolejce {r} ({item['id']}).")

    for field, code in (("home_forbidden", "K13"), ("home_required", "K14")):
        for item in data.get(field, []):
            for r in item["rounds"]:
                if (roles[item["team"]][r] == 1) != (field == "home_required"):
                    raise ValueError(f"{code} – niespełniony warunek {item['id']} w kolejce {r}.")

    for item in data.get("forbidden_match", []):
        games = meetings[frozenset(item["teams"])]
        for r in item["rounds"]:
            if r in games:
                raise ValueError(f"K15 – niedozwolony mecz w kolejce {r} ({item['id']}).")
    for item in data.get("separated_matches", []):
        first, second = (meetings[frozenset(pair)] for pair in item["matches"])
        # Uwzględniamy również odstępy między meczem jesiennym i rewanżem drugiej pary.
        for r, s in product(first, second):
            if abs(r - s) < item["min_gap"]:
                raise ValueError(
                    f"K16 – zbyt mały odstęp między kolejkami {r} i {s} ({item['id']})."
                )

    result = {"breaks": 0, "K6": True, "K7": True, "K8": True}
    for team, seq in roles.items():
        # Pauza rozdziela serie. Styku jesieni i wiosny nie pomijamy.
        for role, streak in groupby(seq[1:]):
            if role and len(list(streak)) > data.get("max_streak", 3):
                raise ValueError(f"H6/K18 – za długa seria drużyny {team}.")
        breaks = [r for r in range(2, total + 1) if seq[r] and seq[r] == seq[r - 1]]
        result["breaks"] += len(breaks)
        if 2 in breaks or total in breaks:
            result["K6"] = False
        if len(breaks) > data.get("max_breaks_per_team", total):
            result["K7"] = False
        for start in range(1, total + 1, offset):
            mid = start + offset // 2
            if abs(sum(seq[start:mid])) > 1 or abs(sum(seq[mid : start + offset])) > 1:
                result["K8"] = False
    return result


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Sprawdź terminarz ze statusem FEASIBLE.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        test = json.loads(args.input.read_text(encoding="utf-8"))
        answer = json.loads(args.output.read_text(encoding="utf-8"))
        if answer.get("status") != "FEASIBLE":
            raise ValueError("Ten walidator sprawdza wyłącznie terminarze FEASIBLE.")
        print(json.dumps(validate(test, answer.get("matches"))))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Błąd walidacji – {exc}\n")
