# Treningowe API PZPN

[Tablica](https://hackathon-api.laczynaspilka.pl/) · [Dokumentacja](https://hackathon-api.laczynaspilka.pl/reference) · [OpenAPI](https://hackathon-api.laczynaspilka.pl/openapi.json) · [Liczebność puli](https://hackathon-api.laczynaspilka.pl/kinds)

**Wszystkie testy treningowe zostały już zaliczone.** Do pracy offline wystarcza [zapis odpowiedzi statusowej](../reports/LockedIn-API.json). Stan pochodzi z 11 grudnia 2026. Sprawdzenie po zamrożeniu kodu odbywa się osobno.

## Odczyt na żywo

```bash
python team_api.py --status
```

Skrypt zapyta o klucz w terminalu bez wyświetlania znaków. Alternatywnie odczyta `PZPN_API_KEY` ze środowiska. Nie umieszczaj wartości klucza w plikach projektu, argumentach poleceń ani w historii Git.

## Opcjonalna wysyłka

Poniższe polecenie pobiera aktualny stan, rozwiązuje i wysyła wyłącznie niezaliczone przypadki. Zaliczone z częścią punktów są tylko wypisywane. Jeżeli komplet jest już zapisany, klient zakończy działanie po odczycie.

```bash
python team_api.py --submit-missing
```

`team_api.py` to uporządkowana, sekwencyjna wersja obsługi serii. Przyjęto nazwy testów `K5_p01` itp. zgodne z zapisem z 11 grudnia. Obsługa błędów HTTP zatrzymuje serię. Przy ograniczeniu ruchu odczekaj, odczytaj stan i w razie potrzeby powtórz polecenie. Skrypt pomija wyniki `UNKNOWN`. Dołączona wersja klienta seryjnego była sprawdzana lokalnie. Historyczne zgłoszenia wykonywał osobny skrypt z tym samym solverem.

Do powtórzenia pojedynczego testu można użyć klienta `play_api.py`. To polecenie faktycznie wysyła rozwiązanie, także gdy test był już zaliczony. Poniższy fragment zakłada Bash.

```bash
(
  read -rsp 'Klucz zespołu ' PZPN_API_KEY
  echo
  export PZPN_API_KEY
  python play_api.py --url https://hackathon-api.laczynaspilka.pl --kind L5 --test L5_p01 --submit
)
```

## Co płynie przez sieć

1. `GET /status` zwraca postęp i punkty. `GET /task?kind=base` lub `kind=L5` pobiera dane, nazwę testu i jednorazowy token. Uwierzytelnienie odbywa się w nagłówku `X-API-Key`.
2. Do `solve` trafia wyłącznie `data` oraz budżet czasu. Osobno klient pilnuje 60 sekund na cały cykl i limitu średnio jednego zapytania na sekundę.
3. `POST /result?token=…` przyjmuje wynik pojedynczej instancji. Werdykt `PASS` i przyznane ułamki punktów to dwa różne pola odpowiedzi.
4. `GET /status` potwierdza, co zapisano. Klient nie wysyła do tych endpointów plików repozytorium. Zgłoszenie finałowe wymaga osobnego przekazania kodu, wyników jawnych i pokazu zgodnie z kartą.

Dołączony [oryginalny klient PZPN](../pzpn2026/api/client.py) jest zachowany bez zmian. Aplikacja operatora, testy offline i Docker działają bez obu klientów.
