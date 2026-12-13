#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Lokalna ocena istniejących plików odpowiedzi. Nie uruchamia solvera ani API.

python score_public.py pzpn2026 results --report out/report.json
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def evaluate(package, outputs):
    # Używamy walidatora z pakietu jury. Nie kopiujemy go do obrazu solvera.
    tests = package / "tests"
    if not (package / "validator" / "__init__.py").is_file():
        raise ValueError("Wskaż rozpakowany katalog zawierający validator/ i tests/.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(package.resolve()))
    from validator import PASS, VERSION, load_json, validate_files

    reports = {}
    grouped = defaultdict(list)
    base = []
    for case in load_json(tests / "index.json"):
        name = case["test"]
        relative = Path(case["condition"]) / (name + ".output.json")
        rec = validate_files(tests / case["input"], outputs / relative, tests / case["expected"])
        reports[name] = rec
        if case["condition"] == "base":
            base.append(rec)
        # Liczymy także warunki jakości ocenione na kwalifikacjach.
        for code, info in rec["conditions"].items():
            grouped[code].append(info)
        scores = " ".join(f"{k}={v['score']}" for k, v in rec["conditions"].items())
        breaks = f"przerwy {rec['breaks']}" if rec["breaks"] is not None else ""
        print(
            f"{name:<9} {rec['verdict']:<7} {rec['reported_status'] or 'BRAK':<18} {breaks:<12} {scores}"
        )
        if rec["verdict"] != PASS:
            print("   ", rec["summary"])
        for k, info in rec["conditions"].items():
            if info["score"] != 1 and info["details"]:
                print("   ", k, info["details"][0])

    if len(base) != 5:
        raise ValueError("Karta wymaga pięciu testów kwalifikacyjnych w indeksie.")
    passed = sum(r["verdict"] == PASS for r in base)
    proven = sum(r["expected_status"] == "INFEASIBLE_PROVEN" and r["verdict"] == PASS for r in base)
    multiplier = 1 if passed == 5 else (0.5 if passed == 4 and proven == 2 else 0)
    breakdown = {}
    # Walidator przyznaje ułamki K5/L5 i ujemną ocenę za fałszywą sprzeczność.
    # Nieustaloną ocenę traktujemy jako 0 i ujawniamy liczbę takich przypadków.
    for k in sorted(grouped, key=lambda s: (s[0], int(s[1:]))):
        items = grouped[k]
        maximum = items[0]["points"]
        scores = [v["score"] for v in items]
        mean = max(0.0, sum(v or 0 for v in scores) / len(scores))
        breakdown[k] = dict(
            tests=len(items),
            maximum=maximum,
            points=round(maximum * mean, 6),
            unverified=scores.count(None),
        )
    raw = round(sum(x["points"] for x in breakdown.values()), 6)
    total = sum(x["maximum"] for x in breakdown.values())
    return dict(
        validator_version=VERSION,
        tests=reports,
        passed=sum(r["verdict"] == PASS for r in reports.values()),
        base_passed=passed,
        base_count=len(base),
        base_infeasible_passed=proven,
        multiplier=multiplier,
        conditions=breakdown,
        raw_points=raw,
        points=round(multiplier * raw, 6),
        maximum=total,
    )


def main():
    parser = argparse.ArgumentParser(description="Oceń odpowiedzi na testy jawne walidatorem PZPN.")
    parser.add_argument("package", type=Path, help="Katalog pakietu z validator/ i tests/")
    parser.add_argument(
        "results", type=Path, help="Katalog zawierający np. base/base_01.output.json"
    )
    parser.add_argument("--report", type=Path, help="Opcjonalna ścieżka do pełnego raportu JSON")
    args = parser.parse_args()
    try:
        result = evaluate(args.package, args.results)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    except (ValueError, OSError, ImportError, KeyError) as exc:
        parser.error(str(exc))
    print("\nPunkty za warunki przed zastosowaniem mnożnika")
    for code, row in result["conditions"].items():
        print(f"{code:4} {row['points']:8.4f} / {row['maximum']:2}   testów {row['tests']}")
    if any(v["unverified"] for v in result["conditions"].values()):
        print("Uwaga! Niezweryfikowane oceny policzono jako zero.")
    print(
        f"PASS {result['passed']}/{len(result['tests'])}   "
        f"kwalifikacje {result['base_passed']}/{result['base_count']}   "
        f"mnożnik {result['multiplier']:g}"
    )
    print(f"Testy jawne, bez oceny jury   {result['points']:.4f} / {result['maximum']}")
    return int(result["passed"] != len(result["tests"]))


if __name__ == "__main__":
    sys.exit(main())
