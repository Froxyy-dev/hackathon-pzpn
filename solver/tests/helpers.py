import unittest

from check import validate
from kolejka import solve


def case(**kwargs):
    data = dict(
        schema_version="1.0",
        teams=list("ABCDEFGH"),
        legs=1,
        security_pairs=[],
        tv_picks=[],
        scored=[],
    )
    data.update(kwargs)
    return data


def tv(key, r, a, b, home=None):
    pick = dict(id=key, round=r, teams=[a, b])
    if home is not None:
        pick["home"] = home
    return pick


class ScheduleTest(unittest.TestCase):
    def feasible(self, data, seconds=2.0):
        result = solve(data, seconds=seconds)
        self.assertEqual(result["status"], "FEASIBLE", result)
        matches = result["matches"]
        stats = validate(data, matches)
        if "breaks" in result.get("penalties", {}):
            self.assertEqual(stats["breaks"], result["penalties"]["breaks"])
        n = len(data["teams"])
        self.assertEqual(len(matches), data["legs"] * n * (n - 1) // 2)
        return matches

    def impossible(self, data):
        result = solve(data, seconds=2.0)
        self.assertEqual(result["status"], "INFEASIBLE_PROVEN", result)
        return result
