# K5 i L5. Kiedy wystarcza koło?

W lidze parzystej bez dodatkowych premii wystarczy znaleźć poprawny wzorzec z minimalną liczbą przerw. Wersja v47 próbuje w tym celu przypisać kluby do pozycji w kole. Ograniczenia transmisji i bezpieczeństwa nadal obowiązują. Jeśli wzorzec nie pasuje, solver przechodzi do pełnego modelu. Próbie przydziela najwyżej 10% budżetu i najwyżej 0,6 s.

## Wyniki

| Seria | Wersja | Minimum osiągnięte | Mediana czasu solve | Suma przerw |
|---|---|---:|---:|---:|
| 16 permutacji przykładu | v46 | 0/16 | 3,006 s | 1546 |
| 16 permutacji przykładu | v47 | 14/16 | 0,188 s | 802 |
| 24 ligi z dodatkowymi regułami | v46 | 12/24 | 2,470 s | 1264 |
| 24 ligi z dodatkowymi regułami | v47 | 12/24 | 2,139 s | 1260 |

[Wyniki poszczególnych prób](league-v47.csv) obejmują wszystkie przypadki. Minimum w tabeli oznacza 14 przerw jesienią lub 42 w sezonie lustrzanym. Przy dodatkowych regułach może być nieosiągalne. Wszystkie plany przeszły walidację. W pierwszej serii v47 poprawiła 14 wyników, pogorszyła jeden i raz zremisowała. W drugiej poprawiła trzy i pogorszyła trzy. Obciążenie procesora miało wpływ na wynik. Czasy obejmują pełne wywołanie funkcji solve, bez startu interpretera.

## Odtworzenie danych

- Seria league to jeden przykład `examples/league16.json` z limitem 3 s. Dla ziarna 0 zachowaliśmy kolejność klubów. Dla ziaren 1–15 zastosowaliśmy `Random(seed).shuffle(data["teams"])`. Permutacje mierzą wrażliwość na kolejność wejścia.
- Seria mixed używa `stress.mixed_instance("K3", seed, 16)` dla ziaren 220000–220023. Ustawiliśmy `scored=["L5"]`, aby sprawdzić minimalizację przerw także z regułami spoza typowej ligi. Limit wynosił 4 s. Generator dostarczył oddzielny poprawny plan. Solver otrzymał tylko wejście.
