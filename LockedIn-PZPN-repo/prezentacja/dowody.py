"""Powtarzalny pokaz K33. Uruchom z katalogu repozytorium."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def run(*args, timeout=60):
    subprocess.run([sys.executable, *args], cwd=ROOT, timeout=timeout, check=True)


if __name__ == "__main__":
    run("-m", "unittest", "-q", "test_solver")
    print("OK  Reguły i granice — m.in. odwrócone rewanże i UNKNOWN przy 0 s.", flush=True)
    with tempfile.TemporaryDirectory() as work:
        result = Path(work) / "result.json"
        run("solver.py", "--input", "examples/conflict.json", "--output", result)
        answer = json.loads(result.read_text(encoding="utf-8"))
        if (answer["status"] != "INFEASIBLE_PROVEN" or
                sorted(answer["conflict"]) != ["TV1", "TV2", "TV3", "TV4"]):
            raise ValueError(f"Błędny raport konfliktu TV lub zbędne B1 — {answer}")
        print("OK  Pełny program — sprzeczność TV1–TV4 bez B1.", flush=True)
    start = time.monotonic()
    run("-m", "unittest", "-q", "test_solver.SolverTests.test_mirrored_rotation_respects_tv_and_reaches_lower_bound", timeout=10)
    print(f"OK  K3 — 66 przerw, ziarno 45, proces {time.monotonic()-start:.2f} s (limit 10 s).", flush=True)
    run("verify_fresh.py", "--seed", "2026", timeout=60*65+15)
