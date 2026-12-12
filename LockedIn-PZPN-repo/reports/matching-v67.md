# Koszt ważenia skojarzeń w K3 i K4

[matching_marginals](../solver/matching_dp.py#L72) przechodzi przez graf skojarzeń kolejki w obu kierunkach. Do obliczeń w drodze powrotnej potrzebuje ponownie wagi przejścia i sumy wag ścieżek z węzła potomnego. W v67 odkładamy te dwie tablice na czas jednego wywołania. Dzięki temu w drugą stronę czytamy je sekwencyjnie. Nie zmieniamy kolejności dodawania ani mnożenia. Po ostatnim kroku nie musimy też wyznaczać udziałów liści.

## Czas i dokładność

W [20 ligach](matching-v67.csv) z 25 klubami mediana względnego skrócenia czasu funkcji wyniosła 14,0%. Mediana czasu jednego wywołania spadła z 1,20 ms do 1,03 ms. Cały solver poświęca czas również na tworzenie grafu, CP-SAT i walidację. Zysk dla całego programu zależy od liczby wywołań.

Kosztem są dwie tablice float64 o łącznym rozmiarze 16 bajtów na przejście. Przy największym grafie w pomiarze miały łącznie 374 400 bajtów. Wcześniejsza wersja przechowywała jedną sumę na węzeł, więc różnica w zużyciu pamięci jest mniejsza.

Dla każdego ziarna z CSV użyliśmy calendar_union z czterema rozkładami, 90 wymaganiami i 90 zakazami gry u siebie oraz czterema usuniętymi datami. Graf obejmował proponowane pauzy i ograniczenia stadionowe. Na każdym grafie sprawdziliśmy 50 wektorów wag. Generator NumPy default_rng startował z ziarnem ligi. W parzystych iteracjach od zera losowaliśmy wagi ze zbioru {1e-10, 1, 1e10}, a w nieparzystych wykładnik potęgi dziesiątki jednostajnie z przedziału od −10 do 10. W każdym z 1000 porównań wyniki v66 i v67 były identyczne element po elemencie. Dodatkowo sprawdziliśmy, czy w każdej kolejce suma udziałów wszystkich opcji danego klubu, łącznie z pauzą, wynosi 1 z tolerancją 1e-12.

Na ostatnim wektorze każdego grafu mierzyliśmy sześć serii po 50 wywołań, zmieniając losowo kolejność wariantów. CSV podaje medianę czasu całej serii w sekundach.

## Dlaczego zachowujemy kolejność operacji

Alternatywnie można najpierw obliczyć prawdopodobieństwa przejść, po czym dzielić ich sumy przez wagi podgrafów. Mediana oszczędności czasu wyniosła wtedy 15,9%. Maksymalna różnica pojedynczego udziału wyniosła około 1,33e-15, ale każda kolejna iteracja korzysta z poprzednich udziałów. W osobnej próbie na 20 ligach K3 i 20 ligach K4 wariant alternatywny i v66 znalazły po 23 plany. Każdy wariant rozwiązał cztery ligi, których nie rozwiązał drugi. Wpływu zaokrągleń i limitu czasu nie da się rozdzielić na podstawie tych czasów. Do v67 wybraliśmy wariant zachowujący wartości z v66.

## Wpływ na pierwszy plan

[Porównanie 48 nowych lig](matching-v67-plans.csv) mierzy całe wywołanie konstrukcji, łącznie z przydziałem gospodarzy i walidacją. Obie wersje znalazły plany na tych samych wejściach i przy każdym sukcesie uzyskały tę samą liczbę przerw. Puste pole kosztu oznacza brak planu przed końcem próby. Każdy pomiar wykonaliśmy raz, zmieniając kolejność wersji po każdej lidze. Czasy zależą od obciążenia komputera.

| Próba | Plany w każdej wersji | Mediana czasu do sukcesu v66 | Mediana czasu do sukcesu v67 |
|---|---:|---:|---:|
| K4, 25 klubów | 18/24 | 0,557 s | 0,412 s |
| K3, 24 kluby | 20/24 | 1,033 s | 1,005 s |

W K4 użyliśmy calendar_union z czterema rozkładami, 90 wymaganiami i 90 zakazami gry u siebie oraz dwiema dodatkowymi blokadami dat. Dodaliśmy zakazy gry u siebie w terminach pauz planu wzorcowego w pierwszych czterech kolejkach. Funkcja restricted_schedule dostała 6 s. W K3 użyliśmy restricted_k3 z czterema rozkładami, 10 wymaganiami i 10 zakazami oraz siedmioma transmisjami. Funkcja even_schedule dostała termin końcowy za 18,5 s i własny limit 3,5 s. Pomiary nie obejmują dalszych prób w pełnym modelu sezonu.
