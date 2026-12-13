# SPDX-License-Identifier: MIT
"""Oceń dołączone odpowiedzi lub przelicz jawne zadania w osobnym katalogu."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile, BadZipFile

URL = "https://hackathon-api.laczynaspilka.pl/pzpn2026-pakiet.zip"
SHA256 = "9b1deba2153c6a3a59949b14768d0b1707eb74e16f71522704cc29e2e492f16c"
ROOT = Path(__file__).resolve().parent


def unpack(dest):
    local = os.environ.get("PZPN_ZIP")
    if local:
        archive = Path(local).read_bytes()
    else:
        with urlopen(URL, timeout=30) as response:
            archive = response.read()
    # Pakiet zawiera wykonywalny kod walidatora. Sprawdzamy go przed rozpakowaniem.
    if hashlib.sha256(archive).hexdigest() != SHA256:
        raise ValueError("Inny pakiet niż etap 2. Ustaw PZPN_ZIP na ścieżkę do oryginalnego ZIP.")
    with ZipFile(io.BytesIO(archive)) as package:
        package.extractall(dest)
    return Path(dest) / "pzpn2026"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["verify", "public"])
    mode = parser.parse_args().mode
    results = ROOT / "results"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            package = unpack(tmp)
            if mode == "public":
                results = ROOT / "out" / "public"
                subprocess.run(
                    [sys.executable, ROOT / "batch.py", package / "tests", results], check=True
                )
            return subprocess.call(
                [
                    sys.executable,
                    ROOT / "score_public.py",
                    package,
                    results,
                    "--report",
                    ROOT / "out" / f"{mode}.json",
                ]
            )
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Ocena pakietu PZPN nie powiodła się. {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
