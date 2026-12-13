# Kolejka · LockedIn

Terminarz ligi piłkarskiej na hackathon PZPN 2026.

**Do oceny algorytmu, jakości kodu i testów wystarczy katalog [solver/](solver/README.md).** Można go skopiować osobno. Zawiera kod, Dockerfile, przykłady, testy, licencję i odpowiedzi na wszystkie 45 jawnych zadań etapu 2.

[Demo](demo/README.md) to oddzielna aplikacja dla operatora ligi i [prezentacja na pokaz](demo/prezentacja/Kolejka-pokaz.pdf). Panel korzysta z solvera. Solver działa samodzielnie.

## Start z katalogu repozytorium

Polecenia wymagają [uv](https://docs.astral.sh/uv/) na Linuksie lub macOS. Pierwsze uruchomienie pobiera Python 3.12 i zależności, jeśli ich brakuje. Klucz API nie jest potrzebny.

| Cel | Jedno polecenie |
|---|---|
| Ułóż terminarz | `./solver/run --input solver/examples/base.json --output solver/out/base.json` |
| Uruchom własne testy K33 | `./solver/run test` |
| Sprawdź dołączone odpowiedzi walidatorem PZPN | `./solver/run verify` |
| Przelicz wszystkie zadania jawne i oceń wyniki | `./solver/run public` |
| Uruchom aplikację K31 | `./demo/run` |

Po uruchomieniu aplikacji otwórz [panel decyzji TV](http://127.0.0.1:8765/classic) albo [widok sezonu i bonus](http://127.0.0.1:8765/).

## Gdzie sprawdzić kryteria jury

- **K32 · 20 pkt** — [uruchomienie i Docker](solver/README.md), [opis CP-SAT i dodanie reguły](solver/docs/ALGORYTM.md), [licencja MIT](solver/LICENSE).
- **K33 · 15 pkt** — [pięć kategorii testów, oczekiwane wyniki i wykrywane błędy](solver/docs/TESTY.md).
- **K31 · 20 pkt** — [scenariusz operatora](demo/README.md) obejmuje zmianę transmisji, raport konfliktu, macierz i eksport CSV.

**Wynik lokalny na pakiecie jawnym** to [45/45 odpowiedzi, 5/5 kwalifikacyjnych, 195/195 pkt](solver/report.json). Testy ukryte i ocena jury są odrębne. [Komunikaty organizatora](https://hackathon-api.laczynaspilka.pl/komunikaty#etap-2) i [pakiet etapu 2 z kartą zadania](https://hackathon-api.laczynaspilka.pl/pzpn2026-pakiet.zip) opisują zasady oceny.
