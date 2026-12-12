# SPDX-License-Identifier: MIT
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import rank_cases as rank


class RankingTest(unittest.TestCase):
    def test_module_changes_invalidate_solver_cache(self):
        with TemporaryDirectory() as tmp, patch.object(rank, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "solver").mkdir()
            for name in ("solver.py", "check.py", "solver/__init__.py", "solver/model.py"):
                (root / name).write_text("# baseline")
            digest, files = rank.sources(False)
            self.assertIn("solver/model.py", files)
            (root / "solver/model.py").write_text("# changed")
            self.assertNotEqual(digest, rank.sources(False)[0])

    def test_isolated_solver_entry_points(self):
        import subprocess
        import sys

        _, files = rank.sources(False)
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name, raw in files.items():
                target = work / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(raw)
            (work / "input.json").write_text(json.dumps({"teams": list("ABCDEFG")}))
            for args in (["solver.py"], ["-m", "solver"]):
                output = work / "out.json"
                subprocess.run([sys.executable, "-E", "-B", *args, "--input", "input.json",
                                "--output", output.name], cwd=work, timeout=15, check=True)
                self.assertEqual(json.loads(output.read_text())["status"], "INVALID_INPUT")
                output.unlink()

    def test_round_robin(self):
        rows = [dict(id=str(i), score=100-i, family=f) for i, f in enumerate("aabacc")]
        ranked = rank.ranking(rows[::-1])
        self.assertEqual(ranked, rows)
        self.assertEqual([x["diverse_rank"] for x in ranked], [1, 4, 2, 6, 3, 5])

    def test_limits(self):
        for size, scored, expected in [(8, [], 10), (16, ["L5"], 60), (16, ["K3"], 20),
                                       (9, ["K4"], 20), (25, ["K23"], 20)]:
            self.assertEqual(rank.card_limit(dict(teams=range(size), scored=scored)), expected)

    def test_cost_and_failures(self):
        def points(valid=True, changes=2, false=False):
            run = dict(valid=valid, changes=changes, runtime_s=3, limit_s=3,
                       conditions={}, status="FEASIBLE" if valid else "UNKNOWN",
                       false_infeasible=false, timed_out=True)
            row = dict(expected_status="FEASIBLE", witness=dict(valid=True, changes=2),
                       old=run.copy(), current=run.copy())
            rank.score(row, dict(scored=["K23"]))
            return row["score"]
        self.assertEqual(points(), 20)
        self.assertEqual(points(changes=4), 50)
        self.assertEqual(points(valid=False), 90)
        self.assertEqual(points(valid=False, false=True), 100)

    def test_status_checks(self):
        data = dict(teams=["A", "B"])
        answer = dict(status="FEASIBLE", matches=[dict(round=1, home="A", away="B")])
        with self.assertRaises(ValueError):
            rank.assess(data, answer, rank.UNSAT)
        false = rank.assess(data, dict(status=rank.UNSAT), "FEASIBLE")
        self.assertTrue(false["false_infeasible"])
        self.assertFalse(false["valid"])
        for bad in (None, {}, dict(status="UNKNOWN"), dict(status="FEASIBLE", matches=[])):
            self.assertFalse(rank.assess(data, bad, "FEASIBLE")["valid"])

    def test_cache_identity(self):
        first = rank.cache_file("v1", b"{}", 3.0, False)
        for args in [("v2", b"{}", 3.0, False), ("v1", b"{} ", 3.0, False),
                     ("v1", b"{}", 4.0, False), ("v1", b"{}", 3.0, True)]:
            self.assertNotEqual(first, rank.cache_file(*args))

    def test_new_case_during_refresh(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out/challenge"
            folders = out / "candidates/test"
            for name in ("a", "b"):
                (folders/name).mkdir(parents=True)
            prior = [dict(id=name, input_sha256="hash", old=dict(code_sha256="old"),
                          current=dict(code_sha256="current")) for name in ("a", "b")]
            rank.save(out/"ranking.json", prior)
            cached = root/"prior"
            cached.touch()
            def cache(code, *unused):
                return root/"absent" if code == "new" else cached
            def candidate(path):
                return dict(id=path.name, input_sha256="hash", card_limit_s=20), {}, b""
            def benchmark(job, *unused):
                if not job[-1]:
                    (folders/"incoming").mkdir(exist_ok=True)
                return dict(id=job[0].name, family="test", score=1)
            args = SimpleNamespace(full=False, seconds=3.0, watch=True)
            with patch.multiple(rank, ROOT=root, OUT=out, sources=lambda old: ("new", {}),
                                cache_file=cache, candidate=candidate, benchmark=benchmark):
                rank.scan(args, None, ("old", {}))
            rows = json.loads((out/"ranking.json").read_bytes())
            self.assertEqual([r["id"] for r in rows], ["a","b"])
            self.assertFalse(rows[0].get("refresh_pending"))
            self.assertTrue(rows[1]["refresh_pending"])

    def test_full_scan_respects_screen_and_reloads_after_version_change(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out/challenge"
            folders = out / "candidates/test"
            for name in ("a", "b", "c"):
                (folders/name).mkdir(parents=True)
            rank.save(out/"ranking.json", [
                dict(id="a", input_sha256="changed", diverse_rank=1),
                dict(id="b", input_sha256="hash", diverse_rank=3),
                dict(id="c", input_sha256="hash", diverse_rank=2)])
            codes = iter([("v1", {}), ("v2", {})])
            def candidate(path):
                return dict(id=path.name, input_sha256="hash", card_limit_s=20), {}, b""
            def benchmark(job, codes, *unused):
                return dict(id=job[0].name, family="test", score=1,
                            current=dict(code_sha256=codes[1][0]))
            with patch.multiple(rank, ROOT=root, OUT=out, CACHE=root/"cache",
                                sources=lambda old: next(codes), candidate=candidate,
                                benchmark=benchmark):
                rank.scan(SimpleNamespace(full=True, watch=True), None, ("old", {}))
            row, = json.loads((out/"ranking.full.json").read_text())
            self.assertEqual(row["id"], "c")
            self.assertTrue(row["refresh_pending"])
            self.assertEqual(row["current"]["code_sha256"], "v1")

    def test_cached_scan(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out/challenge"
            with patch.multiple(rank, ROOT=root, OUT=out, CACHE=out / ".rank-cache",
                                sources=lambda old: ("current", {})):
                folder = out / "candidates/test/example"
                raw = b'{"teams": ["A", "B"]}\n'
                answer = dict(status="FEASIBLE", matches=[dict(round=1, home="A", away="B")])
                rank.save(folder / "meta.json", dict(id="example", category="base", family="pair",
                                                     expected_status="FEASIBLE"))
                (folder / "input.json").write_bytes(raw)
                rank.save(folder / "witness.json", answer)
                args = SimpleNamespace(full=False, seconds=3.0)
                for name in rank.VERSIONS:
                    rank.save(rank.cache_file(name, raw, 3.0, False),
                              dict(answer=answer, runtime_s=1.2, timed_out=False, limit_s=3, code_sha256=name))
                def scan():
                    return rank.scan(args, None, ("old", {}))[:2]
                self.assertEqual(scan(), (1, 0))
                row, = json.loads((out / "ranking.json").read_bytes())
                self.assertEqual(row["input_sha256"], hashlib.sha256(raw).hexdigest())
                # Przechwyć atomową publikację przed startem nowego pomiaru.
                with patch.object(rank, "sources", return_value=("new", {})):
                    with self.assertRaises(RuntimeError):
                        with patch.object(rank, "wait", side_effect=RuntimeError):
                            rank.scan(args, Mock(), ("old", {}))
                pending, = json.loads((out / "ranking.json").read_bytes())
                self.assertTrue(pending["refresh_pending"])
                self.assertEqual(pending["current"]["code_sha256"], "current")
                old = out / "runs/example/old.json"
                old.unlink()
                self.assertEqual(scan(), (1, 0))
                self.assertEqual(json.loads(old.read_bytes()), answer)
                rank.save(rank.cache_file("old", raw, 3.0, False),
                          dict(answer=dict(status="UNKNOWN"), runtime_s=3.01,
                               timed_out=True, limit_s=3))
                self.assertEqual(scan(), (1, 0))
                self.assertFalse(old.exists())
                self.assertTrue((old.parent / "current.json").exists())
                rank.save(folder / "witness.json", dict(status="FEASIBLE", matches=[]))
                self.assertEqual(scan(), (0, 1))
                self.assertFalse(old.exists())
                self.assertEqual(json.loads((out / "ranking.json").read_bytes()), [])


if __name__ == "__main__":
    unittest.main()
