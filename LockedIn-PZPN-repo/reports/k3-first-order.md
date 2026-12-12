# Pierwszy terminarz i poprawki w v44

Porównaliśmy v43 z nową kolejnością decyzji w [Quality.bounded_start](../solver/quality.py#L403). Pełny opis zachowania znajdziesz w [przewodniku po solverze](../solver/README.md). [Wyniki poszczególnych prób](k3-first-order.csv) obejmują także pogorszenia.

| Pomiar | Ligi | Przerwy v43 | Przerwy v44 | Lepiej / remis / gorzej w v44 |
|---|---:|---:|---:|---:|
| Pierwszy plan, limit 18,5 s | 60 | 6952 | 6892 | 15 / 42 / 3 |
| Pierwszy plan, limit 8 s | 12 | 1252 | 1196 | 5 / 6 / 1 |
| Końcowy plan, te same 8 s | 12 | 1200 | 1156 | 5 / 5 / 2 |

Obie wersje znalazły poprawny terminarz w każdej próbie. W większej serii mediana czasu do pierwszego zapisu wzrosła z 0,664 do 0,709 s. Dla ziarna 191056 pierwszy plan pogorszył się z 56 do 84 przerw. W mniejszej serii poprawianie w v44 usunęło jeszcze 40 przerw. Czasy zależą od obciążenia maszyny, a limit czasu wpływa na wybrany wynik. Nie mamy dowodu optymalności ani prognozy punktów ukrytych.

## Jak odtworzyć wejścia

Ziarna 191000–191059 dotyczą pierwszego zapisu, 192000–192011 pełnego przebiegu. Liczba klubów to `(16, 20, 24)[(seed // 2) % 3]`. Dla ziaren podzielnych przez 5 użyliśmy `verify_generalization.generate("K3", n, seed)`. W pozostałych przypadkach wywołaliśmy `verify_forced_roles.forced_roles(n, seed, 1 + (seed // 2) % 4)`. Do solvera trafiało wyłącznie wejście. Konstrukcja generatora służy do sprawdzania wykonalności.

Wersje uruchamialiśmy naprzemiennie. W pierwszej serii przerywaliśmy po walidacji pierwszego zapisu przez `verify_generalization.measure`. W drugiej użyliśmy `verify_repair_starts.trial`. Pomiar K3 wykonaliśmy przed dodaniem niezależnej zmiany dla K4. Obie wersje używają tej samej funkcji oceny.

## Osobny test K4

Generator `verify_restricted_dates.restricted_dates(17, seed, 4)` pozostawia cztery dostępne kolejki na każdą parę. W serii 184000–184063 obie wersje rozwiązały 63 z 64 lig przy limicie 12 s. V44 odzyskała 184052, ale straciła 184057. Nowa seria 193000–193095 dała 96/96 w v44. Dla 178018 nadal zabrakło czasu w pełnym przebiegu. Wszystkie te ligi mają znane rozwiązanie, więc brak wyniku oznacza problem wyszukiwania.

Dla 25 klubów ta sama procedura z ziarnami 194000–194095 dała 96/96 w v44. W osobnych uruchomieniach CLI z pełnym limitem 184057 raz nie zwrócił planu i raz przeszedł w 12,05 s. Druga próba używała innej kolejności kluczy JSON, aby ominąć pamięć wyników. Oprócz 178018 także 158022 pozostał bez rozwiązania w teście CLI. Przypadki 170055 i 170007 przeszły odpowiednio w 13,65 i 10,37 s.
