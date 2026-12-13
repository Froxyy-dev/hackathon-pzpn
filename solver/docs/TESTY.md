# K33 · testy własne

W katalogu solvera wykonaj `./run test`. Po instalacji zależności działa również `python -m unittest discover -s tests -v`. Testy własne nie potrzebują API, pakietu PZPN, odpowiedzi z `results/` ani demo.

Program wypisuje nazwy testów i kończy się kodem różnym od zera przy błędzie. Pełny przebieg obejmuje **147 metod testowych**, w tym 60 osobnych wywołań programu w jednym teście generatywnym. Aby uruchomić tylko pięć testów plikowych, użyj `./run test -p test_cli.py`.

| Kategoria po 3 pkt | Powtórzenie | Co sprawdzamy | Przykład wykrywanego błędu |
|---|---|---|---|
| Reguły | `./run test -k mirror_preserves_order` | [Rewanż](../tests/test_rules.py) wypada dokładnie rundę później i odwraca role. | Para powtarza się z tym samym gospodarzem. |
| Integracja | `./run test -k conflict_file` | [Proces CLI](../tests/test_cli.py) odczytuje JSON i zapisuje konflikt TV1–TV4 bez B1. | Solver zwraca wszystkie ID, w tym niezależną parę bezpieczeństwa, albo nie tworzy pliku. |
| Granice i sprzeczności | `./run test -k zero_seconds` | Przy zerowym czasie wcześniejsza odpowiedź w pliku ustępuje `UNKNOWN`. [Test konfliktu](../tests/test_rules.py) usuwa też po jednej transmisji i sprawdza odzyskanie wykonalności. | Po wyczerpaniu czasu zostaje stary dowód sprzeczności. |
| Generowanie i własności | `./run test -k moving_a_single` | Ziarno 2026 daje 30 lig o znanym rozwiązaniu. Przeniesienie jednej transmisji w każdej z nich daje 30 sprzeczności. | Program odrzuca poprawną ligę albo wpisuje tę samą parę dwa razy w jednej rundzie. |
| Wydajność | `./run test -k k3_time_and_quality` | Ziarno 45, 24 drużyny, rewanże. Osobny proces ma 10 s na start, obliczenia i zapis. Oczekujemy dokładnie 66 przerw. | Regresja wydłuża obliczenia albo pozwala zdążyć kosztem gorszego planu. |

## Skąd znamy oczekiwaną odpowiedź

[Generator](../tests/test_cli.py) najpierw tworzy terminarz metodą kołową i sprawdza go w [check.py](../check.py). Do solvera trafiają wyłącznie warunki. W jednej kolejce przypinamy wszystkie mecze. Po przesunięciu jednej transmisji zostają tam dwa wolne kluby, które muszą zagrać ze sobą. Ta sama para jest już wymagana w innej kolejce tej rundy. Dlatego drugi przypadek ma dowód sprzeczności niezależny od badanego solvera. Test obejmuje oba warianty liczby rund oraz ligi 8, 10, 12, 14 i 16 klubów.

Dla K3 w rundzie z 24 drużynami najwyżej dwa kluby mogą grać stale naprzemiennie. Każdy z pozostałych 22 potrzebuje przynajmniej jednej przerwy. W lustrze taka przerwa kosztuje co najmniej trzy w całym sezonie. Stąd dolna granica 66. Limit 10 s jest progiem regresji dla tego konkretnego przykładu. Oficjalny limit K3 wynosi 20 s.

## Walidacja zewnętrzna

`./run verify` sprawdza [zapisane wyniki](../results/) walidatorem organizatora. `./run public` dodatkowo przelicza cały zestaw. W [raporcie](../report.json) znajdziesz status, ostrzeżenia, koszt i punkty według warunków. Własne testy nie odczytują tego raportu. Przy powtórzeniu liczba przerw lub zmian może zależeć od obciążenia procesora i kolejności danych.
