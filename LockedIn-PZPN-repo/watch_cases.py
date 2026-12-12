"""Odświeżaj archiwa po każdej nowej partii pomiarów."""
import time
from hashlib import sha256
import json

from pack_cases import OUT, current_rows, diversify, eligible, export
from rank_cases import sources


def refresh(rows):
    cases = list(eligible(rows))
    if not cases:
        return
    export(cases, "top-all")
    if len(cases) >= 5:
        export(cases[:5], "top-5")
        diverse = diversify(cases)
        export(diverse[:5], "mix-5")


def refresh_full(rows, digest):
    cases = list(eligible(current_rows(rows, digest)))
    if cases:
        export(cases, f"full-top-{digest[:12]}-all")
    if len(cases) >= 5:
        export(diversify(cases)[:5], f"full-mix-{digest[:12]}-5")


if __name__ == "__main__":
    previous = None
    while True:
        screen = OUT / "ranking.json"
        full = OUT / "ranking.full.json"
        if screen.exists():
            raw = screen.read_bytes()
            measurements = full.read_bytes() if full.exists() else b"[]"
            digest = sources(False)[0]
            key = sha256(raw + measurements + digest.encode()).digest()
            if key != previous:
                refresh_full(json.loads(measurements), digest)
                refresh(json.loads(raw))
                previous = key
        time.sleep(20)
