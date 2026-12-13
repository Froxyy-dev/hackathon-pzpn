# SPDX-License-Identifier: MIT
"""Wymuszone terminy przy krótkich listach dostępności meczów."""

from collections import deque
from time import monotonic


def propagate_dates(rounds, pairs, banned, until):
    """Usuń daty sprzeczne z jedynym wyborem pary lub klubu w kolejce.

    Każda para musi zagrać raz. Każdy klub w każdej kolejce ma jednego
    rywala, wliczając fikcyjny klub odpowiadający za pauzę. Przydział
    (para, termin) należy zatem do trzech zbiorów dokładnego pokrycia.
    """
    dates = [set() for _ in pairs]
    slots = [[set() for _ in range(rounds)] for _ in range(rounds + 1)]
    groups = {}
    for k, ((a, b), blocked) in enumerate(zip(pairs, banned)):
        for t in range(rounds):
            if t not in blocked:
                choice = k, t
                groups[choice] = dates[k], slots[a][t], slots[b][t]
                for group in groups[choice]:
                    group.add(choice)

    required = dates + [slot for row in slots for slot in row]
    if not all(required):
        return None
    forced = deque(group for group in required if len(group) == 1)
    if not forced:
        return banned

    result = [set(row) for row in banned]
    while forced:
        if monotonic() >= until:
            raise TimeoutError
        choice = next(iter(forced.popleft()))
        # Wymuszona data usuwa inne terminy tej pary oraz innych rywali
        # obu klubów w tej kolejce. Usunięcia mogą wymusić kolejny mecz.
        for group in groups[choice]:
            for alternative in group - {choice}:
                k, t = alternative
                result[k].add(t)
                for other in groups[alternative]:
                    other.remove(alternative)
                    if not other:
                        return None
                    if len(other) == 1:
                        forced.append(other)
    return result
