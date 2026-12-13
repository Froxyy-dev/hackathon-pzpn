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
                arc(exit_node, entry + 2 * n, 1, 0)  # Ten sam klub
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
    forced = forced_breaks(phases)
    # Dwa kluby stale w tej samej fazie nie mogłyby ze sobą zagrać.
    # Klub bez znanej roli może wybrać dowolną z dwóch faz.
    constant = {row[0][1] for row, k in zip(phases, forced) if row and k == 0}
    zero = min(2, len(constant) + sum(not row for row in phases))
    required = [max(1, k) for k in forced]
    # W każdej grupie powtarzających się końców chodzi o liczbę
    # dwójek. Zamiana ich między klubami nie wpływa na sumę ani parzystość.
    doubles, preferred = repeated_endpoints(phases, forced, rounds)
    for i in preferred:
        required[i] = 2
    base = sum(required) - zero
    autumn = max(base, balanced_breaks(phases, rounds))
    total = autumn
    if legs == 2:
        # Po nieparzystej liczbie przerw jesienią dochodzi jedna na styku
        # rund. Każda dodatkowa przerwa jesienią może usunąć najwyżej
        # jedną taką przerwę, a sama występuje też w rewanżach.
        odd = sum(k % 2 for k in required) - zero
        total = 2 * autumn + max(0, odd - (autumn - base))
    # Poza dwiema możliwymi stałymi fazami każdy klub potrzebuje co
    # najmniej jednej zmiany. Przy parzystej liczbie zmian potrzebuje
    # co najmniej dwóch. W lustrze koszt rośnie wtedy z 3 do 4.
    total = max(total, (len(phases) - 2) * (3 if legs == 2 else 1) + doubles)
    # Na każdej granicy kolejek liczby HH i AA są równe.
    return total + total % 2


def fixed_phases(data):
    """Znane fazy klubów po sprowadzeniu rewanżów do jesieni."""
    teams = data["teams"]
    idx = {team: i for i, team in enumerate(teams)}
    rounds = len(teams) - 1 + len(teams) % 2
    phases = [{} for _ in teams]

    def record(team, number, home):
        leg, t = divmod(number - 1, rounds)
        phases[idx[team]][t] = (int(home) + t + leg) % 2

    for pick in data.get("tv_picks", []):
        if pick.get("home") is not None:
            for team in pick["teams"]:
                record(team, pick["round"], team == pick["home"])
    for field in ("home_required", "home_forbidden"):
        for rule in data.get(field, []):
            for number in rule["rounds"]:
                record(rule["team"], number, field == "home_required")

    # W terminie transmisji faza gościa jest przeciwna do fazy
    # gospodarza, nawet gdy TV ustala wyłącznie parę.
    for pick in data.get("tv_picks", []):
        i, j = map(idx.get, pick["teams"])
        t = (pick["round"] - 1) % rounds
        if t in phases[i]:
            phases[j].setdefault(t, 1 - phases[i][t])
        if t in phases[j]:
            phases[i].setdefault(t, 1 - phases[j][t])
    return [sorted(roles.items()) for roles in phases]


def forced_breaks(phases):
    """Każda zmiana fazy między ustalonymi rolami wymusza przerwę."""
    return [sum(a != b for (_, a), (_, b) in zip(row, row[1:])) for row in phases]


def repeated_endpoints(phases, forced, rounds):
    """Ile klubów potrzebuje dwóch przerw i komu warto je dopuścić?

    W zbilansowanych kolejkach tyle samo klubów zaczyna i kończy w fazie
    0, co zaczyna i kończy w fazie 1. W każdej z tych grup co najwyżej
    jeden klub może zachować fazę przez całą rundę. Pozostałe zmieniają
    ją parzystą liczbę razy, czyli przynajmniej dwa razy.
    """
    counts = [0, 0]
    preferred = set()
    reserved = set()
    for i, (row, changes) in enumerate(zip(phases, forced)):
        if not row or row[0][0] != 0 or row[-1][0] != rounds - 1 or changes % 2:
            continue
        phase = row[0][1]
        counts[phase] += 1
        # Gdy środek rundy wymusza już zmiany, nie trzeba ich dodawać.
        if not changes:
            # Zostaw jednego kandydata do stałej fazy w każdej grupie.
            if phase in reserved:
                preferred.add(i)
            reserved.add(phase)
    return 2 * max(0, max(counts) - 1), preferred
