# SPDX-License-Identifier: MIT
"""Pomocnicze wagi skojarzeń K4 wynikające z limitu serii H6."""


def role_balance(roles, limit):
    """Przewaga gospodarza nad wyjazdem w ciągach ról jednego klubu.

    Wiersze to kolejki, kolumny to kluby. Znaki +1 i -1 oznaczają
    gospodarza i gościa, zero oznacza nieznaną rolę. W tej próbie
    pomijamy pauzy, więc otrzymane wagi nie wykluczają żadnych dat.
    """
    import numpy as np

    def prefixes(rows):
        # Liczba ciągów do danej kolejki według ostatniej roli i długości
        # jej serii. Zmiana roli zaczyna nową serię o długości jeden.
        counts = np.zeros((*rows.shape, 2, limit))
        for t, fixed in enumerate(rows):
            if t:
                prev = counts[t - 1]
                counts[t, :, :, 0] = prev[:, ::-1].sum(axis=2)
                counts[t, :, :, 1:] = prev[:, :, :-1]
            else:
                counts[t, :, :, 0] = 1
            counts[t, fixed == 1, 0] = 0
            counts[t, fixed == -1, 1] = 0
        return counts

    left = prefixes(roles)
    right = prefixes(roles[::-1])[::-1]
    # Bieżąca kolejka należy do obu części, więc łączna długość
    # serii to długość lewej i prawej części pomniejszona o jeden.
    counts = (left * right.cumsum(axis=-1)[..., ::-1]).sum(axis=-1)
    away, home = counts[:, :, 0], counts[:, :, 1]
    # Gdy potrzebna jest pauza, zostaw nieznane role neutralne.
    return np.where(roles, roles, (home - away) / np.maximum(1, home + away))


def streak_preferences(data, pairs):
    """Premiuj mecze klubów, dla których bardziej prawdopodobne są przeciwne role."""
    import numpy as np

    clubs = {name: i for i, name in enumerate(data["teams"])}
    n = len(clubs)
    limit = data.get("max_streak", 3)
    if not 1 <= limit < n or not data.get("home_forbidden"):
        return ()
    roles = np.zeros((n, n + 1), dtype=int)
    for field, role in (("home_required", 1), ("home_forbidden", -1)):
        for rule in data.get(field, []):
            for day in rule["rounds"]:
                leg, t = divmod(day - 1, n)
                roles[t, clubs[rule["team"]]] = -role if leg else role

    # Przy rewanżach uwzględnij styk rund. Obie połówki dają osobne
    # oszacowania, które po odwróceniu ról uśredniamy.
    if data.get("legs", 1) == 2:
        both = role_balance(np.concatenate([roles, -roles]), limit)
        balance = (both[:n] - both[n:]) / 2
    else:
        balance = role_balance(roles, limit)
    if np.array_equal(balance, roles):
        return ()
    a, b = np.asarray(pairs).T
    # Przy niezależnych rolach 1 - x*y to podwojona szansa przeciwnych ról.
    weights = np.maximum(0.02, 1 - balance[:, a] * balance[:, b])
    bye = (b == n) & (roles[:, a] != 0)
    return tuple(np.where(bye, factor, weights).ravel() for factor in (0.05, 1.0, 2.0))
