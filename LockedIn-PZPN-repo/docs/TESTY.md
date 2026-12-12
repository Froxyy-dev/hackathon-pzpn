# Co zostało sprawdzone

## Bieżące rozwiązanie

Wersja v59 uzyskała **45/45 poprawnych odpowiedzi i 195/195 punktów** w lokalnej ocenie jawnego pakietu etapu 2. Wynik dotyczy testów automatycznych. Testy ukryte i ocena jury pozostają osobne. [Historia wersji](../reports/versions.csv) zawiera skróty SHA-256 i wyniki pełnych przebiegów. Do v42 skrót obejmował plik `solver.py`. Od v43 funkcja `rank_cases.sources(False)` liczy go z nazw i treści programu startowego, walidatora `check.py` i wszystkich modułów pakietu.

| Co sprawdzić | Jak odtworzyć |
|---|---|
| Reguły ligi, ścieżki wyszukiwania i obsługę plików | `python -m unittest -q` |
| Pełny przebieg na jawnych danych | `python batch.py pzpn2026/tests out/public`, potem `python score_public.py pzpn2026 out/public` |
| Pierwszy zapis K3 przy narzuconych rolach | `python verify_forced_roles.py --count 12 --seconds 8` |
| K4 z małą liczbą możliwych terminów | `python verify_restricted_dates.py --teams 17 --width 4 --start 162000 --count 40 --seconds 4` |
| K4 z datami z kilku pełnych rozkładów | `python verify_restricted_dates.py --teams 17 --calendars 4 --start 294004 --count 2 --seconds 8` |
| Czy wykluczenia w naprawie K23 zachowują znany poprawny terminarz | `python verify_excluded_roles.py` |

Do odtworzenia testów potrzebne są zależności projektu i lokalny pakiet organizatora z walidatorem. Instrukcja jest w [README](../README.md). Czas uruchomienia interpretera wliczamy do pomiarów programu w `batch.py`. Generatory powyżej mierzą wywołanie funkcji solvera lub sprawdzają reguły bez wyszukiwania.

W trybie `--calendars 4` generator losuje cztery rozkłady par. Dopuszcza dla każdej pary sumę zbiorów jej terminów, więc powtórzenia mogą pozostawić mniej niż cztery daty. W jednej kolejce każdy klub ma co najwyżej czterech potencjalnych rywali. To odróżnia ten test od niezależnego losowania czterech terminów na parę przez `--width 4`. Pierwszy rozkład z dobranymi gospodarzami przechodzi sprawdzenie walidatorem. Solver otrzymuje wyłącznie warunki. Brak planu w limicie oznacza nieudaną próbę, którą skrypt sygnalizuje kodem wyjścia 1. Opcja `--feed` dodaje takie przypadki i wolne przebiegi do lokalnej kolejki rankingu.

### K4 z datami z kilku rozkładów

[Porównanie v58 i v59](../reports/k4-v59.md) pokazuje skuteczność wyboru pauz. Aby dodatkowo zabronić jednej alternatywnej daty dla każdej z czterech wylosowanych par, użyj `python verify_restricted_dates.py --teams 17 --calendars 4 --drop 4 --start 303020 --count 2 --seconds 10`. Bez `--drop` dostaniesz te same rozkłady i role przed nałożeniem dodatkowych zakazów.

[Wyniki v58](../reports/k4-calendars-v58.csv) pokazują, ile lig otrzymało poprawny plan w ciągu 8 s. Dla każdej liczby klubów i rozkładów wygenerowano osiem lig bez dodatkowych nakazów i zakazów gry u siebie. Ziarna 294000–294047 obejmują jedną i dwie rundy. Kolumna `first_s` zawiera czas do pierwszego planu lub `miss`, gdy nie uzyskaliśmy poprawnego wyniku.

| Kluby | 3 rozkłady | 4 rozkłady | 5 rozkładów |
|---|---:|---:|---:|
| 17 | 8/8 | 0/8 | 1/8 |
| 25 | 8/8 | 0/8 | 0/8 |

Wydłużenie czasu do 18,5 s dla ziaren 294004–294007 nie wystarczyło do znalezienia planu. W osobnej serii 24 lig z 9 klubami, 4 rozkładami i pięcioma ograniczeniami każdego typu dla stadionów wszystkie plany przeszły walidację w limicie 3 s. To celowo skonstruowane próby obciążeniowe. Nie służą do szacowania wyniku na ukrytym zestawie.

Przy podziale funkcji `solve` w v42 porównaliśmy zapis modeli CP-SAT z v41 przed i po `Quality.prepare`. Dla 45 jawnych wejść oraz po 12 syntetycznych z K3, K4 i K23 modele klasy `Season` były identyczne. Ten test sprawdza model bazowy i przygotowanie do optymalizacji. Kolejność uruchamiania prób i obsługę limitów sprawdzamy osobno w [testach solvera](../test_solver.py).

### Czas do pierwszego zapisu

[Pomiar v43](../reports/timing-v43.csv) obejmuje funkcję `solve` bez startu interpretera. `first_s` mierzy czas do przekazania pierwszego poprawnego rozwiązania, a `total_s` czas całej funkcji. Różnica obejmuje dalsze szukanie oraz próby dowiedzenia optymalności. W K3, K5 i L5 koszt oznacza przerwy, w K23 liczbę zmienionych meczów. W K4 podajemy liczbę przerw informacyjnie. `validate_ms` to mediana 25 wywołań `check.validate` na gotowym planie, już po zakończeniu solvera. Obciążenie procesora wpływa na wyniki.

```bash
python profile_solver.py pzpn2026/tests/K3/*.input.json pzpn2026/tests/K4/*.input.json pzpn2026/tests/K23/*.input.json pzpn2026/tests/K5/*.input.json pzpn2026/tests/L5/*.input.json
```

Po podziale pliku na moduły porównaliśmy drzewa składniowe wszystkich 51 przeniesionych funkcji i klas z v42. Definicje pozostały identyczne. Dodatkowo sprawdziliśmy 85 testów jednostkowych, 150 małych lig przez pełny przegląd i 60 uruchomień w świeżym katalogu przez `python verify_fresh.py --seed 177000`.

### Co pozostaje trudne

W K4 istnieją wykonalne ligi z wąskimi listami terminów, dla których solver może nie znaleźć planu w 20 s. Przykładem jest liga 17 klubów z generatora `verify_restricted_dates.py` dla ziarna 158022 i szerokości 4. W K3 i K23 poprawny plan może przekroczyć cel jakościowy. [Raport K3](../reports/k3-windows.md), [raport K4](../reports/k4-dates.md) i [raport K23](../reports/k23-streaks.md) rozdzielają pomiary pierwszego zapisu, jakości i wykonalności.

## Archiwum pomiarów etapu 1

[Pełny log z przygotowania repo](../reports/verification.txt) pochodzi z `python verify.py --full` w czystym środowisku Python 3.12 po instalacji z `requirements.txt`. Dla nowej serii z tego logu można ustawić `python verify_fresh.py --seed 14598144062669788043`.

| Kontrola | Wynik | Interpretacja |
|---|---:|---|
| [Testy jednostkowe](../test_solver.py) | 18/18 | M.in. gospodarz, pauzy, rewanże, limit czasu, K16, granice liczby przerw |
| [Pełny przegląd dla 4 drużyn](../verify_small.py) | 150/150 | 36 wykonalnych i 114 sprzecznych. Porównano z 384 możliwymi terminarzami dla danego wariantu rund oraz sprawdzono redukcję konfliktów. |
| [Nowe dane](../verify_fresh.py) | 60/60 | 30 par przypadków o 8, 10, 12, 14 i 16 drużynach, z jedną rundą albo lustrem |
| [Oficjalne testy jawne](../pzpn2026/tests/) | 39/39 | Niezmieniony walidator organizatora i lokalne sumowanie punktów według karty |
| [Zmiana nazw i kolejności](../shuffle_tests.py) | 195/195 | Pięć powtórzeń 39 testów. Zachowują strukturę kombinatoryczną. |
| [API treningowe](../reports/LockedIn-API.json) | 73/73 | Odrębny zapis z serwera z 11 grudnia, 155/155. Wywołanie `verify.py` nie łączy się z API. |

## Dlaczego wynik nie zależy od wzorców jury

1. `solver/cli.py` odczytuje plik przekazany jako `--input`. `check.py` korzysta z danych oraz znalezionego terminarza. Zawartość obrazu wykonawczego kontrolują [Dockerfile](../Dockerfile) i [.dockerignore](../.dockerignore).
2. `batch.py` wybiera wyłącznie `*.input.json` w katalogu testów PZPN. Każdy proces dostaje jeden plik z danymi. Dopiero `score_public.py` czyta `*.expected.json` i używa walidatora do oceny gotowych wyników. W teście permutacji odpowiedź wzorcowa również trafia do walidatora po wywołaniu solvera.
3. `verify_fresh.py` generuje terminarz metodą kołową. Ustala transmisje jednej pełnej kolejki. W drugim przypadku przesuwa dokładnie jedną transmisję na inny termin tej samej rundy. Dwie pozostałe drużyny nadal muszą grać ze sobą w pierwotnej kolejce, co dowodzi sprzeczności. Każde wywołanie startuje w świeżym katalogu z pakietem `solver/`, `solver.py`, `check.py` i pojedynczym wejściem. To test tej konkretnej rodziny konfliktów.
4. W API nazwa testu służy do jego pobrania. Solver dostaje dane problemu i limit czasu. Raport ma `attempts=1` dla każdego przypadku. Część żądań sieciowych wymagała ponowienia z powodu ograniczenia częstotliwości. Serwer zarejestrował po jednej ocenionej odpowiedzi.

## Wyniki optymalizacji dla jawnych instancji

| Przypadek | Pierwszy wynik jury | Cel jury | Osiągnięte przerwy |
|---|---:|---:|---:|
| base_01 | 18 | 6 | 6 |
| base_02 | 22 | 8 | 8 |
| K5_01 | 20 | 6 | 6 |
| K5_02 | 18 | 6 | 6 |
| L5_01 | 84 | 14 | 14 |
| L5_02 | 92 | 16 | 16 |

W oddzielnych próbach API L5 otrzymaliśmy kolejno 14, 16, 14 i 16 przerw. Każdy z wyników spełnił cel jury. Plik statusowy API przechowuje oceny i czas zaliczenia, bez danych prywatnych instancji i liczby przerw. Te liczby zanotowaliśmy z odpowiedzi na wysyłkę. Dla testów bez K5 lub L5 liczba przerw jest raportowana, lecz nie jest samodzielnym celem optymalizacji.

## Jak czytać raporty

- [Wyniki według testu](../reports/summary.txt), [kompletna ocena](../reports/report.json) i [wyniki z permutacjami](../reports/PZPN-wyniki.txt) odpowiadają dołączonym 39 odpowiedziom.
- [Pomiary czasów](../reports/timings.txt) obejmują import Pythona w osobnym procesie z dwoma dozwolonymi CPU i limitem przestrzeni adresowej 1 GiB. Najdłuższy pomiar z tej próby wyniósł 0,816 s dla L1_02. Inny sprzęt i inne przypadki mogą dać inne czasy.
- [Ponowne sprawdzenie](../reports/verification.txt) obejmuje świeży rozruch i ponowne rozwiązanie testów. Ścieżki pod `out/` w logu opisują katalog roboczy danej próby. Każdy nowy przebieg tworzy osobny katalog.
- Heurystyki i podział czasu rozwijano na testach jawnych. Testy ukryte, finałowy obraz uruchomiony u jury i punktacja pokazu pozostają niewiadomymi.

[Powrót do instrukcji](../README.md)

## Test obciążeniowy dla K3, K4 i K23

Uruchom w katalogu projektu. Wskaż nową nazwę pliku dla każdej serii.

```bash
python stress.py --seed 42 --count 6 --seconds 5 --output out/stress-42.jsonl
```

Każde ziarno generuje trzy ligi. Generator tworzy poprawny terminarz, sprawdza go niezależnie i przekazuje solverowi tylko wymagania zadania. W K23 przekazuje również poprzedni sezon. Test wykrywa zgłoszenie sprzeczności albo brak odpowiedzi dla znanego rozwiązania. Sprawdza też poprawność meczów i mierzy czas do pierwszej odpowiedzi wewnątrz procesu. Pominięcie opcji `--seconds` uruchamia serię z budżetem solvera dla danego zadania.

[Porównanie serii pięciosekundowych](../reports/stress.csv) obejmuje ziarna 42–47. W K3 koszt oznacza przerwy, w K23 zmienione spotkania. W K4 przerwy są informacyjne, liczy się poprawność. Kolumna `witness_cost` opisuje przykład wykonalny, którego koszt można czasem poprawić. Czasy zależą od obciążenia procesora. Ziarna 42, 43, 46 i 47 zawierają próbę zamiany kolejek w K3. Te przypadki nadal wymagają pracy nad jakością wyniku.

### Duże ligi z nakładającymi się ograniczeniami

```bash
python stress.py --mixed --seed 94 --count 6 --seconds 5 --output out/mixed-94.jsonl
```

Wariant mieszany dodaje grupy bezpieczeństwa, obowiązkowych gospodarzy, zakazane terminy par i odstępy. Każdy warunek pochodzi z poprawnego sezonu. Każdy zwrócony terminarz przechodzi niezależne sprawdzenie w `check.py`.

[Porównanie pierwszych rozwiązań K3](../reports/k3-start.csv) obejmuje osiem lig z zamianą kolejek z podstawowego generatora. Kolumny initial i final podają sumę przerw w pierwszym i ostatnim opublikowanym wyniku w budżecie 5 s. Każda seria miała dostęp do dwóch rdzeni. Obciążenie maszyny podczas serii było różne, dlatego czas oznacza pojedynczy pomiar. Wynik wzorcowy generatora jest osiągalny i może być gorszy od optimum.

### K23 z trzema kolejkami

```bash
python stress.py --repair-cycle --seed 1000 --count 12 --seconds 4 --output out/repair-cycle.jsonl
```

Dwie transmisje wymagają przesunięć w trzech kolejkach. Generator wyznacza wykonalny wariant przez cykliczną zamianę tych kolejek. Stare transmisje losuje z meczów poza tym cyklem. Każdy wariant generatora sprawdza poprawność danych i terminarza wzorcowego walidatorem PZPN przed uruchomieniem solvera. Taką samą kontrolę przechodzi zwrócony terminarz. Wcześniejsza wersja generatora mogła przydzielić starej transmisji datę z naprawionego sezonu. Wiersze K23 w raporcie stress.csv pochodzą z powtórnego pomiaru na poprawionych danych.

[Porównanie K23](../reports/k23-cycle.csv) podaje liczbę zmienionych meczów w 4 sekundy. Wariant rozszerzony po odblokowaniu dodatkowej kolejki sprawdza też, czy można poprawić wynik, dopuszczając zmiany spotkań wskazanych drużyn w całym pozostałym sezonie. Pomiary obejmują pojedynczy przebieg. Kolejne uruchomienia mogą dać inne wyniki w tym samym czasie.

[Porównanie pierwszego i końcowego wyniku K23](../reports/k23-first.csv) obejmuje ziarna 42–47 z generatora podstawowego i 200–207 z wariantu mieszanego. Obie wersje miały 4 s na instancję. Czas pierwszego wyniku liczymy od wejścia do solvera. Koszt oznacza liczbę par, którym zmieniono termin lub gospodarza. W kolumnach first suma spadła z 353 do 283, a w kolumnach final z 219 do 206. Mediana czasu do pierwszego wyniku wzrosła z 0,275 do 0,393 s. Seria mieszana obejmuje też jeden przypadek z gorszym wynikiem końcowym. Program `stress.py` zapisuje koszt pierwszej i końcowej odpowiedzi i wykrywa utratę lepszego wyniku w K3 i K23.

### K23 z odstępami i zakazami

[Porównanie wyboru terminów](../reports/k23-limits.csv) obejmuje ziarna 200–207 i 280–287 w wariancie mieszanym z limitem 3 s. Przed zmianą wybór trzeciej kolejki uwzględniał tylko transmisje i dostępność drużyn. Dodatkowe filtry obejmują zakazy par, odstępy, wymuszone pauzy przy obowiązku gry u siebie i kolizje ról. W tej serii suma zmian w pierwszych odpowiedziach spadła z 415 do 328, a w końcowych z 298 do 286. Obydwie wersje sprawdzono na tych samych wejściach. Czas zależy od obciążenia procesora.

### K23 przy zachowanym terminie transmisji

`python verify_closures.py` sprawdza kolejno każdy przyszły mecz w dwóch syntetycznych ligach po 6. kolejce. W każdej próbie gospodarz traci dostęp do stadionu, a TV wymaga tego samego meczu w tym samym terminie u drugiego klubu. Dla 16 klubów 56 prób wymaga jednej zmiany, a 16 wymaga dwóch. Dla 25 klubów 228 prób wymaga jednej. Wszystkie 300 wyników przechodzi walidator PZPN i check.py. Test celowo wymaga odpowiedzi z repair_hosts bez pomocy pełnego modelu.

Przy jednej wymuszonej zmianie jedyny kandydat o koszcie 1 to odwrócenie gospodarza. Jeśli jest niepoprawny, odwrócenie jeszcze jednej pary, które przejdzie walidację, daje optimum. Gdy wyszukiwanie lokalne zawiedzie, solver przechodzi do CP-SAT. Test obejmuje dwa konkretne terminarze kołowe.

### K3 z krótkim budżetem

Dla trudnych lig 24-zespołowych uruchom w katalogu repozytorium z nowymi nazwami wyjściowymi

```bash
python stress.py --mixed --size 24 --seconds 5 --seed 6123 --count 1 --output out/try-6123.jsonl
python stress.py --mixed --size 24 --seconds 5 --seed 6146 --count 1 --output out/try-6146.jsonl
```

Jeżeli próba z limitem dwóch przerw na klub zakończy się przed wyznaczonym czasem bez wyniku, pozostały czas można przeznaczyć na próbę z limitem trzech. To ograniczenie dotyczy pierwszej rundy i uwzględnia przerwy już wymuszone. Na tych dwóch danych koszt pierwszego rozwiązania spadł odpowiednio z 422 do 162 i z 200 do 70. Generator dysponuje rozwiązaniami o kosztach 154 i 62. Żadna z tych liczb nie jest dowodem optimum.

W [porównaniu ustawień presolve](../reports/k3-presolve.csv) na 20 syntetykach K3 z 24 klubami i budżetem 5 s mierzyliśmy czas i koszt do pierwszego rozwiązania. Wariant fast ogranicza liczbę iteracji presolve również przy limicie dwóch przerw. Standard stosuje pojedynczą iterację dopiero dla trzech przerw. Wariant fast był średnio szybszy, ale miał łącznie 1400 przerw wobec 1390, dlatego przy jednolitym limicie dwóch przerw pozostał standard. Później dodaliśmy osobną próbę z limitami zależnymi od klubu. Ziarna wskazuje pierwsza kolumna. Wynik może zależeć od obciążenia.

### Ligi z dwiema grupami i powtarzalność K3

`python stress.py --split --size 24 --seed 8000 --count 10 --seconds 5 --output out/split-test.jsonl` tworzy ligi, w których początkowy wzorzec składa się z dwóch rozgrywek grupowych oraz wszystkich spotkań między grupami. Wariant dwurundowy odwraca gospodarzy. Z gotowych meczów generator wyprowadza m.in. wymagania TV, niedostępność stadionów, ograniczenia bezpieczeństwa i odstępy. Solver otrzymuje same wymagania. Walidator PZPN sprawdza zarówno wzorzec, jak i pierwszą i końcową odpowiedź. Wzorzec dowodzi wykonalności, jego liczba przerw nie musi być minimalna.

`python verify_starts.py --split --size 24 --seed 8100 --count 4 --repeat 2` mierzy wyłącznie `bounded_start`. Bez opcji `--split` korzysta z generatora mieszanego. Czas obejmuje budowę modelu, a budżet 2,6 s (2 s z `--short`) dotyczy wyszukiwania po utworzeniu Season. Puste pole liczby przerw sygnalizuje brak wyniku z tej ścieżki. W [pomiarze powtarzalności](../reports/k3-repeat.csv) dla 16, 20 i 24 klubów drugi przebieg w każdym z 12 przypadków zwrócił tę samą listę meczów co pierwszy. Różne obciążenie i sprzęt mogą zmienić wynik.

[Porównanie limitów indywidualnych](../reports/k3-adaptive.csv) obejmuje 52 ligi po 24 kluby, bez późniejszego poprawiania terminarza. W 36 próbach liczba przerw spadła, w 16 pozostała taka sama. Suma spadła z 3666 do 3262, a mediana czasu od rozpoczęcia budowy modelu do sprawdzonego wyniku wynosiła odpowiednio 0,744 s i 0,709 s. Porównanie dotyczy dwóch ustawień bounded_start, z wcześniejszymi limitami jednolitymi i z dodatkową próbą dobierającą limit do wymuszonych ról. To pomiar lokalny z limitem czasu. Nie dowodzi optymalności ani przewagi na innych danych. W celu powtórzenia pojedynczego pomiaru podaj verify_starts.py ziarno z tabeli, opcje `--count 1 --repeat 1`, opcję `--short` dla budżetu 2,0 i `--split` dla generatora split.

### K23 z dwiema nowymi transmisjami

Gdy zmiany TV dotyczą trzech terminów, przegląd w `round_trade` uwzględnia dodatkową czwartą kolejkę. Dla każdej pary bit oznacza jeden z możliwych terminów. Znaleziony plan jest wskazówką dla lokalnego modelu. Dopiero CP-SAT ustala gospodarzy, a niezależna kontrola sprawdza poprawność terminarza. Dwie początkowe próby lokalne używają `optimize_with_core`.

[Osiem cykli po trzy sekundy](../reports/k23-four-rounds.csv) daje łącznie 156 → 121 zmian w pierwszych odpowiedziach oraz 107 → 108 na końcu. W jednym przypadku wynik końcowy pogorszył się o jeden, w pozostałych był równy. [Osiem instancji mieszanych](../reports/k23-mixed-core.csv) daje 153 → 141 na starcie i po 137 na końcu. Można je odtworzyć odpowiednio przez `python stress.py --repair-cycle --seed 8700 --count 8 --seconds 3 --output out/rounds-test.jsonl` i `python stress.py --mixed --size 25 --seed 8600 --count 8 --seconds 3 --output out/mixed-test.jsonl`. W przypadku drugiego polecenia porównujemy wyłącznie wiersze K23.

[Seria z pełnym budżetem](../reports/stress-7200.csv) obejmuje ziarna 7200–7239 i 120 zweryfikowanych odpowiedzi. Kolejne partie po 10 ziaren uruchamialiśmy podczas rozwoju programu. Po zatrzymaniu procesu ostatnie ziarno 7239 uruchomiono osobno. To dziennik prób różnych wersji, dlatego do porównania zmian służą osobne raporty z pomiarem na tych samych wejściach.

### K23 przy ustalonych terminach

- `python verify_orientations.py` porównuje funkcję `orient_plan` z przeglądem wszystkich możliwości wyboru gospodarza przyszłych meczów dla zadanego zestawu terminów. W 192 próbach dla 4 i 5 klubów uzyskano 77 zgodnych minimów i 115 zgodnych odrzuceń. Każda próba dotyczy jednego przydziału terminów. To nie rozstrzyga wykonalności całej ligi.
- [48 pomiarów pierwszej odpowiedzi](../reports/k23-orient-confirmed.csv) obejmuje ziarna 9600–9623 dla generatorów mixed i cycle, po 25 klubów. Mierzono czas od wejścia do solve do pierwszej odpowiedzi przy budżecie 4 s bez importu Pythona i bez zapisu pliku. Pomiar przerwano w pierwszym wywołaniu zwrotnym po sprawdzeniu rozwiązania. Mediana czasu spadła z 0,413 do 0,125 s, a suma zmian z 839 do 833.
- [12 osobnych pomiarów całego wyszukiwania](../reports/k23-orient-held.csv) przy limicie 3 s dało 204 → 200 zmian w pierwszych odpowiedziach oraz po 191 w końcowych. W obu seriach pomiary początkowe dotyczą poprzedniego wariantu z pełnym modelem i zamrożonymi terminami, końcowe dotyczą osobnego modelu gospodarzy.
- `python stress.py --repair-cycle --cycle-length 6 --seed 9300 --count 10 --seconds 4 --output out/chain-test.jsonl` generuje dłuższe cykle obejmujące sześć terminów i pięć nowych transmisji. Program potwierdza wykonalność generatora i sprawdza obie odpowiedzi walidatorem organizatora. Długość cyklu można ustawić od 3 do 6.

### Przerwanie procesu po zapisie

`python verify_interrupt.py --seed 9800 --count 4` wymaga Linuksa z taskset i prlimit. Każda próba uruchamia solver w osobnym katalogu z maksymalnie dwoma logicznymi CPU i limitem przestrzeni adresowej 1 GiB. Skrypt co około 5 ms sprawdza plik, a po zauważeniu odpowiedzi FEASIBLE czeka od 0 do 300 ms i zabija wyłącznie swój proces testowy, o ile wciąż działa. Weryfikuje obie wersje pliku i odrzuca utratę jakości w K3 oraz K23. W [20 próbach](../reports/interrupt.csv) przerwano 18 procesów, a dwa skończyły wcześniej samodzielnie. Wszystkie pozostawione pliki były poprawne. Test obejmuje czas rozruchu, ale nie symuluje przerwania przed znalezieniem pierwszego rozwiązania.

### K4 z dwiema grupami i pauzami

`python stress.py --odd-groups --size 25 --seed 10200 --count 12 --seconds 4 --output out/odd-10200.jsonl` sprawdza pierwszą i końcową odpowiedź dla lig z dwiema grupami. Wzorzec powstaje z rozgrywek wewnątrz grup i spotkań między nimi. Pusta pozycja w jednej z grup wyznacza pauzę. Dla parzystych ziaren generator tworzy jedną rundę, dla nieparzystych także rundę rewanżową.

`python verify_byes.py` sprawdza 12 prób dla 9, 17 i 25 klubów. W każdej parze przypadków zmieniamy jeden wybór TV. Dwie różne kolejki wymuszają wtedy pauzę tego samego klubu w tej samej rundzie, choć żaden mecz się nie powtarza. Taka liga jest sprzeczna, ponieważ każdy klub gra z pozostałymi dokładnie raz i musi pauzować dokładnie raz na rundę.

[Porównanie pełnego wywołania solve](../reports/k4-groups.csv) obejmuje 12 syntetycznych lig na każdy rozmiar K4, ziarna 10200–10211 i budżet 4 s. Obie wersje przeszły walidację 36/36. Po ograniczeniu liczby przebiegów presolve i wyłączeniu probing dla K4 mediana spadła z 0,048 do 0,032 s dla 9 klubów, z 0,245 do 0,153 s dla 17 i z 0,840 do 0,489 s dla 25. Czasy dotyczą wywołania wewnątrz procesu, bez importów.

[Porównanie z budżetem 17 s w K23](../reports/k23-full.csv) dotyczy sześciu lig z ziarnami 9900–9902. Nowy model gospodarzy dał wcześniejszy pierwszy wynik w każdej próbie. W tych sześciu porównaniach koszt końcowy obu wersji był identyczny. [Identyfikatory wersji solvera](../reports/versions.csv) zawierają skróty SHA-256 i wyniki lokalnej oceny jawnej.

### K4 i warunek Halla

`python verify_byes.py` porównuje skojarzenie pauz z niezależnym przeglądem permutacji. Obejmuje wszystkie 512 grafów 3×3 oraz 1000 losowych grafów 5×5 z ziarnem 10500. Dla każdej sprzeczności osobno weryfikuje, czy same zgłoszone identyfikatory nadal uniemożliwiają przydział. Dodatkowy test obejmuje trzy kolejki, dwie dostępne drużyny i ograniczenie z rewanżu.

W [sześciu przypadkach wymuszonej podwójnej pauzy](../reports/k4-hall.csv) mierzyliśmy czas od wejścia do solve do pierwszego raportu i do końca wyszukiwania przy budżecie 5 s. Dla 25 klubów poprzednia wersja publikowała pierwszy dowód po około 0,24 s i kończyła redukcję konfliktu po około 3,8 s. Wersja ze skojarzeniem kończyła w czasie poniżej 1 ms. Pomiar nie obejmuje startu procesu i importów. Dla innych rodzajów sprzeczności nadal potrzebny może być CP-SAT.

[Porównanie na ligach wykonalnych](../reports/k4-odd-groups.csv) obejmuje ziarna 10500–10539 i rozmiary 9, 17 i 25. Dla każdego rozmiaru użyto `python stress.py --odd-groups --size 25 --seed 10500 --count 40 --seconds 3 --output out/odd-25.jsonl`, zmieniając rozmiar i nazwę wyjścia. Obie wersje uzyskały 120/120. Serie prowadzono przy różnym obciążeniu, więc czasów nie należy interpretować jako izolowanego kosztu skojarzenia.

### K3 i dodatkowa próba z limitem jednej przerwy dla części klubów

W [porównaniu pierwszych terminarzy](../reports/k3-partial.csv) mierzymy wyłącznie `bounded_start`, bez rotacji, pełnego przeszukiwania i późniejszej poprawy. Koszt oznacza liczbę przerw w całym sezonie. Kolumna `witness` opisuje znany poprawny terminarz generatora, który nie jest przekazywany do solvera. Czas liczony jest od utworzenia obiektu Quality z gotowym modelem Season, bez końcowej kontroli w walidatorze.

W serii 12000–12015 dla 16, 20 i 24 klubów obie wersje znalazły 48/48 planów. Suma przerw spadła z 2272 do 2158. W 25 ligach wynik był lepszy, w 20 taki sam, w trzech gorszy o dwie przerwy. Średni czas wzrósł z 0,25 do 0,31 s. Pierwszą serię wykonano na prototypie z równoważnym zapisem warunku pomijania powtórzeń.

Aby odtworzyć pojedynczy wiersz w obu wersjach, uruchom np. `python verify_starts.py --size 16 --seed 12000 --count 1 --repeat 1 --split --short`. Pomiń `--split` dla generatora mixed oraz `--short` dla budżetu 2,6 s. Skrypt dolicza czas budowy Season. Obciążenie procesora wpływa na to, która próba zdąży się zakończyć.

W drugiej serii (`hard`) użyto ostatecznego kodu i 22 lig mixed po 24 kluby. Obie wersje uzyskały 22/22. Suma przerw spadła z 1538 do 1502, z poprawą w sześciu przypadkach i remisem w szesnastu. Najdłuższy zmierzony start w v5 trwał 1,182 s. Wyniki obu serii dotyczą pierwszego planu z tej procedury i nie gwarantują poprawy końcowej punktacji.

### Rekonstrukcja koła i gęste transmisje K3

`python verify_circle.py` sprawdza dowolne permutacje kolejek, po 32 dla 16, 20 i 24 klubów. W tym teście limit serii wynosi długość sezonu, by odizolować samą rekonstrukcję. Test obejmuje również trzy sprzeczności ze wskazaniem gospodarza. Każdy znaleziony plan sprawdzają oba walidatory.

`python stress.py --dense --seed 14000 --size 24 --count 16 --seconds 4 --output out/dense.jsonl` zachowuje standardowy limit serii. Generator ustala 40%, 70%, 90% lub 100% par, przy czym tylko część transmisji wskazuje gospodarza. Łączy ligi dwugrupowe i kołowe, ograniczenia stadionowe, grupy bezpieczeństwa i odstępy. Dla każdej ligi sprawdza poprawny plan przed wywołaniem solvera.

[Osobna seria 16 lig](../reports/k3-dense.csv) dotyczy 24 klubów, 110 ustalonych par i przestawionych kolejek. Ziarna mają postać 15010 + 16k i 15011 + 16k dla k od 0 do 7. Mierzyliśmy czas do pierwszego poprawnego terminarza od wywołania solve z budżetem 4 s. Obie wersje znalazły komplet wyników. W 13 przypadkach liczba przerw spadła, w trzech była taka sama. Suma spadła z 4324 do 1736. Pomiar wykonano przed dodaniem rozkładu modułu na czynniki dla lig z 16 klubami. Dla 24 klubów moduł 23 pozostaje pierwszy. Po zmianie powtórzono kontrolę wszystkich 13 poprawionych kosztów. To celowy test trudnego podzbioru, bez wnioskowania o częstości takich danych w ocenie jury.

### Cel w pierwszym modelu K3

[Porównanie 72 przypadków](../reports/k3-first-objective.csv) obejmuje ziarna 20000–20023, po 16, 20 i 24 kluby. Generator losuje liczbę par ustalonych przez TV od połowy do wszystkich par. Dla każdej wybranej pary wskazuje gospodarza z prawdopodobieństwem 45%. Sprawdzamy wyłącznie `bounded_start`, bez rotacji ani późniejszej poprawy. Obie wersje znalazły komplet planów. Dolna granica wzrosła w 35 ligach i ani razu nie przekroczyła kosztu znanego ani otrzymanego planu.

Suma przerw spadła z 4608 do 4394. Nowa wersja wygrała w 39 ligach, zremisowała w 26, a w siedmiu straciła od dwóch do sześciu przerw. Średni czas samej procedury wzrósł z 0,207 do 0,219 s. Wyniki nie przesądzają o koszcie po pełnej optymalizacji.

Przykład powtórzenia to `python verify_starts.py --dense-random --size 24 --seed 20000 --count 4 --repeat 2`. W raporcie dla ziaren dających resztę od 4 do 7 przy dzieleniu przez 8 użyto `--short` (2 s), dla pozostałych 2,6 s. Czas w skrypcie obejmuje także budowę modelu. Kolumna `same_as_first` porównuje całe listy meczów.

W dwóch dodatkowych przebiegach dla każdego z 72 wejść v7 wygenerowała identyczne listy spotkań i powtórzyła koszt z raportu. Przy innym obciążeniu maszyny limity czasu mogą zmienić przebieg wyszukiwania.

### Pełny przebieg v6 i v7

[96 lig z transmisjami](../reports/k3-dense-full.csv) powstało przez `python stress.py --dense --seed 17008 --size 24 --count 32 --seconds 5 --output out/seria-24.jsonl` dla rozmiarów 16, 20 i 24 w obu wersjach. Obie uzyskały 96/96 poprawnych wyników. Suma przerw przy pierwszej publikacji spadła z 6270 do 5974, a po pięciu sekundach z 5578 do 5570. Końcowy wynik był lepszy w dwóch ligach i gorszy w jednej. Ta seria pokazuje, że późniejsza optymalizacja może zniwelować dużą część różnicy między pierwszymi wynikami.

### Pierwszy terminarz z podziałem na dwie grupy

[Porównanie v7 i v8](../reports/k3-block.csv) mierzy czas od rozpoczęcia bounded_start na gotowym modelu. Po 16 ziaren 23008–23023 dla 16, 20 i 24 klubów. W wierszach dense użyto `python verify_starts.py --dense --seed 23008 --size 24 --short --count 1 --repeat 2` ze wskazanym ziarnem i rozmiarem. Dla split użyj `--split` zamiast `--dense`, a dla budżetu 2,6 s pomiń `--short`. Skrypt dolicza budowę modelu.

Obie wersje znalazły 48/48 planów. W 24 ligach z rozpoznanym podziałem suma przerw spadła z 1116 do 1056, a średni czas z 0,211 do 0,058 s. W tej grupie 13 planów było lepszych i 11 identycznych pod względem kosztu. W grupie kontrolnej różnił się jeden wynik dla 24 klubów i ziarna 23011. W obu wersjach obowiązywała tam ta sama procedura z limitem czasu.

`python verify_blocks.py` sprawdza 24 pary instancji, po osiem na każdy rozmiar. Dla każdej najpierw sprawdza poprawny plan z podziałem. Następnie zakazuje jednej parze międzygrupowej gry przez cały wykryty przedział. Wymaga odrzucenia modelu pomocniczego oraz poprawnego planu z pełnej procedury. Poprawny układ kontrolny po zamianie dwóch kolejek oraz wyniki solvera przechodzą przez oba walidatory.

### K3 po wprowadzeniu podziału na grupy

[Porównanie pełnych przebiegów v7 i v8](../reports/k3-dense-v8.csv) powtarza serię 96 lig z ziarnami 17008–17039 i budżetem 5 s. Obie wersje uzyskały 96/96. Suma przerw przy pierwszej publikacji spadła z 5974 do 5828, po pełnym przebiegu z 5570 do 5526. Końcowy koszt spadł w siedmiu ligach, wzrósł w jednej i pozostał bez zmian w 88.

### K23 i mniejszy model terminów

`python verify_dates.py` wylicza wszystkie 48 układów czterech przyszłych kolejek osobno dla pięciu i sześciu klubów. Dla każdego rozmiaru porównuje optymalny koszt przenoszenia par z pełnym przeglądem w 120 losowych wariantach. W 118 przypadkach istniał układ, w 122 żaden nie spełniał reguł sprawdzanych w tym teście. To kontrola modelu dat, bez ustalania gospodarzy.

[60 porównań pierwszej naprawy](../reports/k23-early-dates.csv) obejmuje ziarna 26000–26009, rozmiary 16 i 25 i cykle długości 4, 5 i 6. Mediana czasu do pierwszego wyniku spadła z 0,202 s do 0,048 s. Suma kosztów zmalała z 1446 do 1429. W 16 przypadkach czas wzrósł. Przykład odtworzenia w v9 to `python stress.py --repair-cycle --cycle-length 6 --first-only --size 25 --seconds 6 --seed 26000 --count 10 --output out/first-25-6.jsonl`. W v8 można pominąć `--first-only` i odczytać pola first oraz first_cost.

[48 napraw z częściowymi zamianami](../reports/k23-disjoint.csv) obejmuje ziarna 28000–28011, oba rozmiary i dwie lub trzy zamiany. Generator wymienia składową grafu złożonego z meczów dwóch kolejek, po czym wymusza transmisję jednego z przeniesionych spotkań. Wybrane pary kolejek są rozłączne. Pełny plan kontrolny przechodzi przez oba walidatory. Mediana pierwszej odpowiedzi spadła z 0,166 do 0,034 s. Suma kosztów spadła z 781 do 780. Przykład to `python stress.py --trades 3 --first-only --size 25 --seconds 6 --seed 28000 --count 12 --output out/trades-25-3.jsonl`.

[Pełne sześć sekund w 36 ligach po 25 klubów](../reports/k23-full-v9.csv) obejmuje ziarna 24000–24011 i długości cykli 4–6. Obie wersje uzyskały komplet poprawnych wyników. Suma kosztów pierwszych planów spadła z 909 do 898, końcowych z 848 do 845. Dwa końcowe plany były tańsze, pozostałe miały taki sam koszt. Mediana pierwszego zapisu w pamięci spadła z 0,338 do 0,235 s. Dla samych sześciu kolejek wzrosła z 0,427 do 0,607 s. Próba ustalenia optymalnych dat może zużyć czas bez uzyskania pełnej naprawy.

W pomiarach cykli porównywano też wersję sprzed dodatkowej kontroli sprzeczności pomiędzy zamrożonymi parami. Generator cykli zachowuje poprawność tych par. Po dodaniu kontroli powtórzono wszystkie 60 kosztów pierwszych planów z serii 26000–26009. W osobnej próbie `python verify_interrupt.py --seed 29100 --count 3` zachowano 15/15 poprawnych plików, z czego 14 po wymuszonym zatrzymaniu procesu.

### K23 po przerwaniu optymalizacji terminów

`python verify_dates.py` sprawdza oba tryby na tych samych 240 małych przypadkach. W trybie dopuszczającym zakończenie przed dowodem optimum kontroluje nierówność dolna granica ≤ optimum z przeglądu ≤ koszt planu. `python verify_reserve.py` wymusza zakończenie po pierwszym przydziale dat, a potem odtwarza rzeczywiste wyniki modeli dat i gospodarzy przy zerowym budżecie dalszych prób. We wszystkich pięciu przypadkach koszt przydziału przekraczał granicę, a zapasowy plan został opublikowany i potwierdzony przez oba walidatory. To symulacja wyczerpania czasu wyszukiwania, podczas której proces pozostaje aktywny.

[Porównanie 80 pierwszych napraw v9 i v10](../reports/k23-lp.csv) dotyczy 25 klubów, sześciu kolejek i ziaren 31000–31039. Dla każdej wersji użyj `python stress.py --repair-cycle --cycle-length 6 --first-only --size 25 --seconds 6 --seed 31000 --count 40 --output out/cycle-31000.jsonl`. W drugiej serii zamień `--repair-cycle --cycle-length 6` na `--trades 3` i zmień nazwę wyjścia. W pomiarze wywoływaliśmy wersje naprzemiennie. Suma kosztów pierwszych planów spadła z 2014 do 1955. Trzy plany były lepsze, jeden gorszy o jedną zmianę, pozostałe miały równy koszt. Mediana czasu dla cykli spadła z 0,607 do 0,377 s, a dla częściowych zamian wzrosła z 0,107 do 0,129 s.

[Seria rozpoznawcza 200 lig v8 i v9](../reports/k23-six-rounds.csv) używa tych samych dwóch generatorów z ziarnami 30000–30099. Obie wersje znalazły komplet wyników. Suma pierwszych kosztów wyniosła 5359 dla v8 i 5191 dla v9. Serie odbywały się przy różnym obciążeniu. Z tej puli wybrano [osiem przypadków do porównania pełnych sześciu sekund v9 i v10](../reports/k23-lp-hard.csv), w tym dwa, dla których v9 początkowo zmieniła więcej meczów niż znany plan kontrolny. Suma kosztów pierwszych planów spadła z 386 do 227, a końcowych z 236 do 226. Końcowy wynik poprawił się pięć razy, w trzech przypadkach pozostał równy. To celowy wybór na potrzeby diagnostyki, więc nie należy traktować tej poprawy jako spodziewanego wyniku dla dowolnej ligi.

### K23 i równoległe liczenie dostępnych dat w jednej liczbie

`python verify_trades.py` porównuje `round_trade` z niezależnym wyliczeniem całych skojarzeń dla pięciu i sześciu klubów oraz dwóch, trzech i czterech kolejek. Ziarno 34000 daje 960 przypadków. Wyniki zgodziły się dla wszystkich 366 wykonalnych i 594 niewykonalnych układów. Na tych małych przykładach sprawdzamy także minimalność liczby przeniesień. W dużych ligach limit węzłów może zatrzymać przegląd wcześniej.

[Seria rozpoznawcza K4 i K23](../reports/k23-mixed-bit.csv) obejmuje ziarna 32000–32099, 25 klubów oraz po 100 lig każdego rodzaju. Obie wersje uzyskały komplet poprawnych wyników. W K23 ziarna 32037, 32049 i 32088 dawały w v10 odpowiednio 25, 26 i 26 zmian w pierwszej odpowiedzi. W v11 każde dało 24, tyle co układ kontrolny. Przykład odtworzenia to `python stress.py --mixed --first-only --size 25 --seconds 6 --seed 32000 --count 100 --output out/mixed-32000.jsonl`. Serie odbywały się przy różnym obciążeniu.

[120 nowych napraw](../reports/k23-bit.csv) obejmuje ziarna 33000–33059. Dla 60 lig mixed suma kosztów pierwszych planów spadła z 1033 do 1024, a dla 60 cykli trzech kolejek z 999 do 955. Łącznie 26 wyników było lepszych, 94 równe. Średni czas pierwszej odpowiedzi dla cykli spadł z 0,135 do 0,101 s. W obu wersjach mierzono czas do pierwszego wywołania funkcji zapisującej rozwiązanie, bez startu procesu. Dla cykli użyj `python stress.py --repair-cycle --cycle-length 3 --first-only --size 25 --seconds 6 --seed 33000 --count 60 --output out/cycle3-33000.jsonl`, dla mixed zamień opcje cyklu na `--mixed` i zmień nazwę wyjścia.

[Pełne trzy sekundy](../reports/k23-bit-full.csv) sprawdziliśmy na 16 kolejnych wejściach z ziarnami 35000–35003, dla 16 i 25 klubów oraz obu generatorów. Suma kosztów pierwszych planów spadła z 263 do 260, końcowych wzrosła z 252 do 253. Różnica dotyczyła jednego cyklu dla 25 klubów i ziarna 35000. Po pierwszej publikacji sprawdziliśmy również zachowanie pliku w `python verify_interrupt.py --seed 35200 --count 3`. Wszystkie 15 plików przeszło walidację, w tym 14 po wymuszonym zatrzymaniu procesu.

W powtórzeniu cyklu 35000 z budżetem 17 s obie wersje zakończyły z kosztem 13. Wersja v10 publikowała kolejno 18, 15, 14 i 13 zmian, a v11 kolejno 15, 14 i 13. Czasy i przebieg późniejszego wyszukiwania mogą zależeć od obciążenia maszyny.

### K4, kontrola dowodów sprzeczności

`python verify_capacity.py` generuje 1000 zestawów transmisji i zakazów gry u siebie dla 5 klubów. Dla każdego zwróconego dowodu zachowuje tylko wskazane reguły i sprawdza wszystkie 720 układów par wraz z możliwością wyboru gospodarzy. Osobny przypadek dla 9 klubów sprawdza limit par i unikanie podwójnego liczenia transmisji rewanżu.

Ten sam skrypt sprawdza również 300 sprzecznych przypadków z dodatkowymi transmisjami w mniejszej grupie i 300 wykonalnych podzbiorów transmisji dla 17 oraz 25 klubów. W pierwszej serii m klubów wyczerpuje wszystkie swoje pary i pauzy w m kolejkach. W kolejnej zostaje tylko m−1 dostępnych przeciwników. W drugiej serii daty pochodzą z metody kołowej z lustrzanymi rewanżami.

### K23, siódma kolejka

[Porównanie v13 i v14](../reports/k23-seven.csv) obejmuje 25 cykli po sześć kolejek (ziarna 42000–42024) i 25 zestawów po trzy rozłączne zamiany (43000–43024). Obie wersje dostały te same wejścia dla 25 drużyn i po 6 s na wywołanie `solve`. Kolejność wersji zmieniano naprzemiennie. Pomiar lokalny na współdzielonym komputerze, jeden przebieg dla każdej pary. Kolumny s podają czas do pierwszego wyniku bez startu procesu. Pierwszy i ostatni terminarz sprawdzono w obu walidatorach.

Pierwsze koszty były równe w każdej parze. W cyklach suma końcowa zmalała z 724 do 686, a w zamianach z 467 do 441. Łącznie 31 wygranych v14, 19 remisów, zero porażek w tej próbie. W innych warunkach czasowych wyniki mogą się różnić. Serię v14 można odtworzyć poleceniami

```bash
python stress.py --repair-cycle --cycle-length 6 --size 25 --seconds 6 --seed 42000 --count 25 --output out/cycle-42000.jsonl
python stress.py --trades 3 --size 25 --seconds 6 --seed 43000 --count 25 --output out/trades-43000.jsonl
```

Skrypt `python verify_dates.py` porównuje model dat z pełną enumeracją na 240 małych przypadkach. Dla 118 wykonalnych sprawdza dodatkowo ścisłą granicę kosztu przy optimum i o jeden większą. W `python verify_interrupt.py --seed 46000 --count 3` wszystkie 15 plików po przerwaniu procesu zachowało poprawną odpowiedź.

### K23, bloki od 7 do 19 kolejek

Generator `repair_block` obraca kolejki w spójnym przedziale, sprawdza poprawność po przesunięciu, wybiera po jednej nowej transmisji na każdy termin i dodaje zamknięcie stadionu. Poprzedni terminarz ma losową kolejność rekordów. Walidator sprawdza wykonalność wraz z historią. Przykładowe uruchomienie dla ligi 25 klubów

```bash
python stress.py --repair-block 12 --size 25 --seconds 4 --seed 52000 --count 8 --output out/block12.jsonl
```

[Raport 78 porównań](../reports/k23-block.csv) zawiera jedno wywołanie każdej wersji na wejście z budżetem 4 s, bez startu procesu. Kolejność wersji zmieniano naprzemiennie. Uruchomienia równoległe na współdzielonym komputerze. Kolumny candidate dotyczą wariantu z kolejnością decyzji v15 dla danego rozmiaru okna. W serii 51000 próg wynosił 15, w seriach 52000 i 54000 wynosił 10. Wszystkie okna serii 51000 miały co najmniej 15 kolejek, więc stosowały tę samą strategię co v15. Pomiar poprzedzał dodanie kontroli limitów stosu. W tych procesach nie ograniczano przestrzeni adresowej.

Wariant z nową strategią oddał 78 poprawnych terminarzy, v14 oddała 77 i jeden UNKNOWN (54002, 7 kolejek). Dla 77 wspólnych wyników pierwszy koszt spadł łącznie z 8742 do 5269, końcowy z 5933 do 5245. W pierwszej odpowiedzi 69 wygranych, 5 remisów i 3 porażki, w końcowej 60 wygranych, 14 remisów i 3 porażki. To celowo trudne testy syntetyczne. Poprawa jednej serii nie gwarantuje analogicznych oszczędności przy innych limitach.

W lokalnym teście CLI z `prlimit --as=1073741824` odziedziczony stos 2048125952 B uniemożliwił utworzenie wątku. System odrzucił rezerwację stosu przez mmap. Po dodaniu kontroli limitów cztery procesy z tą samą konfiguracją zakończyły się kodem 0 i poprawnym terminarzem. Sprawdzono bloki 12, 19, 8 i 9 kolejek odpowiednio dla ziaren 48008, 53000, 53001 i 53002, ostatni z 16 klubami. Limit przestrzeni adresowej różni się od limitu pamięci kontenera.

### K3, przetasowane kolejki i wybór gospodarzy

Generator `--shuffled` przestawia wszystkie kolejki metody kołowej. Oddzielny model wybiera gospodarzy zgodnie z limitem serii i lustrem. Z takiego terminarza generator bierze transmisje, wymaganych gospodarzy, grupy bezpieczeństwa i ograniczenia dat. Walidator sprawdza poprawność terminarza wzorcowego przed rozpoczęciem pomiaru. Wzorzec potwierdza wykonalność, bez gwarancji optymalności.

```bash
python stress.py --shuffled --size 24 --seconds 6 --seed 60000 --count 20 --output out/shuffled-60000.jsonl
python verify_roles.py
```

Skrypt `verify_roles.py` sprawdza sam wybór gospodarzy dla 240 syntetycznych lig czterech klubów. W każdej przegląda wszystkie 64 orientacje meczów przy ustalonych datach. Dla 159 przypadków model uzyskał minimum przerw, a dla pozostałych 81 nie istniała poprawna orientacja. Ten test obejmuje również rewanże i wymagania gospodarzy w drugiej rundzie.

[Porównanie v15 z v16](../reports/k3-shuffled.csv) dotyczy 24 klubów. W próbie 6 s uwzględniono ziarna 60000–60019 z pominięciem końcówek 0 i 1, czyli przypadków z 48 transmisjami poniżej progu nowej metody. Obie wersje uruchomiono po razie na każdym wejściu, naprzemiennie zmieniając kolejność, na współdzielonym komputerze. Mierzono czas do pierwszego wywołania funkcji zapisującej rozwiązanie od startu `solve`. Suma przerw w pierwszych terminarzach spadła z 5104 do 3270, w końcowych z 3516 do 3212. Pierwsze wyniki poprawiły się 16 razy, końcowe 14 razy przy jednym remisie i jednej porażce (60015, 292 wobec 314). Mediana czasu do pierwszej odpowiedzi wzrosła z 2,24 do 2,51 s.

Druga próba obejmuje sześć kolejnych porównań z limitem 20 s wraz ze startem programu. Użyto dwóch logicznych CPU na proces, limitu przestrzeni adresowej 1 GiB i stosu 8 MiB. Pierwszy zapis odczytywano co około 15 ms. W obu wersjach wszystkie procesy zakończyły się kodem 0 przed limitem. Suma przerw w pierwszych zaobserwowanych terminarzach spadła z 2082 do 1302, w końcowych z 1316 do 1258. Każdy z sześciu wyników końcowych był lepszy. W obu seriach pierwsze i ostatnie terminarze sprawdzono dwoma walidatorami. Czasy i jakość zależą od obciążenia maszyny.

### K3 i K4, dostępność rywali

`python verify_opponents.py` sprawdza dowody dla 2000 losowych lig z 4 i 5 klubami, po 1000 każdego rozmiaru. Zachowuje tylko reguły z dowodu, przegląda wszystkie układy par i sprawdza obie orientacje meczu wraz z ewentualnym rewanżem. Potwierdzono 855 dowodów dla 4 klubów i 626 dla 5 klubów.

Dalsze 140 par prób obejmuje ligi od 9 do 25 klubów. Terminarz kołowy dowodzi wykonalności kontroli. W wariancie sprzecznym k różnych rywali jednego klubu ma do dyspozycji k−1 terminów. W osobnym uruchomieniu `solve` z budżetem 4 s wszystkie 280 odpowiedzi miało poprawny status. Na ziarnach 66000 i 66001 z 25 klubami i 13 rywalami v16 zwróciła UNKNOWN po około 18,5 s. Wersja v17 rozstrzyga obie sprzeczności przed CP-SAT.

Generator `--shuffled` obsługuje też K4. Przykład odtwarzający serię 100 poprawnych odpowiedzi

```bash
python stress.py --shuffled --size 25 --seconds 4 --seed 65000 --count 100 --output out/shuffled-65000.jsonl
```

## Grupy o ograniczonej liczbie terminów w v18

`python verify_groups.py` powtarza kontrolę dowodów na 2000 losowych danych dla 4 i 5 klubów. W 891 przypadkach filtr zwrócił konflikt. Dla każdego z nich przegląd wszystkich układów par potwierdził sprzeczność przy użyciu wyłącznie wskazanych ID. Dalsze testy obejmują 48 sprzeczności oraz 96 rozwiązań dla lig po 9, 16, 17, 20, 24 i 25 klubów. Sprawdzamy wspólne i różne wykluczenia, losową kolejność terminów oraz zamknięcie stadionu. Poprawne terminarze sprawdza też walidator organizatora.

W osobnej próbie dla grup 13 z 25, 11 z 24 i 9 z 17 klubów na ziarnach 67000 i 67001 v17 zwracała UNKNOWN po około 18 s. Wariant z kontrolą pojemności wykrył 400 z 400 sprzeczności dla ziaren 67000–67099, w tym także dla grup 7 z 16 klubów. Po rozszerzeniu zbiorów dat o sumy terminów meczów klubu wykrył także 400 z 400 sprzeczności z dodatkowym wykluczeniem dla każdej pary. Są to próby syntetyczne, bez gwarancji dla innych układów.

## Dobór gospodarzy w v19

`python verify_paired.py` zestawia wynik z pełnym przeglądem ustawień spełniających naprzemienność wewnątrz bloków. Wszystkie 80 wyników zgadza się dla 4, 6, 8 i 10 klubów, jednej rundy i rewanżów.

Dla ziaren 75000–75099 z `verify_groups.cases(n, seed)[1]` porównano pierwszy plan `split_schedule` z v18 i v19. Druga próba zamyka stadion pierwszego gospodarza z planu v18 w kolejce jego meczu. Każda wersja miała 0,12 s na próbę. Walidator przyjął wszystkie plany. W 595 z 600 porównań v19 miała mniej przerw, w pięciu był remis. Wyniki dotyczą syntetycznych grup i pierwszego planu przed dalszą optymalizacją.

| Kluby | Próby | Średnia przerw v18 | Średnia przerw v19 |
|---|---:|---:|---:|
| 16 | 200 | 104,84 | 62,92 |
| 20 | 200 | 159,65 | 98,24 |
| 24 | 200 | 229,58 | 144,80 |

## Przetasowanie klubów z wymuszonymi transmisjami w v20

`python verify_group_tv.py` bierze poprawny terminarz dwugrupowy, wyznacza na jego podstawie warunki TV i obowiązki gospodarzy, po czym zmienia kolejność klubów na wejściu. Oryginalny terminarz służy wyłącznie do przygotowania i sprawdzenia danych. Na ziarnach 76000–76099 otrzymano 200/200 poprawnych planów przy budżecie 0,5 s dla 24 i 25 klubów. Próba dotyczy przypadków z rozwiązaniem w tej konkretnej rodzinie szablonów.

Dodatkowy eksperyment na ziarnach 77000–77099 obejmował także zamknięcia stadionów, transmisje ze wskazanym gospodarzem i warunki dotyczące rewanżów. Przy budżecie 0,75 s poprawny wynik uzyskano w 198/200 przypadków. Dwa pozostałe (25 klubów, ziarna 77056 i 77085) rozwiązano w około 2,05 s i 3,42 s przy budżecie 18,5 s. Czasy zależą od sprzętu i obciążenia.

## Łączenie ograniczeń w v21

`python verify_group_constraints.py` uruchamia pełne `solve` z budżetem 1 s na syntetyczne wejście. Walidator przyjął wszystkie 800 wyników dla 24 i 25 klubów. W 600 przypadkach na ziarnach 77000–77099 i 78000–78199 generator dodaje zamknięcia stadionów, obowiązki gospodarzy oraz transmisje do terminarza konstrukcyjnego. Pozostałe 200 (79000–79099) korzysta z osobnych konstrukcji w `stress.py`, w tym niezależnie przestawia kluby w meczach międzygrupowych K3. Dochodzą m.in. limity bezpieczeństwa i odstępy.

Przed dodaniem wspólnego modelu z rolami przypadek 79000 dla 25 klubów kończył się UNKNOWN po 18,5 s. W v21 uzyskano poprawny plan po około 0,016 s. Trzy przypadki stadionowe dla 25 klubów (77056, 77085, 78193) zajęły poniżej 0,05 s każdy. Próby sprawdzają wykonalność i poprawność, bez gwarancji minimalnej liczby przerw.

## Niepełne grupy w v22

`python verify_partial_groups.py` usuwa losowo część ograniczeń par wewnątrz grupy. Pozostałe warunki z `verify_group_constraints.mixed` pozostają bez zmian, więc nadal istnieje wcześniej zweryfikowany terminarz. Dla każdej z czterech szans zachowania pojedynczej reguły (80%, 50%, 35% i 20%) generator tworzy 100 prób K3 i 100 prób K4. We wszystkich 800 przypadkach `solve` przy budżecie 1 s zwróciło poprawny plan potwierdzony przez walidator. W 400 próbach K3 rezultat miał 32 przerwy dla jednej rundy i 76 dla dwóch. To wyniki konstrukcji dla tego generatora, bez twierdzenia o optymalności.

## Pierwszy plan bez pełnego modelu w v23

`python verify_role_groups.py` wywołuje `solve` przy budżecie 1 s i wymusza błąd, gdyby program spróbował zbudować pełny model `Season`. Przy 9, 16, 17, 20, 24 i 25 klubach na ziarnach 84000–84099 wszystkie 600 prób z generatorów `odd_instance` i `split_instance` zwróciło poprawny plan. Sprawdzamy również, czy funkcja przekazała go do zapisu dokładnie raz i podała właściwą liczbę przerw.

Na kolejnych dziesięciu ziarnach 84100–84109 dla tych samych rozmiarów porównaliśmy wyniki przy PYTHONHASHSEED równym 1 oraz 551. Wszystkie 60 par wyników miało identyczny SHA-256 po serializacji JSON z posortowanymi kluczami. To kontrola powtarzalności badanych przypadków. Limit czasu i wielowątkowa optymalizacja mogą wpływać na inne wyniki.

## Gęste transmisje w K3

`python verify_dense.py` porównuje `dense_start` z przeglądem wszystkich 6 układów dat dla czterech klubów oraz 720 układów dla sześciu klubów. W każdym zgodnym z terminami TV układzie sprawdzamy wszystkie dopuszczalne przez TV ustawienia gospodarzy, także dla lig z rewanżami. Zgadzało się 61 minimów i 99 sprzeczności na 160 wejściach.

[Porównanie pierwszych planów v23 i v24](../reports/k3-dense-v24.csv) obejmuje ziarna 87000–87039 i 16, 20, 24 kluby. Gdy ostatnią cyfrą ziarna jest 6–9, stosujemy `shuffled_instance`, w innych przypadkach `dense_instance` z `random_density=True`. Bierzemy próby z co najmniej 66% par w TV. W każdej z 91 zakwalifikowanych prób udział wyniósł co najmniej dwie trzecie. Wywołanie `solve` ma budżet 6 s i kończy pomiar przy pierwszym wyniku przekazanym do zapisu. V24 uzyskała mniej przerw w 12 próbach, tyle samo w 78 i o dwie więcej w jednej. Suma czasów spadła z 74,45 s do 37,17 s. Wersje uruchamiano równolegle przy zmiennym obciążeniu komputera. To porównanie dostępności pierwszego rozwiązania, bez pomiaru końcowego optimum.

W osobnej próbie na ziarnach 89000–89079 przy progu dwóch trzecich i pełnym wywołaniu `solve` z budżetem 6 s wszystkie 196 zwróconych planów przeszło walidację.

## Wymuszone serie K23 w v25

`python verify_repair_runs.py` sprawdza, czy nierówności dotyczące serii dopuszczają 100 poprawnych przydziałów dla 16 i 25 klubów. W kolejnych trzech próbach porównuje koszt z liczbą różniących się spotkań. Ziarno 91036 odtworzyło koszt 135 przeniesień i dwóch zmian gospodarza. Wartość zmiennoprzecinkowa 1,9999999999999996 po obcięciu dawała 136 zamiast 137. Oddzielny test jednostkowy wymusza ten przypadek bez zależności od konkretnej wersji biblioteki.

Na ziarnach 91000–91059, przy czterech transmisjach na każdą objętą zmianami kolejkę, porównano sam model dat z limitem 0,72 s i późniejsze ustawienie gospodarzy. Obie wersje korzystały już z dokładnego licznika. Bez ograniczenia serii poprawny plan powstał w 59 próbach, z nim we wszystkich 60. Na 59 wspólnych wynikach łączny koszt zmienił się z 7010 do 7011. Na osobnym przykładzie 90002 z trzema transmisjami na kolejkę, przy pełnym budżecie 17 s, przed dodaniem ograniczenia serii uzyskano 134 zmiany, a po jego dodaniu 123. Te pomiary dotyczą konkretnych przebiegów na danych syntetycznych.
