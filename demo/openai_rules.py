"""Adapter OpenAI dla planu sezonu. Klucz pozostaje poza katalogiem HTTP."""

import json
import os
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / ".env"
MODEL = "gpt-4.1-mini"


def config_lines():
    if not CONFIG.exists():
        return []
    return CONFIG.read_text(encoding="utf-8-sig").splitlines()


def is_openai_entry(line):
    name, separator, _ = line.partition("=")
    return bool(separator) and name.strip() == "OPENAI_API_KEY"


def api_key():
    for line in config_lines():
        if is_openai_entry(line):
            return line.partition("=")[2].strip().strip("\"'")
    return ""


def save_api_key(key):
    """Zmień tylko wpis OpenAI, zachowując klucz PZPN i komentarze."""
    if not key.startswith("sk-") or not key.isascii() or any(c.isspace() for c in key):
        raise ValueError("Sprawdź format klucza OpenAI.")
    lines = [line for line in config_lines() if not is_openai_entry(line)]
    if not CONFIG.exists():
        lines.append("PZPN_API_KEY=")
    lines.append("OPENAI_API_KEY=" + key)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=CONFIG.parent, prefix=".env.", delete=False
    ) as file:
        file.write("\n".join(lines) + "\n")
    os.replace(file.name, CONFIG)


def translate(text, teams, key):
    prompt = """Przełóż jedną polską prośbę o terminarz piłkarski na JSON.
Pola kind, clubs (lista dokładnych nazw), round (kolejka 1–34, inauguracja = 1).
home i away dotyczą jednego klubu u siebie lub na wyjeździe. Remont stadionu oznacza away.
tv to ustalony mecz [gospodarz, gość], ban to zabroniona para w danej kolejce.
security to zakaz jednoczesnego goszczenia dwóch klubów, separate rozdziela
dwa mecze [A,B,C,D]. Dla security i separate ustaw round=1.
logic łączy dwie role klubów w tej samej kolejce. Wtedy dodaj op (implies dla
jeśli…to, and dla obu, or dla co najmniej jednego) i roles (dwie wartości home
lub away w kolejności clubs). Tylko dla logic brak numeru oznacza round=0.
Rozpocząć sezon, otworzyć sezon, pierwszy mecz sezonu oznaczają pierwszą kolejkę.
Numer kolejki podany w jednej części zdania obowiązuje całą formułę.
Przykłady:
Lech ma rozpocząć sezon u siebie → {"kind":"home","clubs":["Lech"],"round":1}
Jeśli Legia gra u siebie w 7. kolejce, to GKS gra na wyjeździe. → {"kind":"logic","op":"implies","clubs":["Legia","GKS"],"roles":["home","away"],"round":7}
Nie zgaduj. Niejednoznaczne, nieobsługiwane i inne polecenia oznacz kind unknown.
Dopuszczalne kluby: """ + ", ".join(teams)
    payload = {
        "model": MODEL,
        "store": False,
        "temperature": 0,
        "max_completion_tokens": 180,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": text},
        ],
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        json.dumps(payload).encode(),
        {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=16) as response:
            rule = json.loads(json.load(response)["choices"][0]["message"]["content"])
        if rule.get("kind") == "unknown":
            raise ValueError("Doprecyzuj regułę, kluby i kolejkę.")
        fields = ["kind", "clubs", "round"]
        if rule.get("kind") == "logic":
            fields.extend(["op", "roles"])
        return {k: rule[k] for k in fields}
    except urllib.error.HTTPError as error:
        reason = {
            401: "Sprawdź klucz API.",
            403: "Sprawdź dostęp projektu do modelu.",
            429: "Sprawdź limit zapytań i środki w projekcie.",
        }
        raise ValueError(
            "OpenAI · " + reason.get(error.code, "Błąd API. Spróbuj ponownie.")
        ) from None
    except OSError:
        raise ValueError("Brak połączenia z OpenAI. Możesz użyć formularza.") from None
    except (KeyError, IndexError, AttributeError, TypeError, json.JSONDecodeError):
        raise ValueError("Nie udało się odczytać reguły z odpowiedzi OpenAI.") from None
