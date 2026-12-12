# Solver terminarza

Zacznij od [planning.py](planning.py). Funkcja `solve` odpowiada za wybór trybu i przekazanie odpowiedzi do zapisu. Na wejściu dostaje słownik z JSON, limit w sekundach i opcjonalną funkcję odbierającą kolejne wyniki. Zwraca ostatnią odpowiedź.

```python
from solver import solve

answer = solve(data, seconds=5)
```

## Jak prześledzić jeden wynik

Weź `K3_01.input.json` z pakietu organizatorów. W [pomiarze v59](../reports/timing-v59.csv) pierwszy zapis miał 22 przerwy, a ostatni 18. Żeby prześledzić tę zmianę w debuggerze, ustaw trzy punkty przerwania.

1. W [schedule_season](planning.py#L47) sprawdź `initial` i `strategy` po wywołaniu `construct_schedule`. Gdy uda się od razu zbudować terminarz, można go zapisać przed utworzeniem pełnego modelu.
2. W [publish](planning.py#L29) obejrzyj `answer["penalties"]` dla każdej odpowiedzi `FEASIBLE`. Stos wywołań pokaże, która metoda znalazła plan. Pierwszy zapis zabezpiecza wynik na wypadek wyczerpania czasu.
3. W [improve](quality.py#L195) sprawdź, jaki koszt ma już zapisany terminarz i ile czasu zostało. Gdy osiągniemy dolną granicę wcześniej, solver może w ogóle nie wejść do tej funkcji.

Przydatny punkt odniesienia to K4. W tym trybie po udanej konstrukcji z pauzami `schedule_season` zapisuje wynik i kończy pracę. W K23 punktem wyjścia jest poprzedni terminarz, a kosztem liczba zmienionych meczów.

## Ścieżki obliczeń

| Zadanie | Kolejność czytania |
|---|---|
| Nowy sezon | [schedule_season](planning.py#L47) wybiera konstrukcję. Jeśli trzeba, [Season](model.py#L10) buduje pełny model, a [hard_search](model.py#L146) rozstrzyga wykonalność. |
| Liga parzysta bez punktacji, wyłącznie zakazy terminów | [even_schedule](even_dates.py#L47) najpierw ustala pary w kolejkach, a potem gospodarzy. [Wyniki i ograniczenia](../reports/even-v63.md) dotyczą lig 16 klubów. |
| K3, mało terminów na parę | [even_schedule](even_dates.py#L47) uwzględnia transmisje i stadiony przy wyborze dat. Potem przydziela gospodarzy z minimalizacją przerw. [Pomiary](../reports/k3-v64.md) |
| K3, minimalizacja przerw | [solve_k3](planning.py#L216) przydziela czas na pierwszy plan. [K3Quality](k3.py) szuka pierwszego planu z limitem przerw. Dziedziczy po [Quality](quality.py), która sprawdza wyniki i szuka poprawy. |
| K5 i L5, przerwy w lidze parzystej | [try_rotation](planning.py#L123) sprawdza wzorzec z minimalną liczbą przerw, gdy nie ma premii K6–K8. [Porównanie wersji](../reports/league-v47.md) pokazuje wpływ na wyniki. |
| K4, liga z pauzami | [conflicts.py](conflicts.py) sprawdza warunki konieczne. [matchings.py](matchings.py#L117) uzgadnia terminy całego sezonu. [matching_dp.py](matching_dp.py) opisuje dopuszczalne zestawy meczów w pojedynczej kolejce. |
| K23, zmiana w trakcie sezonu | [repair](repairs.py#L220) zachowuje rozegrane mecze. [trades.py](trades.py) wyklucza niedopuszczalne daty i szuka zamian wśród przyszłych kolejek. |

## Wspólne elementy

- [circle.py](circle.py) przypisuje drużyny do pozycji w terminarzu kołowym.
- [groups.py](groups.py) wykorzystuje sytuacje, w których ograniczenia dzielą ligę na dwie grupy.
- [orientation.py](orientation.py) wybiera gospodarzy, gdy pary i daty są już znane.
- [check.py](../check.py) odtwarza rundy z listy meczów i sprawdza wynik niezależnie od modelu CP-SAT.
- [cli.py](cli.py) odpowiada za pliki. Najpierw zapisuje `UNKNOWN`, a każdą kolejną odpowiedź podstawia atomowo. Oba polecenia poniżej korzystają z tej samej funkcji `main`.

```bash
python solver.py --input examples/quality.json --output out/quality.json
python -m solver --input examples/quality.json --output out/quality.json
```

## Jak czytać model

W JSON kolejki są numerowane od 1. Zmienne modelu mają indeksy od 0. W tabeli `i < j` to indeksy klubów, a `t` wskazuje kolejkę pierwszej rundy.

| Zmienna | Znaczenie wartości 1 |
|---|---|
| `meet[i, j][t]` | Kluby i oraz j grają w tej kolejce. |
| `h[i][t]` | Klub i jest gospodarzem. |
| `a[i][t]` | Klub i gra na wyjeździe. Przy pauzie obie zmienne roli wynoszą 0. |
| `gates[id]` | Obowiązują wszystkie ograniczenia powiązane z tym identyfikatorem. |

Niepowodzenie pojedynczej konstrukcji pozwala wypróbować kolejną. Status `INFEASIBLE_PROVEN` wymaga pełnego dowodu z modelu albo naruszenia warunku koniecznego. [Opis algorytmu](../docs/ALGORYTM.md) pokazuje przykład kodowania transmisji TV i wyjaśnia działanie przełączników.

## Ile czasu zajmuje pierwszy plan, a ile poprawianie?

[Profil wykonania v59](../reports/timing-v59.csv) rozdziela czas do pierwszego poprawnego zapisu i całkowity czas pracy. Ich różnica obejmuje dalsze szukanie oraz obsługę wyniku. Kolumna `validate_ms` podaje medianę z 25 niezależnych kontroli końcowego planu w milisekundach.

1. [prepare](quality.py#L42) dodaje do modelu zmienne opisujące przerwy i kary.
2. W K3 metody [paired_start](k3.py#L107) i [bounded_start](k3.py#L226) szukają pierwszego terminarza na kopiach modelu. [Przykład dla sześciu klubów](../reports/k3-v49.md) pokazuje, kiedy można na tym skończyć.
3. [consider](quality.py#L30) sprawdza każdą propozycję i zapamiętuje najlepszą. Tę samą funkcję wywołujemy przy pierwszym wyniku i przy poprawkach.
4. [improve](quality.py#L195) próbuje obniżyć koszt, jeśli jest jeszcze czas i istnieje szansa na poprawę. Naprawą rozpoczętego sezonu K23 zajmuje się osobno [repairs.py](repairs.py).

Aby powtórzyć pomiar z katalogu projektu, uruchom w Bashu

```bash
python profile_solver.py pzpn2026/tests/{K3,K4,K23}/*_0[12].input.json
```

Czas do pierwszego zapisu obejmuje pracę solvera do wywołania funkcji odbierającej wynik. Uruchomienie interpretera i zapis na dysku są poza pomiarem. Liczba prób oraz wynik mogą zależeć od obciążenia maszyny.

[Bilans pierwszej i ostatniej kolejki](../docs/ALGORYTM.md#bilans-pierwszej-i-ostatniej-kolejki-k3) pokazuje, jak z trzech wymagań na role wywnioskować, że cztery kluby muszą mieć po co najmniej dwie przerwy.

## Dwa przykłady decyzji solvera

[Przykład dla ośmiu klubów](../docs/ALGORYTM.md#porządek-faz-k3-przy-próbie-minimum) pokazuje, jak w próbie minimum K3 kolejność zmian fazy ogranicza terminy meczów. [Porównanie 88 lig](../reports/k3-v61.md) mierzy pierwszy wynik przed poprawkami.

**K3. Co jeśli klub musi grać dwa razy z rzędu u siebie?** W [bounded_start](k3.py#L226) każda flaga przerwy oznacza dwie kolejne takie same role. Dla pary meczów domowych flaga musi wynosić 1. Gdy układ ról wymusza co najmniej dwie przerwy w którymś klubie i transmisje ustalają mniej niż połowę par, przed pierwszym zapisem możemy poprosić CP-SAT, aby dla kolejnych flag próbował najpierw 0. Solver może się cofnąć i wybrać 1. Po przekroczeniu czasu próby kolejne podejście używa domyślnej kolejności. W krótkim trybie od razu używamy domyślnej kolejności.

**K4. Co ogranicza pauzy?** [Algorytm wyboru pauz](bye_dates.py) szacuje, w których terminach klubowi zostaje wolne miejsce po uwzględnieniu dostępnych rywali. [Przykład](../docs/ALGORYTM.md#jak-znaleźć-prawdopodobne-terminy-pauz) pokazuje, jak otrzymujemy propozycje pauz i kiedy wracamy do pełnego wyboru.

**K4. Czy zakaz gry u siebie oznacza wyjazd?** W lidze z pauzami klub może też nie grać. [Filtr dat](matchings.py#L315) zachowuje tę możliwość. Przy obowiązku gry u siebie usuwa pauzę w danej kolejce. [Porównanie wariantów](../reports/k4-v52.md) pokazuje wpływ tych reguł i czasu przeznaczonego na wybór dat.

**K4. Co jeśli każda para ma kilka równie dobrych terminów?** Gdy dla co najmniej 19 klubów nie ma wstępnej propozycji pauz, przed budową grafów [usuwamy sprzeczne daty](../solver/forced_dates.py). Dla każdej pary tworzymy zbiór dozwolonych spotkań. Dla każdego klubu tworzymy też zbiór dostępnych rywali w każdej kolejce. Pauza odpowiada spotkaniu z fikcyjnym klubem. Każdy z tych zbiorów musi dostarczyć dokładnie jeden element. Gdy para A–B może zagrać tylko w kolejce 5 albo B jest jedynym rywalem A w kolejce 5, usuwamy pozostałe daty tej pary i pozostałych rywali obu klubów w tej kolejce. W ten sposób mogą powstać kolejne wymuszenia. Pusty zbiór kończy próbę konstrukcji. Raportowanie konfliktów pozostaje zadaniem pełnego modelu.

W [likely_dates](matchings.py#L200) liczymy udział pary w ważonych skojarzeniach danej kolejki. Przy trzech klubach i pauzie, bez zakazów i z równymi wagami, każda para ma w każdej kolejce udział 1/3. Żadna data nie przekracza progu 1/2. Po pierwszym przebiegu zapamiętujemy daty najbliższe progowi. W dwóch krótkich próbach zwiększamy wagę jednej takiej daty i zmniejszamy wagi pozostałych dat tej pary. W długiej próbie zaczynamy z równymi wagami. Dla 25 klubów ta długa próba poprzedza obie krótkie, dla mniejszych lig następuje po nich. [Porównanie kolejności prób](../reports/k4-v56.md) opisuje wyniki. Na końcu sprawdzamy inne wagi generowane ze stałym ziarnem. W każdym cyklu 50 kroków stopniowo zwiększamy wpływ nowych informacji, po czym znów dajemy większą wagę poprzedniemu stanowi. Te preferencje dotyczą wyłącznie obliczania udziałów. W modelu CP-SAT nadal dostępne są wszystkie dozwolone daty. Każdy uzyskany układ dat przechodzi kontrolę pokrycia, przydział gospodarzy i walidację pełnego planu. Jeśli ta droga zawiedzie i pozostał czas, [restricted_schedule](matchings.py#L117) uruchamia model CP-SAT. [search_dates](matchings.py#L59) może uruchomić dwie strategie na kopiach tego samego modelu. Po uzyskaniu odpowiedzi zatrzymuje drugą próbę. [Porównanie strategii](../reports/k4-v51.md) obejmuje również przypadki bez rozwiązania w limicie czasu. [Raport K4](../reports/k4-v48.md) zawiera wyniki porównania i nieudane próby.

## Jak przebiega poprawianie planu?

Załóżmy, że w K3 gra 8 klubów bez rewanżów. Dolna granica to 6 przerw, a pierwszy plan ma 12. Jeśli role nie wymuszają dodatkowych przerw, [try_break_limits](quality.py#L226) pyta kolejno o plan z najwyżej 6, 8 i 10 przerwami. Na każdej granicy kolejek liczba klubów grających drugi raz u siebie jest równa liczbie grających drugi raz na wyjeździe. Dlatego możemy pominąć nieparzyste sumy.

- Jeśli CP-SAT wykluczy 6 przerw i znajdzie plan z 8, znamy optimum.
- Jeśli dla 6 zwróci `UNKNOWN`, [retry_break_limit](quality.py#L253) próbuje zmienić kolejność klubów. Gdy nadal nie ma rozstrzygnięcia, znalezienie 8 przerw poprawia wynik, ale pozostawia otwartą możliwość uzyskania 6.
- Jeśli został czas i nadal można obniżyć koszt, [minimize_loss](quality.py#L265) dodaje do pełnego modelu warunek wyniku ściśle lepszego od zapisanego. Przy każdym nowym rozwiązaniu [consider](quality.py#L30) sprawdza jego koszt i poprawność.

W [pomiarze v56](../reports/timing-v56.csv) dla K3_01 koszt spadł z 22 do 18, a dla K3_02 pozostał na 90. Czas po pierwszym zapisie nie przesądza o poprawie. K4 może skończyć po znalezieniu poprawnych dat i ról. K23 ma osobny cel, którym jest zachowanie jak największej liczby spotkań z poprzedniego terminarza.

## Kiedy można skończyć optymalizację K3?

Dla ligi parzystej bez pauz [bounds.py](bounds.py) oblicza dolną granicę liczby przerw. Jeżeli sprawdzony plan osiąga tę wartość, dalsze szukanie mniejszej liczby przerw jest zbędne.

Przykład z czterema klubami pokazuje, co daje bilans kolejki. Jeżeli A i B muszą zagrać dwa razy z rzędu u siebie, C i D w tych samych kolejkach muszą grać na wyjeździe. Z dwóch narzuconych przerw wynikają dwie kolejne.

W każdej kolejce połowa klubów ma fazę 1. W nieparzystych kolejkach są to gospodarze, w parzystych goście. Pozostanie w fazie 1 oznacza naprzemienną grę. Gdy jeden klub opuszcza tę grupę, drugi musi do niej dołączyć. Taka zamiana oznacza dwie przerwy.

[balanced_breaks](bounds.py#L5) znajduje najmniejszą liczbę zamian przez przepływ o minimalnym koszcie. Zachowanie klubu w grupie kosztuje 0, zamiana kosztuje 1. Model uwzględnia ustalone role i liczbę gospodarzy. Pomija część ograniczeń pełnego terminarza, więc wyznacza dolną granicę. [break_lower_bound](bounds.py) uwzględnia też, że dwa kluby o identycznych rolach przez całą jesień nie mogłyby rozegrać bezpośredniego spotkania.

W sezonie z rewanżami klub z k przerwami jesienią ma łącznie 2k + (k mod 2) przerw. Ostatni składnik odpowiada za styk rund. Każda dodatkowa przerwa jesienią może usunąć najwyżej jedną przerwę na styku. Szczegóły pomiaru i kontroli opisuje [raport K3](../reports/k3-v46.md).
