# SPDX-License-Identifier: MIT
"""Opcjonalny klient jednego testu API. Uruchamiaj poza kontenerem jury.

Zmienna środowiskowa PZPN_API_KEY musi zawierać klucz zespołu.
Przykład z zastępczym adresem serwera
    python play_api.py --url https://adres-api --kind base --submit
"""
import argparse
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    """Nie przekazuj klucza zespołu pod inny adres."""
    def redirect_request(self, *args, **kwargs):
        return None


def call(url, key, result=None):
    body = json.dumps(result, ensure_ascii=False).encode("utf-8") if result is not None else None
    req = Request(url, data=body, headers={"Content-Type": "application/json", "X-API-Key": key})
    with build_opener(NoRedirect()).open(req, timeout=20) as response:
        return json.load(response)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", required=True, help="Adres bazowy HTTPS podany przez organizatora")
    parser.add_argument("--kind", default="base", help="base lub kod warunku, np. K5 albo L5")
    parser.add_argument("--test", help="Nazwa konkretnego testu z API, np. base_p03")
    parser.add_argument("--submit", action="store_true", help="Pobierz jeden test i wyślij jego rozwiązanie")
    args = parser.parse_args(argv)
    if not args.submit:
        parser.error("Bez --submit program nie łączy się z API.")
    parts = urlsplit(args.url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.query or parts.fragment:
        parser.error("Podaj bazowy adres HTTPS bez danych logowania i parametrów.")
    key = os.getenv("PZPN_API_KEY", "").strip()
    if not key:
        parser.error("Ustaw klucz zespołu w zmiennej PZPN_API_KEY.")

    from solver import solve

    base = args.url.rstrip("/")
    query = {"kind": args.kind}
    if args.test:
        query["test"] = args.test
    start = time.monotonic()
    task = call(base + "/task?" + urlencode(query), key)
    print(f"Test {task['test']} ({task['kind']})", flush=True)
    deadline = start + float(task["ttl_seconds"])
    remaining = deadline - time.monotonic() - 5
    if remaining <= 0:
        raise SystemExit("Za mało czasu na obliczenia i wysłanie wyniku.")
    cap = 9 if len(task["data"]["teams"]) <= 8 else 54
    answer = solve(task["data"], seconds=min(remaining, cap))
    print(f"Wynik lokalny {answer['status']} po {time.monotonic()-start:.2f} s", flush=True)
    # Oddziel pobranie i wysłanie zgodnie z limitem jednego zapytania na sekundę.
    time.sleep(max(0, 1.05 - (time.monotonic() - start)))
    if time.monotonic() >= deadline:
        raise SystemExit("Upłynął termin wysłania wyniku.")
    verdict = call(base + "/result?" + urlencode({"token": task["token"]}), key, answer)
    print(verdict["verdict"], verdict["summary"])
    for error in verdict.get("errors", []):
        print(" ", error)
    for code, entry in verdict.get("conditions", {}).items():
        print(" ", code, entry["score"])
    print("Flaga zaliczona" if verdict.get("flag") else "Flaga jeszcze niezaliczona")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f"API zwróciło HTTP {error.code}. Sprawdź URL, klucz i rodzaj testu.") from None
    except (URLError, OSError):
        raise SystemExit("Błąd połączenia z API. Nie ponowiono żądania.") from None
    except (ValueError, TypeError, KeyError):
        raise SystemExit("Nieoczekiwany format danych lub wyniku. Sprawdź wersję API.") from None
