# Pierwszy terminarz K3

Wersja v34 dzieli kolejki pierwszej rundy na sąsiednie pary. W każdej parze klub gra raz u siebie i raz na wyjeździe. Pojedyncza kolejka może przypaść na początku lub na końcu rundy. Model CP-SAT ustala jednocześnie rywali, kolejki i role. Wszystkie ograniczenia twarde obowiązują również w tej próbie.

Każdy klub dostaje limit jednej przerwy jesienią. Dodatkową przerwę dopuszczamy dla jednej czwartej klubów o najmniejszej liczbie wymuszonych zmian ról względem naprzemiennej gry. W v35 po nieudanej próbie przy odpowiednim zapasie czasu dopuszczamy ją dla połowy klubów. Ograniczenia tych prób obowiązują tylko w kopii modelu. Jeśli zawiodą, solver może nadal szukać w pełnym modelu.

Dla 24 klubów pierwsza próba dopuszcza do 30 przerw w jednej rundzie. W lustrze klub z 0, 1 lub 2 przerwami jesienią kończy z odpowiednio 0, 3 lub 4 przerwami. Jedna przerwa zmienia fazę naprzemienności, więc ostatnia rola jesienią pokrywa się z pierwszą rolą rewanżu. Daje to najwyżej 78 przerw w dwóch rundach. W drugiej próbie te granice wynoszą odpowiednio 36 i 84. Po przejściu do pełnego modelu nie ma takich gwarancji.

## Cały solver na 24 ligach

[k3-paired-start.csv](k3-paired-start.csv) zawiera po jednym pomiarze v32 i v34 dla każdego z tych samych wejść. Budżet wywołania funkcji `solve` wynosił 18,5 s. Zmiany w v33 dotyczyły K23. W obu seriach działały równolegle inne procesy, więc czasy i wyniki mogą się zmieniać.

| Miara | v32 | v34 |
|---|---:|---:|
| Poprawne wyniki | 24 | 24 |
| Mediana czasu do pierwszego zapisu | 2,18 s | 0,95 s |
| Suma przerw przy pierwszym zapisie | 2998 | 1414 |
| Suma przerw na końcu | 1738 | 1190 |
| Osiągnięte minima na końcu | 14 | 13 |

Końcowy wynik poprawił się na 9 wejściach, pogorszył na 2 i pozostał taki sam na 13. Suma przerw nie jest punktacją jury. Seria obejmuje ligi z osiągalnym minimum 22 lub 66 oraz od 24 do 96 transmisji. Ta rodzina służyła do dostrojenia modelu. Do powtórki na odpowiedniej wersji solvera służy poniższa komenda.

```sh
python verify_optimal_roles.py --start 118000 --count 24 --seconds 18.5
```

## Dwie próby v35 na nowych wejściach

[k3-paired-v35.csv](k3-paired-v35.csv) mierzy wyłącznie metodę `Quality.paired_start`. Czas nie obejmuje tworzenia obiektu Season ani dalszej optymalizacji. Generator używa ról z metody kołowej, a skojarzenia dobiera osobny model. Połowa lig ma odwróconą kolejność całego sezonu. W lidze z N klubami wybrano łącznie N lub 2N transmisji. Walidator sprawdza poprawność planu odniesienia i wyniku.

| Kluby | Poprawne plany | Mediana czasu | Średnia liczba przerw ponad minimum |
|---|---:|---:|---:|
| 16 | 40/40 | 0,17 s | 5,05 |
| 20 | 40/40 | 0,39 s | 6,05 |
| 24 | 40/40 | 0,84 s | 7,10 |

119 planów znaleziono w pierwszej próbie. W jednym przypadku pomogło rozszerzenie limitu. Te pomiary dotyczą lig o strukturze zgodnej z założeniami modelu. Nie określają skuteczności dla dowolnych ograniczeń ani testów ukrytych.

```sh
python verify_paired_start.py --start 128000 --count 60 --reverse
python verify_paired_start.py --start 129000 --count 60
```
