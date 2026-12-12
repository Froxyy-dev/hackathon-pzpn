#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Lokalny benchmark syntetycznych kandydatów. Uruchom z --watch lub jednorazowo.

Przesiew zapisuje ranking.json i runs/, --full zapisuje ranking.full.json
i runs-full/. Po sortowaniu po diverse_rank każda rodzina występuje raz
przed drugą turą. Wynik trudności nie jest punktacją jury.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from pzpn2026.validator import validate, PASS

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out/challenge"
CACHE = OUT / ".rank-cache"
VERSIONS = ("old", "current")
ENV = (sys.version, *(version(k) for k in ("ortools", "numpy", "pandas")))
UNSAT = "INFEASIBLE_PROVEN"


def save(path, data):
    raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    if path.exists() and path.read_bytes() == raw:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(raw)
    os.replace(tmp.name, path)


def sources(old):
    def read(name):
        if old:
            return subprocess.check_output(
                ["git", "show", f"solver-v1:LockedIn-PZPN-repo/{name}"], cwd=ROOT)
        return (ROOT / name).read_bytes()

    files = {name: read(name) for name in ("solver.py", "check.py")}
    if old:
        # Zachowaj klucz historycznego pomiaru jednoplikowego solvera v1.
        digest = sha256(b"\0".join(files.values())).hexdigest()
    else:
        for path in sorted((ROOT / "solver").glob("*.py")):
            name = path.relative_to(ROOT).as_posix()
            files[name] = read(name)
        # Zmiana treści lub nazwy dowolnego modułu unieważnia pomiar.
        digest = sha256(b"\0".join(name.encode() + b"\0" + raw
                                  for name, raw in files.items())).hexdigest()
    return digest, files


def card_limit(data):
    if data.get("mode") == "in_season" or {"K3", "K4", "K23"}.intersection(data.get("scored", [])):
        return 20
    return 10 if len(data["teams"]) <= 8 else 60


def cache_file(digest, raw, limit, full):
    key = sha256(repr((1, ENV, digest, sha256(raw).hexdigest(), limit, full)).encode()).hexdigest()
    return CACHE / (key + ".json")


def measure(code, raw, limit, full):
    digest, files = code
    cache = cache_file(digest, raw, limit, full)
    if cache.exists():
        return json.loads(cache.read_bytes())
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        work = Path(folder)
        for name, content in files.items():
            (work / name).parent.mkdir(exist_ok=True)
            (work / name).write_bytes(content)
        (work / "input.json").write_bytes(raw)
        output = work / "output.json"
        cmd = [sys.executable, "-B", "solver.py", "--input", "input.json", "--output", output.name]
        if not full:
            cmd += ["--seconds", str(limit)]
        deadline = time.time_ns() + int(limit * 1e9)
        start = time.monotonic()
        timed_out = False
        with subprocess.Popen(cmd, cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as proc:
            try:
                _, err = proc.communicate(timeout=max(0, limit - (time.monotonic() - start)))
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.kill()
                _, err = proc.communicate()
        elapsed = time.monotonic() - start
        try:
            answer = json.loads(output.read_bytes()) if output.stat().st_mtime_ns <= deadline else None
        except (OSError, ValueError):
            answer = None
        result = dict(answer=answer, runtime_s=round(elapsed, 6), limit_s=limit,
                      timed_out=timed_out, returncode=proc.returncode, code_sha256=digest,
                      measured_utc=datetime.now(timezone.utc).isoformat())
        if err:
            result["stderr"] = err.decode(errors="replace")[-500:]
        save(cache, result)
        return result


def assess(data, answer, expected):
    report = validate(data, answer, {"status": expected})
    status = report["reported_status"]
    if expected == UNSAT and status == "FEASIBLE" and report["verdict"] == PASS:
        raise ValueError("znaleziono poprawny terminarz mimo deklaracji sprzeczności")
    return dict(status=status, valid=report["verdict"] == PASS and status == expected,
                summary=report["summary"], breaks=report["breaks"], changes=report["changed_matches"],
                false_infeasible=report["false_infeasible"],
                conditions={k: v["score"] for k, v in report["conditions"].items()})


def candidate(path):
    meta = json.loads((path / "meta.json").read_bytes())
    raw = (path / "input.json").read_bytes()
    data = json.loads(raw)
    witness = json.loads((path / "witness.json").read_bytes())
    if meta["id"] != path.name or not all(isinstance(meta[k], str) and meta[k] for k in ("category", "family")):
        raise ValueError("niezgodny id, category lub family")
    expected = meta["expected_status"]
    if expected not in ("FEASIBLE", UNSAT, "INVALID_INPUT"):
        raise ValueError("nieobsługiwany expected_status")
    check = assess(data, witness, expected)
    if not check["valid"]:
        raise ValueError("witness: " + check["summary"])
    row = dict(id=path.name, source=path.parent.name, path=str(path.relative_to(ROOT)),
               category=meta["category"], family=meta["family"], seed=meta.get("seed"),
               expected_status=expected, input_sha256=sha256(raw).hexdigest(),
               witness=check, card_limit_s=card_limit(data))
    if expected == UNSAT:
        row["proof_verified"] = False
        row["proof_supplied"] = bool(meta.get("proof"))
    return row, data, raw


def score(row, data):
    """Średnia dwóch wersji. Do 20 za czas, 60 za jakość albo 70/80 za błąd."""
    scored = set(data.get("scored", []))
    metric = None
    if row["expected_status"] == "FEASIBLE":
        if "K23" in scored or data.get("mode") == "in_season":
            metric = "changes"
        elif scored.intersection(("K3", "K5", "L5")):
            metric = "breaks"
    best = None
    if metric:
        best = min(row[k][metric] for k in (*VERSIONS, "witness") if row[k]["valid"])
    row.update(metric=metric, best_observed=best)
    reasons = []
    for name in VERSIONS:
        run = row[name]
        points = 20 * min(1, run["runtime_s"] / run["limit_s"])
        detail = run["status"] or "brak wyniku"
        if not run["valid"]:
            points += 80 if run["false_infeasible"] else 70
            detail += " (błąd)"
        else:
            losses = [1-v for v in run["conditions"].values() if v is not None]
            if metric:
                value = run[metric]
                losses.append((value - best) / max(1, value))
                unit = "zmian" if metric == "changes" else "przerw"
                detail = f"{value} {unit}, najlepszy wynik {best}"
            loss = max(losses, default=0)
            points += 60 * loss
            run["quality_loss"] = round(loss, 6)
            if loss and not metric:
                detail += f" (strata {loss:.0%})"
        run["difficulty"] = round(points, 4)
        stop = " (limit)" if run["timed_out"] else ""
        reasons.append(f"{name} {detail}, {run['runtime_s']:.3f}/{run['limit_s']:g} s{stop}")
    row["reason"] = " | ".join(reasons)
    row["score"] = round(sum(row[n]["difficulty"] for n in VERSIONS) / 2, 4)


def ranking(rows):
    ordered = sorted(rows, key=lambda x: (-x["score"], x["id"]))
    seen = Counter()
    for row in ordered:
        seen[row["family"]] += 1
        row["family_rank"] = seen[row["family"]]
    for i, row in enumerate(sorted(ordered, key=lambda x: x["family_rank"]), 1):
        row["diverse_rank"] = i
    return ordered


def benchmark(job, codes, args, pool, runs):
    path, row, data, raw, limit, cached = job
    if cached:
        results = [measure(code, raw, limit, args.full) for code in codes]
    else:
        # Blokada wspólna dla trybu pełnego i przesiewu.
        with (CACHE / "workers.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            tasks = [pool.submit(measure, code, raw, limit, args.full) for code in codes]
            wait(tasks)
            results = [task.result() for task in tasks]
    if (path / "input.json").read_bytes() != raw:
        raise ValueError("zmiana input.json podczas pomiaru")
    for name, result in zip(VERSIONS, results):
        answer = result.pop("answer")
        result.update(assess(data, answer, row["expected_status"]))
        row[name] = result
        target = runs / path.name / (name + ".json")
        if result["valid"]:
            save(target, answer)
        else:
            target.unlink(missing_ok=True)
    score(row, data)
    return row


def scan(args, pool, old):
    suffix = ".full" if args.full else ""
    target = OUT / f"ranking{suffix}.json"
    runs = OUT / ("runs-full" if args.full else "runs")
    codes = (old, sources(False))
    paths = sorted(p for p in (OUT / "candidates").glob("*/*") if p.is_dir())
    counts = Counter(p.name for p in paths)
    rows, errors, jobs = {}, {}, []
    # Gdy zmienił się kod, odtwórz poprzedni pomiar z tego samego wejścia
    # i budżetu. Nie przenoś starych wyników między różnymi instancjami.
    prior = {x["id"]: x for x in json.loads(target.read_bytes())} if target.exists() else {}
    invalid = (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError)

    def reject(path, error):
        rows.pop(path.name, None)
        errors[str(path.relative_to(ROOT))] = str(error)
        for name in VERSIONS:
            (runs / path.name / (name + ".json")).unlink(missing_ok=True)

    def publish():
        save(OUT / f"ranking{suffix}.errors.json", errors)
        save(target, ranking(rows.values()))

    for path in paths:
        try:
            if counts[path.name] > 1:
                raise ValueError("powtórzony id w kilku źródłach")
            row, data, raw = candidate(path)
            limit = row["card_limit_s"] if args.full else min(args.seconds, row["card_limit_s"])
            cached = all(cache_file(code[0], raw, limit, args.full).exists() for code in codes)
            job = (path, row, data, raw, limit, cached)
            previous = prior.get(path.name)
            if not cached and previous and previous["input_sha256"] == row["input_sha256"]:
                prior_codes = tuple((previous[n]["code_sha256"], {}) for n in VERSIONS)
                if all(cache_file(code[0], raw, limit, args.full).exists() for code in prior_codes):
                    fallback = (path, row.copy(), data, raw, limit, True)
                    prior_row = benchmark(fallback, prior_codes, args, pool, runs)
                    prior_row["refresh_pending"] = True
                    rows[path.name] = prior_row
            jobs.append(job)
        except invalid as exc:
            reject(path, exc)
    # W pełnym pomiarze wybieraj trudne rodziny na podstawie przesiewu.
    # Używaj tej informacji wyłącznie do kolejności, nigdy do punktacji.
    screen = OUT / "ranking.json"
    order = prior
    if args.full and screen.exists():
        order = {row["id"]: row for row in json.loads(screen.read_bytes())}

    def priority(job):
        path, row, _, _, _, cached = job
        previous = order.get(path.name, {})
        rank = previous.get("diverse_rank", math.inf)
        if previous.get("input_sha256") != row["input_sha256"]:
            rank = math.inf
        return (0 if cached else 1 if path.name not in rows else 2, rank)

    watched = getattr(args, "watch", False)
    known = set(paths)
    for job in sorted(jobs, key=priority):
        if not job[-1]:
            publish()
        try:
            rows[job[0].name] = benchmark(job, codes, args, pool, runs)
        except invalid as exc:
            reject(job[0], exc)
        if watched and not job[-1]:
            # Wszystkie wyniki z pamięci są już odtworzone. Po zmianie
            # solvera zakończ bieżącą parę i pobierz kod do kolejnej serii.
            if sources(False)[0] != codes[1][0]:
                for item in rows.values():
                    item["refresh_pending"] = True
                break
            if any(p not in known and p.is_dir()
                   for p in (OUT / "candidates").glob("*/*")):
                break
    publish()
    return len(rows), len(errors), target.stat().st_mtime_ns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="limity karty, domyślne budżety solverów")
    mode.add_argument("--seconds", default=3.0, type=float, help="limit przesiewu w sekundach")
    parser.add_argument("--watch", action="store_true", help="ponawiaj skan co 5 sekund")
    parser.add_argument("--jobs", choices=(1, 2), type=int, default=2)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds musi być dodatnie i skończone")
    CACHE.mkdir(parents=True, exist_ok=True)
    old = sources(True)
    previous = None
    with ThreadPoolExecutor(args.jobs) as pool:
        while True:
            with (CACHE / ("full.lock" if args.full else "screen.lock")).open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                result = scan(args, pool, old)
            if result != previous:
                print(f"{datetime.now().isoformat(timespec='seconds')} ranking {result[0]}, "
                      f"pominięte {result[1]}", flush=True)
                previous = result
            if not args.watch:
                return int(bool(result[1]))
            time.sleep(5)


if __name__ == "__main__":
    sys.exit(main())
