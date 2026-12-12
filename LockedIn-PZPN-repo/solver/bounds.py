# SPDX-License-Identifier: MIT
"""Dolna granica liczby przerw w lidze parzystej bez pauz."""


def balanced_breaks(phases, rounds):
    """Minimum przy znanych rolach i równej liczbie gospodarzy i gości.

    Faza to bit gospodarza odwracany co kolejkę. Zmiana fazy oznacza
    przerwę. W każdej kolejce dokładnie połowa klubów ma fazę 1.
    Jednostka przepływu wybiera jeden z tych klubów w każdej kolejce.
    """
    from ortools.graph.python import min_cost_flow

    n = len(phases)
    flow = min_cost_flow.SimpleMinCostFlow()
    # Każda para (kolejka, klub) ma wejście i wyjście. Dodatkowe węzły
    # między kolejkami pozwalają przenieść jednostkę do innego klubu.
    source = 2 * n * rounds
    sink = source + rounds
    flow.set_node_supply(source, n // 2)
    flow.set_node_supply(sink, -n // 2)
    arc = flow.add_arc_with_capacity_and_unit_cost
    for club, known in enumerate(phases):
        fixed = dict(known)
        for t in range(rounds):
            entry = 2 * (t * n + club)
            exit_node = entry + 1
            if t not in fixed:
                arc(entry, exit_node, 1, 0)
            elif fixed[t] == 1:
                # Obowiązkowy przepływ 1 zastępujemy popytem na wejściu
                # i podażą na wyjściu. Przy fazie 0 przejście jest zamknięte.
                flow.set_node_supply(entry, -1)
                flow.set_node_supply(exit_node, 1)
            arc(source + t, entry, 1, 0)
            if t + 1 < rounds:
                arc(exit_node, entry + 2*n, 1, 0)  # Ten sam klub
                arc(exit_node, source + t + 1, 1, 1)  # Zmiana klubu
            else:
                arc(exit_node, sink, 1, 0)

    if flow.solve() != flow.OPTIMAL:
        # Rozstrzyganie wykonalności zostaw pełnemu modelowi.
        return 0
    # Przeniesienie jednostki oznacza dwie zmiany fazy, 1→0 i 0→1.
    return 2 * flow.optimal_cost()


def break_lower_bound(phases, rounds, legs):
    """Połącz bilans kolejek z ograniczeniami par i kosztem rewanżów."""
    forced = [sum(a != b for (_, a), (_, b) in zip(row, row[1:]))
              for row in phases]
    # Dwa kluby stale w tej samej fazie nie mogłyby ze sobą zagrać.
    # Klub bez znanej roli może wybrać dowolną z dwóch faz.
    constant = {row[0][1] for row, k in zip(phases, forced) if row and k == 0}
    zero = min(2, len(constant) + sum(not row for row in phases))
    required = [max(1, k) for k in forced]
    base = sum(required) - zero
    autumn = max(base, balanced_breaks(phases, rounds))
    total = autumn
    if legs == 2:
        # Po nieparzystej liczbie przerw jesienią dochodzi jedna na styku
        # rund. Każda dodatkowa przerwa jesienią może usunąć najwyżej
        # jedną taką przerwę, a sama występuje też w rewanżach.
        odd = sum(k % 2 for k in required) - zero
        total = 2 * autumn + max(0, odd - (autumn - base))
    # Na każdej granicy kolejek liczby HH i AA są równe.
    return total + total % 2
