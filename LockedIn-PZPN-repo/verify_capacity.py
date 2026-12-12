# SPDX-License-Identifier: MIT
"""Niezależna kontrola dowodów K4 względem wszystkich układów par dla pięciu klubów."""
from itertools import combinations
from random import Random

from solver import bye_conflict, group_conflict
from verify_dates import enumerate_plans
from verify_fresh import circle


def compatible(plan, picks, closed):
    # Wystarczy wybrać orientację osobno dla każdej pary. Rewanż ją odwraca.
    if any(plan[frozenset(p)] != (t-1) % 5 + 1 for p, t in picks):
        return False
    for (a, b), t in plan.items():
        if ((a, t) in closed or (b, t+5) in closed) and (
                (b, t) in closed or (a, t+5) in closed):
            return False
    return True


def main():
    teams = list('ABCDE')
    pairs = list(combinations(teams, 2))
    plans = [plan for _, plan in enumerate_plans(
        teams, {frozenset(p): 1 for p in pairs}, range(1, 6))]
    assert len(plans) == 720
    rng = Random(412)
    rejected = 0
    for _ in range(1000):
        tv = [dict(id=f'v{i}', teams=list(pair), round=rng.randint(1, 10))
              for i, pair in enumerate(rng.sample(pairs, rng.randrange(8)))]
        bans = [dict(id=a, team=a, rounds=rng.sample(range(1, 11), rng.randint(1, 6)))
                for a in teams]
        data = dict(teams=teams, legs=2, tv_picks=tv, home_forbidden=bans)
        for conflict in (bye_conflict(data), group_conflict(data)):
            if not conflict:
                continue
            rejected += 1
            picks = [(v['teams'], v['round']) for v in tv if v['id'] in conflict]
            closed = {(r['team'], t) for r in bans if r['id'] in conflict for t in r['rounds']}
            assert not any(compatible(plan, picks, closed) for plan in plans), (data, conflict)
    assert rejected
    print(len(plans), 'układów par,', rejected, 'potwierdzonych dowodów')

    # Trzy kluby wyczerpują trzy pary po trzech kolejkach.
    teams = list('ABCDEFGHI')
    tv = [dict(id=str(i), teams=[g['home'], g['away']], round=g['round'])
          for i, g in enumerate(circle(teams[3:], 1)) if g['round'] <= 4]
    data = dict(teams=teams, legs=2, tv_picks=tv)
    assert group_conflict(data)
    control = [v for v in tv if v['round'] <= 3]
    data['tv_picks'] = control + [dict(v, id='r'+v['id'], round=9+v['round']) for v in control]
    assert not group_conflict(data)


if __name__ == '__main__':
    main()
