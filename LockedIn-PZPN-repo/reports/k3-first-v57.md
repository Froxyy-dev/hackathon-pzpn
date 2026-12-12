# Pierwszy zapis K3 przy różnej liczbie transmisji

[Generator](../verify_optimal_roles.py) losuje terminarz o znanym minimum przerw, a następnie przekazuje solverowi tylko ograniczenia. Opcja `--first-only` zatrzymuje obliczenia przy pierwszym zapisie i sprawdza jego koszt zewnętrznym walidatorem. Budżet pozostaje taki sam jak w pełnym uruchomieniu, więc solver wybiera te same strategie startowe. Opcja `--sweep` zmienia liczbę transmisji od 24 do 49 co pięć oraz odwraca kierunek sezonu co cztery ligi.

```bash
python verify_optimal_roles.py --start 273000 --count 36 --size 24 --seconds 18.5 --sweep --first-only
```

Po pominięciu `--first-only` pomiar obejmuje także poprawki. Z opcją `--feed` przypadki powyżej minimum i nieudane próby trafiają do kolejki rankingu. Samo przekroczenie minimum przez pierwszy plan nie świadczy o błędzie poprawności ani o wyniku końcowym.

## Czy wydłużyć szukanie minimum?

[Porównanie](k3-first-v57.csv) dotyczy wersji v56 przed podziałem metod Quality. Wariant podstawowy wydłuża próbę minimum dla co najmniej 36 różnych par objętych transmisjami. Wariant eksperymentalny obniża ten próg do 24. W obu wersjach wydłużenie oznacza przejście z 1,45 s do jednej czwartej pozostałego czasu, maksymalnie 4,5 s. Każda wersja otrzymała 18,5 s na całe zadanie. Kolejność uruchamiania zmienialiśmy co ligę.

| Liczba transmisji | Ligi | Pierwsze plany z minimum, standard / eksperyment | Suma przerw ponad minimum | Suma czasów do pierwszego zapisu |
|---|---:|---:|---:|---:|
| 24, 29, 34 | 18 | 0 / 2 | 124 / 110 | 49,1 / 88,5 s |
| 39, 44, 49 | 18 | 12 / 13 | 48 / 40 | 57,9 / 55,9 s |

W drugiej grupie obie strategie stosują te same limity. Różnica jednego sukcesu pokazuje wpływ obciążenia maszyny na próby ograniczone czasowo. W pierwszej grupie wydłużenie próby dało dwa dodatkowe optymalne plany, ale zwiększyło średni czas do zapisu o 2,19 s. Pozostawiliśmy wcześniejszy próg i sprawdzamy, czy można zmniejszyć liczbę przerw w kolejnej próbie.
