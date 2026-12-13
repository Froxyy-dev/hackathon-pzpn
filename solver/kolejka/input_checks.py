# SPDX-License-Identifier: MIT
"""Kontrola formatu przed obliczeniami. Sprzeczne, lecz poprawne reguły rozstrzyga solver."""

from .model import HARD


def checked_input(data):
    """Zwróć dane do obliczeń. Tak jak walidator PZPN pomijamy błędne pole scored."""
    teams = data.get("teams") if isinstance(data, dict) else None
    if not isinstance(teams, list) or len(teams) < 2:
        raise ValueError("teams wymaga listy co najmniej dwóch drużyn.")
    if any(not isinstance(team, str) or not team for team in teams):
        raise ValueError("teams zawiera brakującą lub nietekstową nazwę drużyny.")
    if len(set(teams)) != len(teams):
        raise ValueError("teams zawiera powtórzoną nazwę drużyny.")
    legs = data.get("legs", 1)
    if type(legs) is not int or legs not in (1, 2):
        raise ValueError("legs wymaga liczby 1 albo 2.")
    scored = data.get("scored", [])
    if not isinstance(scored, list) or not all(isinstance(code, str) for code in scored):
        data = dict(data, scored=[])
    if type(data.get("allow_byes", False)) is not bool:
        raise ValueError("allow_byes wymaga wartości true lub false.")
    streak = data.get("max_streak", 3)
    if type(streak) is not int or streak < 1:
        raise ValueError("max_streak wymaga dodatniej liczby całkowitej.")

    limit = data.get("max_breaks_per_team", 0)
    if type(limit) is not int or limit < 0:
        raise ValueError("max_breaks_per_team wymaga nieujemnej liczby całkowitej.")
    total = legs * (len(teams) - 1 + len(teams) % 2)
    if "K23" in data.get("scored", []):
        check_repair(data, teams, total)
    for field in (*HARD, "new_tv_picks"):
        rules = data.get(field, [])
        if not isinstance(rules, list):
            raise ValueError(f"{field} wymaga listy reguł.")
        for i, rule in enumerate(rules):
            if not isinstance(rule, dict) or not isinstance(rule.get("id"), str) or not rule["id"]:
                raise ValueError(f"{field}[{i}] wymaga obiektu z tekstowym id.")
            check_rule(field, rule, teams, total)
    return data


def check_repair(data, teams, total):
    played = data.get("played_rounds")
    if data.get("mode") != "in_season" or data.get("legs", 1) != 1:
        raise ValueError("K23 wymaga mode=in_season i jednej rundy.")
    if type(played) is not int or not 1 <= played < total:
        raise ValueError(f"played_rounds wymaga liczby od 1 do {total - 1}.")
    games = data.get("previous_schedule")
    if not isinstance(games, list) or len(games) != total * (len(teams) // 2):
        raise ValueError("previous_schedule wymaga pełnej listy meczów.")
    for i, game in enumerate(games):
        if (
            not isinstance(game, dict)
            or type(game.get("round")) is not int
            or not 1 <= game["round"] <= total
        ):
            raise ValueError(f"previous_schedule[{i}] ma nieprawidłową kolejkę.")
        if (
            game.get("home") not in teams
            or game.get("away") not in teams
            or game["home"] == game["away"]
        ):
            raise ValueError(f"previous_schedule[{i}] ma nieprawidłową parę drużyn.")


def check_rule(field, rule, teams, total):
    label = f"{field}[{rule['id']}]"
    if field in ("tv_picks", "new_tv_picks"):
        rounds = [rule.get("round")]
    elif field in ("home_forbidden", "home_required", "forbidden_match"):
        rounds = rule.get("rounds")
        if not rounds:
            raise ValueError(f"{label} wymaga niepustej listy rounds.")
    else:
        rounds = []
    if not isinstance(rounds, list) or any(
        type(r) is not int or not 1 <= r <= total for r in rounds
    ):
        raise ValueError(f"{label} wymaga numerów kolejek od 1 do {total}.")

    if field in ("home_forbidden", "home_required"):
        if rule.get("team") not in teams:
            raise ValueError(f"{label} wymaga nazwy drużyny z teams.")
        return
    if field == "security_groups":
        group = rule.get("teams")
        if (
            not isinstance(group, list)
            or len(group) < 3
            or any(t not in teams for t in group)
            or len(set(group)) != len(group)
        ):
            raise ValueError(f"{label} wymaga co najmniej trzech różnych drużyn z teams.")
        if type(rule.get("max_home")) is not int or rule["max_home"] < 0:
            raise ValueError(f"{label} wymaga nieujemnej liczby całkowitej max_home.")
        return
    if field == "separated_matches":
        pairs = rule.get("matches")
        if not isinstance(pairs, list) or len(pairs) != 2:
            raise ValueError(f"{label} wymaga dwóch meczów w matches.")
        if type(rule.get("min_gap")) is not int or rule["min_gap"] < 1:
            raise ValueError(f"{label} wymaga dodatniego odstępu min_gap.")
    else:
        pairs = [rule.get("teams")]
    for pair in pairs:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or pair[0] == pair[1]
            or any(t not in teams for t in pair)
        ):
            raise ValueError(f"{label} wymaga pary różnych drużyn z teams.")
    if field == "separated_matches" and set(pairs[0]) == set(pairs[1]):
        raise ValueError(f"{label} wymaga dwóch różnych par drużyn.")
    if (
        field in ("tv_picks", "new_tv_picks")
        and rule.get("home") is not None
        and rule["home"] not in pairs[0]
    ):
        raise ValueError(f"{label} wymaga gospodarza z wybranej pary.")
