# SPDX-License-Identifier: MIT
"""Wybór trybu, pierwsza konstrukcja i kolejność prób optymalizacji."""

from time import monotonic

from ortools.sat.python import cp_model as cp

from check import validate

from .bounds import fixed_phases, forced_breaks
from .circle import permuted_circle, rotation, sparse_circle
from .conflicts import bye_conflict, group_conflict, opponent_conflict, overfull_conflict
from .even_dates import even_schedule
from .groups import group_from_roles, split_schedule
from .k3 import K3Quality
from .matchings import restricted_schedule
from .model import HARD, Season, hard_search
from .orientation import orient_dates
from .quality import Quality
from .repairs import repair


def solve(data, seconds=None, on_result=None):
    """Rozwiąż jedno zadanie. Każdy zapis przez on_result może być ostatnim."""
    if seconds is None:
        seconds = time_budget(data)
    end = monotonic() + seconds
    result = {"status": "UNKNOWN"}

    def publish(answer):
        nonlocal result
        result = answer
        if on_result:
            on_result(answer)

    if len(data["teams"]) % 2 and not data.get("allow_byes", False):
        publish(
            {
                "status": "INVALID_INPUT",
                "reason": "Nieparzysta liczba drużyn wymaga allow_byes=true (H1).",
            }
        )
    elif seconds > 0:
        if data.get("mode") == "in_season":
            if data.get("previous_schedule") and data.get("legs", 1) == 1:
                repair(data, end, publish)
        else:
            schedule_season(data, end, seconds, publish)
    return result


def schedule_season(data, end, seconds, publish):
    """Od szybkich dowodów i konstrukcji do pełnego modelu terminarza."""
    scored = data.get("scored")
    odd = len(data["teams"]) % 2 == 1
    blocks = []
    initial = None
    strategy = None

    objectives = set(scored or [])
    if not objectives and not odd:
        games = even_schedule(data, end)
        if games:
            publish_schedule(data, games, publish)
            return

    # K5 i L5 oceniają przerwy. W lidze parzystej koło osiąga
    # minimum, ale nie gwarantuje dodatkowych premii K6–K8.
    only_breaks = not objectives.isdisjoint({"K5", "L5"}) and objectives.isdisjoint(
        {"K6", "K7", "K8"}
    )
    if not odd and only_breaks and can_rotate_even(data):
        games = try_rotation(data, min(end, monotonic() + min(0.6, 0.1 * seconds)))
        if games:
            publish_schedule(data, games, publish)
            return

    if scored == ["K3"] or (scored == ["K4"] and odd):
        conflict = structural_conflict(data, blocks)
        if conflict:
            publish({"status": "INFEASIBLE_PROVEN", "conflict": conflict})
            return

        initial, strategy = construct_schedule(data, blocks, end, seconds)
        if initial:
            cost = publish_schedule(data, initial, publish)
            if scored == ["K4"] or strategy == "rotation":
                return
            minimum = (len(data["teams"]) - 2) * (3 if data.get("legs") == 2 else 1)
            if cost == minimum:
                return
            if strategy in ("sparse_circle", "permuted_circle") and end - monotonic() > 0.2:
                initial, cost = improve_hosts(data, initial, cost, end, publish)
                if cost == minimum:
                    return
            if end - monotonic() <= 2:
                return

    season = Season(data)
    if season.scored == {"K3"} and not odd and (initial or end - monotonic() > 2):
        if solve_k3(season, initial, strategy, end, publish):
            return
        # Próby z limitem przerw włączyły reguły na stałe. Odtwórz model
        # z przełącznikami, aby móc wskazać identyfikatory konfliktu.
        season = Season(data)

    games = hard_search(season, end, publish)
    if games is not None:
        quality = Quality(season, publish)
        quality.consider(games)
        quality.improve(end)


def structural_conflict(data, blocks):
    """Zwróć identyfikatory sprzecznych reguł lub zapamiętaj możliwe podziały ligi."""
    if data.get("scored") == ["K4"]:
        conflict = bye_conflict(data) or group_conflict(data)
        if conflict:
            return conflict
    return opponent_conflict(data) or overfull_conflict(data, blocks)


def can_rotate_even(data):
    """Przy rewanżach na styku rund może wystąpić seria trzech ról."""
    longest_run = 3 if data.get("legs", 1) == 2 else 2
    return data.get("max_streak", 3) >= longest_run


def try_rotation(data, until):
    """Drugi wariant odwraca role meczów klubu na nieruchomej pozycji."""
    if monotonic() >= until:
        return None
    even = len(data["teams"]) % 2 == 0
    # W kole każda drużyna ma jesienią najwyżej jedną przerwę.
    if even and any(k > 1 for k in forced_breaks(fixed_phases(data))):
        return None
    games = rotation(data, until, 0)
    if not games and even and monotonic() < until:
        games = rotation(data, until, 1)
    return games


def construct_schedule(data, blocks, end, seconds):
    """Zwróć pierwszy plan i nazwę konstrukcji. Brak planu uruchamia pełny model."""
    n = len(data["teams"])
    streak = data.get("max_streak", 3)
    mirrored = data.get("legs", 1) == 2
    large_k3 = data.get("scored") == ["K3"] and n >= 16 and n % 2 == 0
    odd_k4 = data.get("scored") == ["K4"] and n % 2 == 1
    even_rotation = large_k3 and can_rotate_even(data)
    odd_rotation = odd_k4 and streak >= (2 if mirrored else 1)

    if odd_k4 and data.get("forbidden_match") and end - monotonic() > 0.3:
        # Zakazy stadionowe ograniczają daty już przy budowie skojarzeń.
        handled = {"tv_picks", "forbidden_match", "home_required", "home_forbidden"}
        other_rules = any(data.get(k) for k in HARD if k not in handled)
        now = monotonic()
        remaining = end - now
        budget = min(2.0, 0.3 * remaining) if other_rules else 0.78 * remaining
        games = restricted_schedule(data, now + budget)
        if games:
            return games, "restricted_dates"

    if large_k3 and data.get("forbidden_match") and end - monotonic() > 2:
        plan = even_schedule(data, end)
        if plan:
            return plan, "restricted_dates"

    if blocks:
        games = split_schedule(data, *blocks[0], min(end, monotonic() + 0.25))
        if games:
            return games, "groups"

    if even_rotation:
        games = sparse_circle(data, min(end, monotonic() + min(0.1, seconds * 0.04)))
        if games:
            return games, "sparse_circle"

    if even_rotation or odd_rotation:
        until = monotonic() + min(seconds * 0.12, 1.5)
        games = try_rotation(data, until)
        if games:
            return games, "rotation"

    many_fixed = data.get("separated_matches") or len(data.get("tv_picks", [])) >= n
    if (odd_k4 or even_rotation) and n >= 9 and many_fixed and end - monotonic() > 0.1:
        candidate = group_from_roles(data)
        if candidate and candidate not in blocks[:1]:
            games = split_schedule(data, *candidate, min(end, monotonic() + 0.25))
            if games:
                return games, "groups"

    if large_k3 and end - monotonic() > 0.3:
        games = permuted_circle(data, min(end, monotonic() + 0.25))
        if games:
            return games, "permuted_circle"
    return None, None


def publish_schedule(data, games, publish):
    """Sprawdź terminarz poza modelem i zapisz rzeczywisty koszt."""
    cost = validate(data, games)["breaks"]
    publish(dict(status="FEASIBLE", matches=games, penalties={"breaks": cost}, conflict=[]))
    return cost


def improve_hosts(data, games, cost, end, publish):
    """Przy zachowanych datach akceptuj tylko poprawne zmiany zmniejszające koszt."""
    other = orient_dates(data, games, min(end, monotonic() + 0.6), minimize_breaks=True)
    if not other:
        return games, cost
    try:
        improved = validate(data, other)["breaks"]
    except ValueError:
        return games, cost
    if improved >= cost:
        return games, cost
    publish(dict(status="FEASIBLE", matches=other, penalties={"breaks": improved}, conflict=[]))
    return other, improved


def solve_k3(season, initial, strategy, end, publish):
    """Próbuj kolejnych pułapów przerw. False oznacza potrzebę pełnego wyszukiwania."""
    quality = K3Quality(season, publish)
    if initial:
        quality.consider(initial, published=True)

    # Transmisje tej samej pary w obu rundach liczymy raz.
    picks = season.d.get("tv_picks", [])
    fixed = {frozenset(p["teams"]) for p in picks}
    many_opponents = 2 * len(fixed) >= 3 * season.n
    remaining = end - monotonic()
    if remaining > 2 and 3 * len(fixed) >= 2 * len(season.pairs):
        status = quality.dense_start(monotonic() + min(4.5, 0.32 * remaining))
        if status == cp.OPTIMAL:
            return True
        if status == cp.FEASIBLE:
            quality.improve(end)
            return True
        remaining = end - monotonic()

    # Koło lub podział na grupy daje szybki plan, czasem powyżej minimum.
    # Przy samych transmisjach wciąż warto wypróbować oba układy par
    # kolejek. Zachowujemy wcześniej zapisany wynik do czasu poprawy.
    tv_only = not any(season.d.get(field) for field in HARD if field != "tv_picks")
    if (not initial or tv_only) and season.n >= 16 and remaining > 7:
        budget = 1.45
        if season.n >= 24 and (many_opponents or not season.d.get("forbidden_match")):
            budget = min(4.5, 0.25 * remaining)
        start = end - remaining
        retry_until = None
        # Jeśli są tylko transmisje i mamy duży zapas czasu, po
        # wyczerpaniu budżetu zostaw osobny limit na drugi układ.
        if tv_only and remaining >= 15 and 0 < len(fixed) <= 2 * season.n:
            if season.n == 20:
                budget = 2.5
                retry_until = start + 4
            elif season.n >= 24:
                retry_until = start + min(budget + 2.8, 0.4 * remaining)
        if quality.paired_start(start + budget, flexible_clubs=0, retry_until=retry_until):
            return True
        remaining = end - monotonic()

    if not initial and season.n >= 16 and len(fixed) < 3 * season.n and remaining > 5:
        # Po próbie minimum stopniowo zwiększamy liczbę klubów, które
        # mogą mieć drugą przerwę. W lidze 24 klubów z nielicznymi
        # transmisjami zaczynamy od 4 zamiast od 6. Przy zakazach dat
        # dla par dodatkowa próba opóźniała zapis bez poprawy wyniku.
        started = False
        if (
            season.n >= 24
            and not many_opponents
            and remaining > 7
            and not season.d.get("forbidden_match")
        ):
            started = quality.paired_start(monotonic() + 1.45, flexible_clubs=season.n // 6)
        if not started:
            started = quality.paired_start(min(end - 3, monotonic() + 1.45))
        if not started and quality.prepared and end - monotonic() > 7:
            started = quality.paired_start(monotonic() + 1.25, flexible_clubs=season.n // 2)
        if started:
            quality.improve(end)
            return True
        remaining = end - monotonic()

    # Najpierw spróbuj ograniczyć przerwy każdej drużyny. Gdy mamy już
    # opublikowany plan, możemy poświęcić więcej czasu na ciasny limit.
    cap = 4.6 if strategy == "sparse_circle" else 2.6
    until = monotonic() + min(cap, 0.45 * remaining)
    found = quality.bounded_start(until, short_budget=remaining < 7)
    if not found and not initial:
        remaining = end - monotonic()
        if season.n >= 16 and remaining > 3:
            found = quality.forced_start(monotonic() + min(1.55, 0.28 * remaining))
        if not found and len(picks) >= 3 * season.n and end - monotonic() > 1.6:
            found = quality.open_start(monotonic() + min(1.25, 0.255 * (end - monotonic())))
    if not found and not initial:
        return False
    quality.improve(end)
    return True


def time_budget(data):
    scored = data.get("scored", [])
    if data.get("mode") == "in_season" or "K23" in scored:
        return 17.0
    if {"K3", "K4"}.intersection(scored):
        return 18.5
    return 9.1 if len(data["teams"]) <= 8 else 55
