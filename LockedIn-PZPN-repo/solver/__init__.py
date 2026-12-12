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

# Dotychczasowe importy narzędzi weryfikujących pojedyncze etapy.
from .model import cp
from .circle import permuted_circle, sparse_circle
from .conflicts import (
    bye_conflict,
    group_conflict,
    odd_components,
    opponent_conflict,
    overfull_conflict,
)
from .groups import group_from_roles, paired_roles, split_schedule
from .matchings import (
    matching_layers,
    matching_marginals,
    matching_support,
    restricted_schedule,
    supported_dates,
)
from .model import HARD, Season, engine
from .orientation import orient_dates, orient_plan
from .quality import Quality
from .repairs import (
    remap_rounds,
    repair_dates,
    repair_hosts,
    repair_rounds,
    restrict_forced_runs,
)
from .trades import excluded_roles, repair_options, round_trade, trade_limits
