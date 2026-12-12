#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sprawdź stan zespołu lub uzupełnij brakujące testy. Klucz pozostaje w pamięci."""
import argparse
from getpass import getpass
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

from play_api import call

HOST = "https://hackathon-api.laczynaspilka.pl"
KINDS = "base K1 K5 K6 K7 K8 K13 K14 K15 K16 K17 K18 K19 K20 L1 L2 L4 L5 K3 K4 K23".split()


def missing(status):
    for name, passed in status["base_tests"].items():
        if not passed:
            yield "base", name
    for code in KINDS[1:]:
        count = status["conditions"][code]["tests"]
        for i in range(1, count + 1):
            name = f"{code}_p{i:02d}"
            attempt = status["tests"].get(name, {})
            if not attempt.get("passed") or attempt.get("best_scores", {}).get(code, 1) < 1:
                yield code, name


def show(status):
    print("Zespół", status["team"], "· flaga", "tak" if status["flag"] else "nie",
          "· podgląd", status["points_preview"], "/ 195", flush=True)
    todo = list(missing(status))
    print("Liczba brakujących testów", len(todo))
    for name, row in status["tests"].items():
        if row.get("passed") and any(s is not None and s < 1 for s in row.get("best_scores", {}).values()):
            print(name, "zaliczony z częściową punktacją", row["best_scores"])
    return todo


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_mutually_exclusive_group(required=True)
    actions.add_argument("--status", action="store_true", help="Tylko odczyt stanu przez GET /status.")
    actions.add_argument("--submit-missing", action="store_true",
                         help="Pobierz i odeślij wyniki dla niezaliczonych testów.")
    args = cli.parse_args()
    key = (os.environ.get("PZPN_API_KEY") or getpass("Klucz zespołu: ")).strip()
    if not key:
        raise SystemExit("Brak klucza.")
    last = 0.0

    def request(path, query=None, answer=None):
        nonlocal last
        time.sleep(max(0, last + 1.4 - time.monotonic()))
        last = time.monotonic()
        url = HOST + "/" + path + ("?" + urlencode(query) if query else "")
        return call(url, key, answer)

    todo = show(request("status"))
    if args.status or not todo:
        return
    from solver import solve, time_budget
    for kind, name in todo:
        start = time.monotonic()
        obj = request("task", {"kind": kind, "test": name})
        if (obj["kind"], obj["test"]) != (kind, name):
            raise SystemExit("Niespodziewana nazwa zadania. Wysyłka zatrzymana.")
        deadline = start + float(obj["ttl_seconds"])
        data = obj["data"]
        budget = min(time_budget(data), deadline - time.monotonic() - 1.5)
        if budget <= 0:
            print(name, "za mało czasu na odpowiedź")
            continue
        result = solve(data, seconds=budget)
        if result["status"] == "UNKNOWN" or time.monotonic() + 0.5 >= deadline:
            print(name, "pominięto wysłanie", result["status"])
            continue
        rep = request("result", {"token": obj["token"]}, result)
        print(name, rep["verdict"], {k: v["score"] for k, v in rep.get("conditions", {}).items()},
              flush=True)
    if show(request("status")):
        raise SystemExit("Pozostały niezaliczone testy.")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        raise SystemExit(f"Serwer zwrócił HTTP {exc.code}. Sprawdź stan przed ponowieniem.") from None
    except (OSError, URLError, ValueError, TypeError, KeyError):
        raise SystemExit("Błąd połączenia lub formatu danych. Sprawdź stan przed ponowieniem.") from None
