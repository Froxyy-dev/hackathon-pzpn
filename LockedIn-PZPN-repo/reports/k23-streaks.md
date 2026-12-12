# K23 i wpływ rozegranych meczów na nowe terminy

Przed wyborem kolejek do naprawy v41 wyklucza pary, dla których żadna drużyna nie może być gospodarzem albo żadna nie może być gościem. Jeśli taki mecz był w poprzednim terminarzu, dołączamy jego kolejkę do rozpatrywanych dat nawet wtedy, gdy nie zmieniły się w niej transmisje.

Przykładowo A rozegrał już trzy mecze u siebie, maksymalna seria wynosi trzy, a stadion B jest zamknięty w czwartej kolejce. Samo odwrócenie gospodarza w meczu A z B nie wystarczy. Trzeba zmienić pary. W oknie czterech kolejek mogą też być ustalone dwie role przed luką i jedna po niej.

Dla każdego klubu sprawdzamy okna dłuższe o jeden od limitu serii. Jeśli wszystkie miejsca poza jednym wymuszają tę samą rolę, to w brakującym miejscu klub nie może pełnić tej roli. Pauza jest wciąż możliwa. W nieparzystej lidze zamknięcie stadionu samo w sobie nie wymusza wyjazdu, dopóki klub może pauzować. Gdy już pauzował w rozegranej części rundy, musi zagrać na wyjeździe.

## Sprawdzenie

Dla 360 lig sprawdziliśmy, czy niezależnie wygenerowane poprawne terminarze nadal spełniają ograniczenia po dodaniu wykluczeń. Serie obejmują 16 i 25 klubów oraz dwa generatory. Nie usunięto żadnej roli ani terminu ze znanych rozwiązań.

```bash
python verify_excluded_roles.py
python verify_excluded_roles.py --start 169000 --count 240
```

[Pomiar siedmiu wybranych trudnych przypadków](k23-streaks.csv) obejmuje funkcję solvera z budżetem 4 s bez startu interpretera. W obu wersjach wszystkie terminarze przeszły walidację. Suma liczb zmian w pierwszych zapisach spadła z 1098 do 738, a po poprawkach z 795 do 733. Przypadki wybrano z wcześniejszych serii ze względu na problemy z pierwszym planem. Nie jest to prognoza dla losowej ligi.

W oddzielnej serii 67 lig po 25 klubów (ziarna 164000–164099 z pominięciem wielokrotności trzech) pojedyncza próba przydziału terminów z budżetem 1,05 s i późniejszego przydziału gospodarzy z budżetem 0,15 s dała poprawny terminarz 64 razy dla v40 i 66 razy dla v41. To tylko pierwszy etap naprawy.
