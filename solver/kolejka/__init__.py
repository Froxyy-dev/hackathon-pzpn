# SPDX-License-Identifier: MIT
"""Terminarz PZPN. Wejście do solvera jest w planning.solve.

W plikach JSON kolejki są numerowane od 1. Indeksy zmiennych CP-SAT
zaczynają się od 0. Limity czasu mierzymy zegarem monotonicznym.
"""

import os
from time import monotonic

START = monotonic()

# Limit procesu obejmuje import bibliotek i wszystkie ich wątki.
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"

from .planning import solve, time_budget

__all__ = ["solve", "time_budget"]
