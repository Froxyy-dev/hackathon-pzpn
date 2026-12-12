# K3 z wymuszonymi przerwami

Jeżeli drużyna musi grać w domu w dwóch kolejnych terminach, między nimi ma przerwę. Ogólniej, po odjęciu naturalnej naprzemienności domu i wyjazdu każda zmiana fazy pomiędzy kolejnymi znanymi rolami wymusza co najmniej jedną przerwę. Oznaczmy sumę tych zmian dla klubu przez B. Inne ograniczenia mogą wymagać dodatkowych przerw. Na przykład przejście do przeciwnej fazy i powrót dodaje dwie.

W v36 po wyczerpaniu wcześniejszych prób bez rozwiązania solver próbuje ograniczyć liczbę przerw w pierwszej rundzie każdego klubu do `max(3, B+2)`. Ograniczenia działają w kopii modelu. Po niepowodzeniu pozostaje pełne wyszukiwanie. Liczba B zależy od danych wejściowych i nie jest punktem odniesienia używanym do punktacji przez jury.

## Pomiar pojedynczej próby

[Wyniki 40 lig](k3-forced-start.csv) pochodzą z generatora `verify_generalization.generate("K3", 24, seed)` dla ziaren 130000–130039. Porównanie wykonano w czasie projektowania tej zmiany na modelu v35. W obu wariantach po przygotowaniu modelu wyznaczono 1,55 s na utworzenie kopii i wyszukanie pierwszego terminarza. Wykorzystano jeden wątek, wyłączono probing i ograniczono presolve do jednej iteracji. Walidator organizatora policzył przerwy.

| Limit w pierwszej rundzie | Poprawny plan |
|---|---:|
| `max(3, B)` | 30/40 |
| `max(3, B+2)` | 40/40 |

Pusta komórka oznacza brak planu w danej próbie. Wartość `witness_breaks` pochodzi z poprawnej konstrukcji generatora. Nie ma gwarancji, że to minimum. Ten pomiar nie obejmuje pozostałych etapów solvera. W produkcyjnym przebiegu czas próby zależy od pozostałego budżetu.

Do odrębnego testowania całego solvera na nowych ligach z różnym zagęszczeniem narzuconych ról służy polecenie `python verify_forced_roles.py --count 36 --seconds 18.5`.
