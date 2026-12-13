# SPDX-License-Identifier: MIT
"""Lokalna aplikacja operatora. Uruchom poleceniem python server.py."""

import argparse
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import urlopen

SOLVER = Path(__file__).resolve().parents[1] / "solver"
sys.path.insert(0, str(SOLVER))
import planner
from kolejka import solve

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
PUBLIC = ROOT / "public"
ASSETS = {
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".woff2": "font/woff2",
    ".ico": "image/x-icon",
    ".txt": "text/plain",
}
MAX_BODY = 1024 * 1024
SOLVER_LOCK = Lock()


def explain(data, ids):
    """Podaj konkretną przyczynę, jeśli wynika z prostego układu reguł w konflikcie."""
    teams = data["teams"]
    width = len(teams) - 1 + len(teams) % 2
    picks = []
    for item in data.get("tv_picks", []):
        if item["id"] not in ids:
            continue
        r, pair, home = item["round"], frozenset(item["teams"]), item.get("home")
        if r > width:
            r -= width
            if home is not None:
                home = next(iter(pair - {home}))
        picks.append((r, pair, home))

    prefix = (
        "Po uwzględnieniu lustra rund "
        if data.get("legs", 1) == 2
        else "W tym układzie "
    )
    for (r, pair, h), (s, other, g) in combinations(picks, 2):
        if pair == other:
            name = " – ".join(sorted(pair))
            if r != s:
                return (
                    prefix
                    + f"mecz {name} wypada w kolejkach {r} i {s} tej samej rundy. "
                    "Każda para może zagrać tylko raz w rundzie."
                )
            if h is not None and g is not None and h != g:
                return (
                    prefix + f"mecz {name} ma dwóch różnych gospodarzy w kolejce {r}."
                )
        elif r == s and pair & other:
            club = next(iter(pair & other))
            return prefix + f"klub {club} musiałby zagrać dwa mecze w kolejce {r}."

    for r in range(1, width + 1):
        home = {h for rd, _, h in picks if rd == r and h is not None}
        for pair in data.get("security_pairs", []):
            if pair["id"] in ids and set(pair["teams"]) <= home:
                a, b = pair["teams"]
                return (
                    f"W kolejce {r} kluby {a} i {b} musiałyby jednocześnie zagrać u siebie. "
                    f"Wyklucza to warunek bezpieczeństwa {pair['id']}."
                )
        if len(teams) % 2:
            continue
        occupied = {t for rd, pair, _ in picks if rd == r for t in pair}
        left = set(teams) - occupied
        if len(left) == 2:
            for s, pair, _ in picks:
                if r != s and left == pair:
                    a, b = sorted(pair)
                    return (
                        f"W kolejce {r} pozostają tylko {a} i {b}, więc muszą zagrać ze sobą. "
                        f"Ich mecz wyznaczono już na kolejkę {s}. "
                        "Każda para może zagrać tylko raz w rundzie."
                    )
    if ids:
        return (
            "Wskazanych warunków nie da się spełnić jednocześnie z zasadami ligi. "
            "Zmień jeden z nich i przelicz terminarz."
        )
    return "Nie istnieje terminarz spełniający wszystkie obowiązujące warunki."


def suggest_pick(data, ids):
    """Proponuj jedną korektę TV wyłącznie po znalezieniu kompletnego terminarza."""
    from time import monotonic

    from check import validate

    picks = data.get("tv_picks", [])
    deadline = monotonic() + 1.5
    # Później dodane wybory są pierwszymi kandydatami do zmiany.
    proposals = []
    for pick in reversed(picks):
        if pick["id"] not in ids:
            continue
        left = deadline - monotonic()
        if left < 0.05:
            break
        remaining = [p for p in picks if p["id"] != pick["id"]]
        reduced = dict(data, tv_picks=remaining, scored=[])
        answer = solve(reduced, seconds=min(left, 0.45))
        if answer["status"] != "FEASIBLE":
            continue
        for match in answer["matches"]:
            if {match["home"], match["away"]} != set(pick["teams"]):
                continue
            replacement = dict(pick, round=match["round"])
            if pick.get("home") is not None:
                replacement["home"] = match["home"]
            if replacement == pick:
                continue
            validate(dict(data, tv_picks=remaining + [replacement]), answer["matches"])
            cost = (
                replacement.get("home") != pick.get("home"),
                abs(pick["round"] - replacement["round"]),
            )
            proposals.append((cost, replacement))
    return min(proposals, key=lambda x: x[0])[1] if proposals else None


class Operator(BaseHTTPRequestHandler):
    def reply(self, status, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/capabilities":
            return self.reply(200, {"solve": True, "lockedInPresentation": True})
        if path in ("/Scenariusz.pdf", "/Kadry.pdf", "/Prezentacja.pdf"):
            return self.reply(
                200, (ROOT / "prezentacja" / path[1:]).read_bytes(), "application/pdf"
            )
        if path == "/classic":
            return self.reply(200, (ROOT / "classic.html").read_bytes(), "text/html")
        if path == "/bonus":
            return self.reply(200, (WEB / "index.html").read_bytes(), "text/html")
        if path == "/ui/rules.css":
            return self.reply(200, (ROOT / "ui/rules.css").read_bytes(), "text/css")
        if path in ("/", "/index.html"):
            return self.reply(200, (ROOT / "index.html").read_bytes(), "text/html")
        if path == "/league":
            return self.reply(200, (SOLVER / "examples/league16.json").read_bytes())
        if path == "/example":
            return self.reply(200, (SOLVER / "examples/base.json").read_bytes())
        base = WEB if path.startswith("/web/") else PUBLIC
        name = path.removeprefix("/web/") if base == WEB else path.lstrip("/")
        if name and all(not part.startswith(".") for part in name.split("/")):
            asset = (base / name).resolve()
            mime = ASSETS.get(asset.suffix)
            if mime and asset.is_relative_to(base) and asset.is_file():
                return self.reply(200, asset.read_bytes(), mime)
        self.reply(404, {"error": "Nie znaleziono zasobu."})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/solve", "/provider", "/plan", "/ai"):
            return self.reply(404, {"error": "Nie znaleziono zasobu."})
        if path != "/solve":
            port = self.server.server_port
            if self.headers.get("Origin") not in {
                f"http://127.0.0.1:{port}",
                f"http://localhost:{port}",
            }:
                return self.reply(403, {"error": "Niedozwolone źródło żądania."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Oczekiwano danych w formacie JSON."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length > MAX_BODY:
            return self.reply(413, {"error": "Rozmiar danych przekracza 1 MiB."})
        if length <= 0:
            return self.reply(400, {"error": "Brak danych lub błędna długość żądania."})
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if path != "/solve":
                if length > 25000:
                    return self.reply(413, {"error": "Za dużo reguł."})
                try:
                    return self.reply(200, planner.handle(path, data))
                except ValueError as exc:
                    return self.reply(200, {"error": str(exc)})
            if not isinstance(data, dict) or not isinstance(data.get("teams"), list):
                return self.reply(
                    400, {"error": "Prześlij obiekt z listą drużyn w polu teams."}
                )
            n = len(data["teams"])
            if (
                not 2 <= n <= 25
                or not all(isinstance(t, str) and t for t in data["teams"])
                or len(set(data["teams"])) != n
            ):
                return self.reply(
                    400, {"error": "Podaj od 2 do 25 różnych nazw drużyn."}
                )
            if data.get("legs", 1) not in (1, 2):
                return self.reply(400, {"error": "Liczba rund musi wynosić 1 albo 2."})
            with SOLVER_LOCK:
                answer = solve(data, seconds=2 if n <= 8 else 5)
                if answer.get("status") == "INFEASIBLE_PROVEN":
                    ids = set(answer.get("conflict", []))
                    answer["explanation"] = explain(data, ids)
                    answer["suggestion"] = suggest_pick(data, ids)
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            return self.reply(
                400, {"error": "Podaj prawidłowy plik JSON w kodowaniu UTF-8."}
            )
        except (
            TypeError,
            ValueError,
            KeyError,
            AttributeError,
            IndexError,
            OverflowError,
            StopIteration,
        ):
            return self.reply(
                400,
                {"error": "Sprawdź format warunków, nazwy drużyn i numery kolejek."},
            )
        except (RuntimeError, OSError, AssertionError) as exc:
            self.log_error("Błąd obliczeń %r", exc)
            return self.reply(
                500, {"error": "Nie udało się wykonać obliczeń. Sprawdź log serwera."}
            )
        self.reply(200, answer)


def show_demo(url):
    return subprocess.Popen(
        [
            "firefox",
            "--new-window",
            url + "/?show#0",
            "--new-window",
            url + "/prezenter.html",
        ]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lokalny panel operatora ligi")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--show", action="store_true", help="Otwórz demo i pulpit w Firefoksie"
    )
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    try:
        listener = ThreadingHTTPServer(("127.0.0.1", args.port), Operator)
    except OSError:
        try:
            with urlopen(url + "/capabilities", timeout=1) as response:
                running = json.load(response).get("lockedInPresentation")
        except (OSError, ValueError, AttributeError):
            running = False
        if not running:
            parser.error(f"Port {args.port} jest zajęty. Wybierz inny przez --port.")
        print(f"LockedIn działa pod adresem {url}/")
        if args.show:
            try:
                show_demo(url).wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
        sys.exit(0)
    with listener as server:
        print(
            f"Panel operatora pod adresem http://127.0.0.1:{server.server_port}/",
            flush=True,
        )
        if args.show:
            show_demo(f"http://127.0.0.1:{server.server_port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
