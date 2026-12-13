# SPDX-License-Identifier: MIT
"""Skojarzenia jednej kolejki. Każda ścieżka w grafie opisuje jeden komplet meczów.

Wierzchołek grafu reprezentuje zbiór klubów pozostających bez pary.
Przejście wybiera mecz i usuwa oba kluby. Różne wybory mogą prowadzić
do tego samego zbioru, więc jego dalsze skojarzenia obliczamy tylko raz.
"""

from time import monotonic


def matching_layers(n, pairs, banned, until):
    """Graf przejść DP skojarzeń doskonałych dla n kolejek z pauzami."""
    import numpy as np

    index = {(a, b): k for k, pair in enumerate(pairs) for a, b in (pair, pair[::-1])}
    layers = [[] for _ in range((n + 1) // 2)]
    sizes = [0] * (len(layers) + 1)
    transitions = 0

    def visit(mask, level):
        nonlocal transitions
        if mask in cache:
            return cache[mask]
        # Każde skojarzenie powstaje dokładnie raz. Zaczynamy od klubu
        # z najmniejszą liczbą rywali w pozostałym podzbiorze.
        left = mask
        low = n + 1
        while left:
            bit = left & -left
            left -= bit
            i = bit.bit_length() - 1
            available = adj[i] & mask
            size = available.bit_count()
            if size < low:
                low, node, choices = size, i, available
                # Jedyny rywal jest wymuszony. Jeśli inny klub nie ma
                # rywala, wyjdzie to przy sprawdzaniu reszty skojarzenia.
                if size <= 1:
                    break
        here = -1
        while choices:
            bit = choices & -choices
            choices -= bit
            sub = visit(mask ^ (1 << node) ^ bit, level - 1)
            if sub < 0:
                continue
            if here < 0:
                here = sizes[level]
                sizes[level] += 1
            pair = index[node, bit.bit_length() - 1]
            layers[level - 1].append((here, sub, t * len(pairs) + pair))
            transitions += 1
        cache[mask] = here
        if len(cache) % 512 == 0 and (transitions > 300000 or monotonic() >= until):
            raise TimeoutError
        return here

    for t in range(n):
        adj = [0] * (n + 1)
        for (a, b), ban in zip(pairs, banned):
            if t not in ban:
                adj[a] |= 1 << b
                adj[b] |= 1 << a
        cache = {0: t}
        if visit((1 << (n + 1)) - 1, len(layers)) < 0 or monotonic() >= until:
            return None
    # NumPy używa intp do indeksowania. Konwersję wykonujemy raz,
    # ponieważ każdą warstwę odczytujemy wielokrotnie przy zmianie wag.
    return [np.asarray(layer, dtype=np.intp).T.copy() for layer in layers]


def matching_marginals(n, layers, weights):
    """Prawdopodobieństwo każdej pary w ważonym skojarzeniu danej kolejki."""
    import numpy as np

    # Od liści do korzenia sumujemy iloczyny wag w każdej gałęzi.
    mass = np.ones(n)
    branches = []
    for parent, child, edge in layers:
        suffix = mass[child]
        local = weights[edge]
        branches.append((suffix, local))
        mass = np.bincount(parent, suffix * local)

    # Wracając wykorzystujemy te same wagi i sumy ścieżek. Zachowanie
    # ich w kolejności przejść oszczędza dwa odczyty tablic przez indeksy.
    flow = 1 / mass
    result = np.zeros_like(weights)
    for parent, child, edge in reversed(layers):
        suffix, local = branches.pop()
        prefix = flow[parent]
        result += np.bincount(edge, prefix * suffix, minlength=weights.size)
        if branches:
            flow = np.bincount(child, prefix * local)
    return result * weights


def matching_support(n, pairs, layers, until):
    """Policz skojarzenia zawierające pojedyncze mecze i pary meczów."""
    size = len(pairs)
    # Od korzenia do liści. Każda ścieżka w grafie jednej kolejki
    # odpowiada jednemu skojarzeniu. Zbieramy też używane w niej mecze.
    prefix = [1] * n
    levels = []
    matches = [set() for _ in range(n)]
    for layer in reversed(layers):
        if monotonic() >= until:
            return None
        parent, child, edge = layer.tolist()
        levels.append((prefix, parent, child, edge))
        counts = [0] * (1 + max(child))
        for i, j in zip(parent, child):
            counts[j] += prefix[i]
        prefix = counts
        for e in set(edge):
            t, k = divmod(e, size)
            matches[t].add(k)

    # Na liściach prefix[t] to liczba wszystkich skojarzeń kolejki t.
    # Żaden licznik meczów nie przekroczy tego ograniczenia. Możemy
    # więc dodawać całe wiersze jako liczby całkowite bez przeniesień
    # pomiędzy polami. Każda kolejka ma własną numerację pól.
    width = max(prefix).bit_length()
    mask = (1 << width) - 1
    shift = [0] * (n * size)
    for t, row in enumerate(matches):
        for index, k in enumerate(row):
            shift[t * size + k] = index * width

    # Od liści do korzenia. suffix[j] zawiera liczniki meczów we
    # wszystkich dokończeniach ścieżki od węzła j. Każdy prefiks
    # dochodzący do i można połączyć z każdym takim dokończeniem.
    totals = [1] * n
    suffix = [0] * n
    joint = [0] * (n * size)
    for prefix, parent, child, edge in reversed(levels):
        if monotonic() >= until:
            return None
        sums = [0] * len(prefix)
        rows = [0] * len(prefix)
        for i, j, e in zip(parent, child, edge):
            sums[i] += totals[j]
            rows[i] += suffix[j] + (totals[j] << shift[e])
            joint[e] += prefix[i] * suffix[j]
        totals, suffix = sums, rows

    # Ten sam mecz może występować przed lub po drugim na różnych
    # ścieżkach. Obie kolejności składają się na jeden licznik pary.
    singles = [{} for _ in range(n)]
    together = [{} for _ in range(n)]
    for t, row in enumerate(matches):
        if monotonic() >= until:
            return None
        for k in row:
            e = t * size + k
            singles[t][k] = (suffix[t] >> shift[e]) & mask
            for other in row:
                count = (joint[e] >> shift[t * size + other]) & mask
                if count:
                    key = (k, other) if k < other else (other, k)
                    together[t][key] = together[t].get(key, 0) + count
    return singles, together


def compact_layers(size, layers):
    """Przenumeruj daty par występujące w choć jednym skojarzeniu.

    Kolejne sumowania przez bincount potrzebują wtedy miejsca tylko
    na dostępne daty. Tablica active pozwala odtworzyć pełny układ.
    """
    import numpy as np

    used = np.zeros(size, dtype=bool)
    for _, _, edges in layers:
        used[edges] = True
    active = np.flatnonzero(used)
    index = np.empty(size, dtype=np.intp)
    index[active] = np.arange(len(active))
    return active, [(parent, child, index[edges]) for parent, child, edges in layers]
