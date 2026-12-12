# SPDX-License-Identifier: MIT
"""Propozycje pauz dla lig z niewieloma terminami na parę."""
from time import monotonic


def balanced_byes(n, pairs, banned, until):
    """Oszacuj wolne daty, próbując pokryć dozwolone mecze k planami.

    Wniosek o zajętej dacie dotyczy tylko tej próby. Pełny model nadal
    może przydzielić pauzę w dowolnym terminie zgodnym z regułami.
    """
    k = max(n - len(ban) for (_, j), ban in zip(pairs, banned) if j != n)
    if not 3 <= k <= 5 or monotonic() >= until:
        return None

    # Każdy dozwolony mecz zużywa jedno z k miejsc obu klubów.
    free = [[k] * n for _ in range(n)]
    pending = []
    for (i, j), ban in zip(pairs, banned):
        if j == n:
            continue
        dates = [t for t in range(n) if t not in ban]
        for t in dates:
            free[i][t] -= 1
            free[j][t] -= 1
            if free[i][t] < 0 or free[j][t] < 0:
                return None
        if len(dates) < k:
            pending.append((i, j, dates, k - len(dates)))

    # Gdy para ma tylko jeden termin na powtórki, zajmij w nim tyle
    # miejsc, ile jest jeszcze wolnych u obu rywali. To może rozstrzygnąć
    # kolejną parę. Nie wymagamy pełnego pokrycia wszystkich powtórek.
    while pending:
        if monotonic() >= until:
            return None
        unresolved = []
        for i, j, dates, repeats in pending:
            options = [t for t in dates if free[i][t] and free[j][t]]
            if len(options) == 1:
                t = options[0]
                used = min(repeats, free[i][t], free[j][t])
                free[i][t] -= used
                free[j][t] -= used
            elif options:
                unresolved.append((i, j, options, repeats))
        if len(unresolved) == len(pending):
            break
        pending = unresolved

    return {(i, t) for i in range(n) for t in range(n) if free[i][t]}
