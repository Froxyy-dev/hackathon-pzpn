"""Odświeżaj archiwa po każdej nowej partii pomiarów."""
import time
from hashlib import sha256
import json

from pack_cases import OUT, diversify, eligible, export


def refresh(rows):
    cases = list(eligible(rows))
    if not cases:
        return
    export(cases, "top-all")
    if len(cases) >= 5:
        export(cases[:5], "top-5")
        diverse = diversify(cases)
        export(diverse[:5], "mix-5")


if __name__ == "__main__":
    previous = None
    while True:
        screen = OUT / "ranking.json"
        full = OUT / "ranking.full.json"
        if screen.exists():
            raw = screen.read_bytes()
            key = sha256(raw + (full.read_bytes() if full.exists() else b"")).digest()
            if key != previous:
                refresh(json.loads(raw))
                previous = key
        time.sleep(20)
