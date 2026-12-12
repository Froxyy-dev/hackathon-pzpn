# Ligi parzyste z krótkimi listami dat

Badamy czas do poprawnego terminarza, gdy nie ma punktacji za przerwy. W każdej lidze występuje 16 drużyn, jedna lub dwie rundy i 120 reguł zakazujących terminów konkretnych par. Generator buduje kilka niezależnych rozkładów i dla każdej pary zachowuje daty z tych rozkładów. Przed uruchomieniem solvera sprawdza poprawny plan oficjalnym walidatorem. Do programu trafiają wyłącznie warunki.

## Dwa wybrane przypadki

| Ziarno | Mecze | solver-v1 z limitem 60 s | solver-v63 z domyślnym limitem 55 s |
|---|---:|---|---|
| 326010 | 120 | UNKNOWN w dwóch próbach | PASS po 2,94 s |
| 326007 | 240 | UNKNOWN | PASS po 16,14 s |

Czas obejmuje start procesu. Porównujemy pierwszy zapisany w Git solver z kompletem 195 punktów i wersję z [osobnym modelem terminów](../solver/even_dates.py). Wszystkie wyniki PASS przeszły walidator bez ostrzeżeń. Nie używaliśmy plików z rozwiązaniami do wyszukiwania. Brak planu w limicie nie jest dowodem sprzeczności.

Przypadki wybraliśmy po wyszukaniu trudnych lig. Wynik może zależeć od kolejności drużyn. Dla 326010 po zmianie nazw i identyfikatorów oraz przetasowaniu reguł, ale bez zmiany kolejności klubów, solver znalazł plan w 1,81 s wewnątrz procesu. Po dodatkowym przetasowaniu drużyn dwie z pięciu prób zakończyły się bez wyniku w 55 s. W pozostałych pierwszy zapis nastąpił po 41,91, 17,27 i 12,92 s. Nowa metoda ma też słabsze przypadki. Dla ziarna 326011 v63 zwróciła UNKNOWN po 55 s.

### Powtórzenie pomiaru

W poniższych poleceniach można zastąpić 326010 drugim ziarnem. Pierwsze zapisuje sam plik wejściowy i przeprowadza lokalną próbę. Drugie uruchamia solver jako oddzielny proces. Żadne z nich nie komunikuje się z API.

```bash
python verify_restricted_dates.py --teams 16 --start 326010 --count 1 --calendars 5 --seconds 55 --save-input out/league16.json
python solver.py --input out/league16.json --output out/league16-answer.json
```

## Porównanie na osobnych ligach

W [serii 24 testów](even-v63.csv) użyliśmy ziaren 328000–328023. Liczbę rozkładów wybierało wyrażenie `4 + (seed // 2) % 2`. Limit na wywołanie `solve` wynosił 5 s. Zmierzyliśmy czas do pierwszego zapisu i sprawdziliśmy też odpowiedź końcową.

| Liczba rozkładów | v62 | v63 | Mediana v62 | Mediana v63 |
|---|---:|---:|---:|---:|
| 4 | 12/12 | 12/12 | 0,46 s | 0,15 s |
| 5 | 0/12 | 0/12 | brak wyników | brak wyników |

Obciążenie komputera mogło się różnić. W krótkiej próbie zysk dotyczył czasu dla czterech rozkładów. Dla pięciu rozkładów nie znaleźliśmy planu w żadnej z tych 12 lig w limicie 5 s.
