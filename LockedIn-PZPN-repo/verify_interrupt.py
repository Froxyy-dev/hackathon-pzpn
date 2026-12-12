# SPDX-License-Identifier: MIT
"""Linux. Zatrzymuje własny proces solvera po pierwszym poprawnym zapisie."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic, sleep

from stress import measure, mixed_instance, repair_cycle, split_instance

ROOT = Path(__file__).resolve().parent


def interrupt(data, delay):
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))[:2]))
    with tempfile.TemporaryDirectory() as work:
        source, result = Path(work) / "in.json", Path(work) / "out.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        cmd = ["taskset", "-c", cpus, "prlimit", "--as=1073741824", "--",
               sys.executable, "-B", str(ROOT / "solver.py"),
               "--input", str(source), "--output", str(result)]
        start = monotonic()
        first = None
        with subprocess.Popen(cmd, cwd=work) as process:
            try:
                while monotonic() - start < 20:
                    if result.exists():
                        answer = json.loads(result.read_text(encoding="utf-8"))
                        if answer["status"] == "FEASIBLE":
                            first = answer["matches"]
                            elapsed = monotonic() - start
                            sleep(delay)
                            break
                        if answer["status"] != "UNKNOWN":
                            raise ValueError(f"Znane rozwiązanie, solver zwrócił {answer['status']}")
                    if process.poll() is not None:
                        # Uwzględnij ostatni zapis pomiędzy odczytem i poll().
                        process.wait()
                        answer = json.loads(result.read_text(encoding="utf-8"))
                        if answer["status"] == "FEASIBLE":
                            first = answer["matches"]
                            elapsed = monotonic() - start
                        break
                    sleep(0.005)
            finally:
                stopped = process.poll() is None
                if stopped:
                    process.kill()
                process.wait()
        if first is None or elapsed > 20:
            raise TimeoutError("Brak terminarza na dysku w limicie 20 s")
        if process.returncode not in (0, -9):
            raise RuntimeError(f"Błąd procesu {process.returncode}")
        final = json.loads(result.read_text(encoding="utf-8"))
        if final["status"] != "FEASIBLE":
            raise ValueError("Po zatrzymaniu utracono odpowiedź")
        before, after = measure(data, first), measure(data, final["matches"])
        if after > before and data["scored"] != ["K4"]:
            raise ValueError(f"Utracono lepszy wynik {before} na rzecz {after}")
        return round(elapsed, 3), before, after, process.returncode == -9


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=9800)
    parser.add_argument("--count", type=int, default=4)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout)
    writer.writerow(["seed", "variant", "delay", "first_s", "first_cost", "saved_cost", "killed"])
    for seed in range(args.seed, args.seed + args.count):
        for name, generator, params in [
            ("split", split_instance, ("K3", seed)), ("odd", mixed_instance, ("K4", seed)),
            ("mixed", mixed_instance, ("K23", seed)), ("cycle3", repair_cycle, (seed,)),
            ("cycle6", repair_cycle, (seed, 25, 6)),
        ]:
            delay = (0, 0.02, 0.1, 0.3)[seed % 4]
            data, _ = generator(*params)
            writer.writerow([seed, name, delay, *interrupt(data, delay)])
            sys.stdout.flush()


if __name__ == "__main__":
    main()
