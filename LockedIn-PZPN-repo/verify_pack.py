# SPDX-License-Identifier: MIT
"""Oceń dokładnie ten ZIP, który ma trafić do organizatorów, w pełnym limicie."""
import argparse
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from pack_cases import PREFIX, reference, verify
from pzpn2026.validator import PASS, validate
from rank_cases import CACHE, card_limit, measure, sources


def compare(archive, stream):
    CACHE.mkdir(parents=True, exist_ok=True)
    codes = {"v1": sources(True), "current": sources(False)}
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["test", "solver", "status", "valid", "breaks", "changes", "baseline",
                     "target", "score", "seconds", "limit", "solver_sha256", "zip_sha256"])
    digest = sha256(archive).hexdigest()
    with ZipFile(BytesIO(archive)) as z:
        for entry in json.loads(z.read(PREFIX+"index.json")):
            raw = z.read(PREFIX+entry["input"])
            data = json.loads(raw)
            exp = json.loads(z.read(PREFIX+entry["expected"]))
            verify(data, reference(data, exp), exp)
            scale = exp.get("changes", exp.get("breaks", {}))
            for name, code in codes.items():
                result = measure(code, raw, card_limit(data), True)
                report = validate(data, result["answer"], exp)
                status = report["reported_status"]
                valid = report["verdict"] == PASS and status == exp["status"]
                score = report["conditions"][exp["condition"]]["score"] if valid else 0
                writer.writerow([entry["test"], name, status, valid, report["breaks"],
                                 report["changed_matches"], scale.get("baseline"),
                                 scale.get("target"), score, result["runtime_s"],
                                 result["limit_s"], code[0], digest])
                stream.flush()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    compare(cli.parse_args().archive.read_bytes(), sys.stdout)
