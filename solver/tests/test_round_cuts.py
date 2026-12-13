"""Dowody sprzeczności muszą przetrwać usunięcie reguł spoza raportu."""

import unittest
from unittest.mock import patch

from kolejka import solve
from kolejka.conflicts import odd_components, opponent_conflict
from tests.fixtures.round_cuts import cut_pair, verify_proof


class RoundCutTests(unittest.TestCase):
    def test_isolated_odd_components(self):
        graph = [0b000110, 0b000101, 0b000011, 0b110000, 0b101000, 0b011000]
        self.assertEqual(odd_components(graph), 0)
        graph[0] |= 1 << 3
        graph[3] |= 1
        self.assertIsNone(odd_components(graph))

    def test_pairing_with_and_without_bye(self):
        for n in (16, 17, 24, 25):
            for hubs in (0, 1, 3):
                with self.subTest(n=n, hubs=hubs):
                    negative, positive, _ = cut_pair(n, 103000 + hubs, hubs)
                    self.assertIsNone(opponent_conflict(positive))
                    with patch(
                        "kolejka.planning.Season", side_effect=AssertionError("pełny model")
                    ):
                        answer = solve(negative, 3)
                    self.assertEqual(answer["status"], "INFEASIBLE_PROVEN")
                    verify_proof(negative, answer["conflict"])
