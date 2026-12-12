import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import hard_cases
import pack_cases as pack
from rank_cases import candidate
from stress import odd_instance


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(pack, "OUT", root).start()
        patch.object(hard_cases, "ROOT", root/"candidates/current").start()
        patch("rank_cases.ROOT", root).start()
        data, matches = odd_instance("K4",10500,9)
        hard_cases.save("odd",10500,data,matches,"Liga z pauzami","test")
        self.folder = next(hard_cases.ROOT.iterdir())
        self.row, self.data, _ = candidate(self.folder)
        self.row.update(score=20,reason="test")

    def test_category_coverage(self):
        rows = [("K23","broadcast2"), ("K23","broadcast3"), ("K4","odd"),
                ("K4","shuffled"), ("K3","mixed"), ("K23","cycle4")]
        cases = [(dict(category=cat, family=family), None, None) for cat, family in rows]
        result = pack.diversify(cases)
        self.assertEqual([cases.index(case) for case in result], [0,2,4,3,5,1])

    def test_roundtrip(self):
        cases = list(pack.eligible([self.row]*2))
        self.assertEqual(len(cases),1)
        pack.export(cases,"demo")
        with ZipFile(pack.OUT/"demo.zip") as z:
            self.assertEqual(len(z.namelist()),3)
            self.assertIn(pack.PREFIX+"K4/K4_03.expected.json", z.namelist())
            self.assertNotIn("evidence",json.loads(z.read(pack.PREFIX+"K4/K4_03.input.json")))

    def test_filter_solver_digest_even_before_next_watch_scan(self):
        current = dict(current=dict(code_sha256="new"))
        rows = [current, dict(current, refresh_pending=True), {},
                dict(current=dict(code_sha256="old"))]
        self.assertEqual(pack.current_rows(rows, "new"), [current])

    def test_stale(self):
        (self.folder/"input.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"ranking"):
            pack.prepare(self.row)

    def test_size_and_mode(self):
        with self.assertRaises(ValueError):
            pack.scope(dict(self.data,teams=list("ABCDEFG")), "K4")
        with self.assertRaises(ValueError):
            pack.scope(dict(self.data,previous_schedule=[]), "K4")

    def test_false_proof(self):
        with self.assertRaises(ValueError):
            hard_cases.check_proof(dict(self.data,tv_picks=[]),"pair_capacity",
                                   [1],self.data["teams"],"błędny dowód")
