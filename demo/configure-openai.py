"""Lokalny formularz do podłączenia klucza. Nie przyjmuje klucza w argumentach."""

import subprocess

from openai_rules import save_api_key, translate


def configure():
    result = subprocess.run(
        [
            "zenity",
            "--password",
            "--title=LockedIn · wklej klucz OpenAI API do testu GPT-4.1 mini",
        ],
        check=False,
        stdout=subprocess.PIPE,
        text=True,
    )
    if result.returncode:
        return
    key = result.stdout.strip()
    if not key.startswith("sk-") or not key.isascii() or any(c.isspace() for c in key):
        raise ValueError("Sprawdź format klucza OpenAI.")
    rule = translate("Motor ma rozpocząć sezon u siebie", ["Motor", "Lech"], key)
    if rule != {"kind": "home", "clubs": ["Motor"], "round": 1}:
        raise ValueError(
            "Nie udało się potwierdzić poprawnej interpretacji reguły testowej."
        )
    save_api_key(key)
    subprocess.run(
        ["zenity", "--info", "--text=OpenAI działa. Odśwież stronę dema."], check=False
    )


if __name__ == "__main__":
    try:
        configure()
    except ValueError as error:
        subprocess.run(["zenity", "--error", "--text=" + str(error)], check=False)
