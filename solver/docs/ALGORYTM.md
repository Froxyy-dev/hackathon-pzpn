# Model terminarza

W [planning.py](../kolejka/planning.py) funkcja `solve(data, seconds, on_result)` wybiera sposób pracy. Przy zmianach w trakcie sezonu wywołuje `repair`. Przy układaniu nowego sezonu wywołuje `schedule_season`. Program zaczyna od statusu `UNKNOWN`. Po znalezieniu rozwiązania sprawdza je w [check.py](../check.py) i przekazuje do zapisu.

## Przykład od danych do modelu CP-SAT

Załóżmy, że A i B to pierwsze dwa kluby na liście, a transmisja wymaga, żeby A przyjął B w trzeciej kolejce pierwszej rundy.

```json
{"id": "TV1", "teams": ["A", "B"], "round": 3, "home": "A"}
```

[Season.add_inputs](../kolejka/model.py#L70) zamienia nazwy na indeksy, a numer kolejki z pliku na indeks liczony od zera. Poniżej ten sam wpis po podstawieniu wartości. Każda zmienna logiczna ma wartość 0 albo 1.

```python
enabled = season.gates["TV1"]
season.model.add(season.meet[0, 1][2] == 1).only_enforce_if(enabled)
season.model.add(season.h[0][2] == 1).only_enforce_if(enabled)
```

Pierwszy warunek ustala termin meczu. Drugi wybiera gospodarza. Z reguł ligi wynika już, że B gra na wyjeździe, oba kluby mają zajęty termin, a w pozostałych kolejkach tej rundy para A–B nie może się powtórzyć.

Oba warunki korzystają z jednego przełącznika `TV1`. Jeśli inny wpis zabrania A gry u siebie w tym samym terminie, `hard_search` może testować podzbiory reguł, wyłączając całe wymaganie telewizji jednym przełącznikiem. Reguły ligi pozostają aktywne.

## Od grafu do równań

Przy parzystym N mamy graf pełny K_N. Każda kolejka jest skojarzeniem doskonałym, a rozkład krawędzi na kolejki nazywa się 1-faktoryzacją. Ustalony mecz TV nadaje kolor konkretnej krawędzi. Wybór gospodarza dodatkowo nadaje jej kierunek.

Używamy zmiennych binarnych. Niech `Y(i,j,t)` oznacza mecz w pierwszej rundzie, a `H(i,t)` rolę gospodarza. W poniższych wzorach para jest nieuporządkowana.

- Dla każdej pary granej w pierwszej rundzie obowiązuje $\sum_t Y(i,j,t)=1$.
- Dla każdego klubu w kolejce bez pauzy obowiązuje $\sum_{j\ne i}Y(i,j,t)=1$.
- Jeśli $Y(i,j,t)=1$, to $H(i,t)+H(j,t)=1$.
- Dla pary bezpieczeństwa wymagamy $H(i,t)+H(j,t)\leq 1$. Dla grupy ograniczamy sumę ról przez `max_home`.
- W każdym oknie czterech kolejek przy limicie trzech spotkań wykluczamy cztery mecze u siebie i cztery wyjazdy. Dla K18 zmieniamy szerokość okna.
- Przy nieparzystym N i `allow_byes=true` do równania dla klubu dochodzi pauza. W każdej kolejce pauzuje dokładnie jeden klub, każdy raz na rundę. Pauza nie jest wyjazdem.

Dla 16 drużyn mamy 120 par i 15 kolejek. Daje to 1800 zmiennych dla terminów i 240 zmiennych dom–wyjazd, oprócz zmiennych aktywujących reguły i liczących jakość. Wiosna używa tych samych par i przeciwnych ról. Zakaz jednoczesnego grania u siebie dotyczy całego sezonu, więc w wariancie lustrzanym każda para bezpieczeństwa w parzystej lidze musi mieć przeciwne role.

Serię sprawdzamy przez wszystkie okna długości max_streak + 1, łącznie ze stykiem rund. W K16 przy dwóch rundach odległość jesiennych terminów o różnicy d wynosi min(d, R−d), gdzie R to liczba kolejek jednej rundy. Muszą być rozdzielone również rewanże. W trybie z pauzami długość rundy wynosi N. Pauza przerywa serię i nie tworzy przerwy.

## Wyjaśnienie sprzeczności

Każdy usuwalny wpis danych ma jeden literał aktywacyjny na ID. Testujemy wykonalność z wszystkimi ID. W tej procedurze sprzeczność wymaga wyniku INFEASIBLE pełnego modelu. W K3 i K4 dowód może też wynikać bezpośrednio z warunków koniecznych opisanych poniżej. UNKNOWN pozostaje UNKNOWN. Po dowodzie ponownie sprawdzamy podzbiór zwrócony przez CP-SAT i próbujemy usuwać kolejne ID. Format ligi, lustro i limit serii zawsze pozostają aktywne. K19 wymaga podzbioru właściwego. K20 wymaga, żeby po usunięciu dowolnego jednego ID ze wskazanego konfliktu istniał terminarz. Jeśli zabraknie czasu na redukcję, pozostaje ostatni udowodniony konflikt, potencjalnie większy niż nieredukowalny.

## Jakość

Warunki K5–K8 i L5 są włączane przez scored. Najpierw zapisujemy sprawdzony terminarz. Późniejsze próby poprawy nigdy nie zmieniają statusu na sprzeczność.

W parzystej lidze tylko dwie drużyny mogą grać idealnie naprzemiennie. Dwa zespoły z takim samym ciągiem ról nie mogłyby się spotkać. Stąd jedna runda ma co najmniej N−2 przerwy. Jeżeli jesienią dany zespół ma b przerw, pełny sezon lustrzany ma dla niego 2b + (b mod 2) przerw. Wynika to z nieparzystej długości jesieni i zamiany gospodarzy na wiosnę. Każdy z co najmniej N−2 zespołów z przerwą wnosi więc co najmniej trzy. Osiągnięcie 6 lub 18 dla ośmiu drużyn oraz 14 lub 42 dla szesnastu dowodzi optimum liczby przerw. Narzucone warunki mogą podnieść minimum.

Dla K5 i L5 bez dodatkowych premii K6–K8 zaczynamy od [próby ułożenia koła](../kolejka/planning.py), jeżeli liga jest parzysta i pozwala na serie występujące w tym wzorcu. Każdy klub ma w nim najwyżej jedną przerwę jesienią. Pomijamy próbę, gdy znane role któregoś klubu wymuszają co najmniej dwie. Przy sukcesie osiągamy matematyczne minimum. Przy niepowodzeniu pozostaje pełny model.

W końcowym etapie minimalizujemy nadwyżkę przerw oraz kary za niespełnione warunki K6, K7 i K8. Ich wagi to 5, 10 i 5, w lustrze pomnożone przez trzy. To przybliżenie przy kilku różnych celach, bo prywatne punkty odniesienia jury są nieznane. CP-SAT sprawdza rozwiązania w limicie czasu, bez gwarancji globalnego optimum każdej instancji.

## Dlaczego nie każda porażka jest dowodem

Rozważmy jeden sezon i narzucony budżet 14 przerw. Jeżeli CP-SAT wykaże, że nie da się dotrzymać budżetu, wciąż może istnieć rozwiązanie z 16 przerwami. Podobnie brak wyniku przy jednym wzorcu dom–wyjazd nie wyklucza innych wzorców. Jeśli wstępna próba z limitem przerw zawiedzie, solver może poluzować limit lub przejść do pełnego modelu. Wcześniej zapisany poprawny terminarz pozostaje dostępny.

| Status | Znaczenie w programie |
|---|---|
| `FEASIBLE` | Kontrola `validate` zaakceptowała wszystkie mecze. Jakość może być dalej poprawiana. |
| `INFEASIBLE_PROVEN` | Pełny model lub warunek konieczny wykazał sprzeczność. Przy redukcji konfliktu zapisujemy ostatni potwierdzony zbiór identyfikatorów. |
| `INVALID_INPUT` | Przy nieparzystym N zabrakło zgody na pauzy. |
| `UNKNOWN` | Brak rozstrzygnięcia lub nieobsługiwany tryb zmiany w trakcie sezonu. |

## Jak dodać regułę na przykładzie K15

Warunek `forbidden_match` zabrania spotkania danej pary we wskazanych kolejkach. Można prześledzić jego całą drogę od wejścia do testu.

```json
{"id":"M1","teams":["A","B"],"rounds":[3,10]}
```

1. **Nazwa i przełącznik.** Sprawdź strukturę wpisu w [input_checks.py](../kolejka/input_checks.py). Dodaj nazwę pola w `HARD` w [model.py](../kolejka/model.py). W `Season.add_inputs` każdy wpis dostaje zmienną logiczną `enabled` przypisaną do ID. Wszystkie ograniczenia jednego wpisu podłącz do tej zmiennej. W przeciwnym razie redukcja konfliktu nie będzie mogła ich wyłączyć.
2. **Ograniczenie.** Dla ośmiu drużyn jedna runda ma siedem kolejek. Numery 3 i 10 wskazują ten sam termin pary w dwóch lustrzanych rundach. Dla każdej zakazanej kolejki wykonujemy poniższy kod.

```python
row = self.pair(rule["teams"])
for t in rule["rounds"]:
    model.add(row[(t - 1) % r] == 0).only_enforce_if(enabled)
```

3. **Kontrola.** W [check.py](../check.py) odtwórz z gotowych meczów numery kolejek danej pary. Dla zakazanego terminu zgłoś błąd z kodem K15 i ID wpisu. Kontrola działa bez zmiennych CP-SAT.
4. **Pozostałe ścieżki.** Sprawdź konstrukcje w [planning.py](../kolejka/planning.py), dobór ról i naprawę sezonu. Jeśli metoda nie obsługuje nowego warunku, pomiń ją dla takich danych. Nie publikuj planu naruszającego regułę.
5. **Regresja.** W [test_rules.py](../tests/test_rules.py) test `test_mirror_home_forbidden_and_match_ban` łączy wymuszoną transmisję z zakazem w rewanżu. Uruchom `./run test -k mirror_home_forbidden`. Ten sam test sprawdza wykonalność po usunięciu zakazu.

## Co się dzieje z pierwszym planem

- **K3.** [K3Quality](../kolejka/k3.py) sprawdza na kopiach modelu m.in. oba warianty parowania kolejnych terminów. [bounds.py](../kolejka/bounds.py) uwzględnia role narzucone przez transmisje i dostępność stadionów. [Quality.consider](../kolejka/quality.py) sprawdza wynik i zapisuje lepszy plan. W razie osiągnięcia dolnej granicy można zakończyć pracę.
- **K4.** Dla nieparzystej ligi [matchings.py](../kolejka/matchings.py) reprezentuje pauzę jako grę z dodatkowym klubem. Przy krótkich listach terminów [matching_dp.py](../kolejka/matching_dp.py) buduje graf dopuszczalnych skojarzeń każdej kolejki. Wagi podpowiadają daty. Przed zapisem program sprawdza pokrycie par, przydziela gospodarzy i weryfikuje pełny plan. Jeśli próba zawiedzie, nadal można uruchomić CP-SAT. Szczególnie trudne układy dat mogą wyczerpać budżet czasu.
- **K23.** [repair](../kolejka/repairs.py) zachowuje rozegrane mecze z `previous_schedule`. Koszt jednej pary wynosi jeden, jeżeli zmieniła się kolejka, gospodarz lub obie te rzeczy. Najpierw można sprawdzić [same zmiany gospodarzy](../kolejka/host_changes.py), potem [zamiany terminów](../kolejka/trades.py) i szerszy model naprawy. Kontrola zachowuje także historie serii na granicy rozegranych i przyszłych kolejek.

## Porządek faz K3 przy próbie minimum

[Model pierwszego planu](../kolejka/k3.py) może szukać terminarza z najwyżej jedną przerwą jesienią na klub. Rozpatrujemy tu wyłącznie wariant, w którym liczba klubów jest podzielna przez cztery. Łączymy kolejki w bloki po dwie, pozostawiając jedną kolejkę na początku albo na końcu. Wewnątrz bloku każdy klub gra naprzemiennie. Na każdej granicy bloków dokładnie dwa kluby mają przerwę.

**Faza** to rola w kolejce nieparzystej i odwrócona rola w parzystej. Przerwa zmienia fazę. W każdej kolejce grają ze sobą kluby o przeciwnych fazach.

**Ranga** klubu oznacza liczbę kolejek jesieni, w których jego faza różni się od fazy w środkowej kolejce. W przykładzie dla ośmiu klubów i pojedynczej kolejki na końcu mamy cztery bloki. Środkowa kolejka 4 należy do drugiego bloku.

| Fazy w kolejkach 1–7 | Ranga | Kolejki o fazie innej niż w kolejce 4 |
|---|---:|---|
| 00 00 00 0 | 0 | brak |
| 00 00 00 1 | 1 | 7 |
| 11 00 00 0 | 2 | 1 i 2 |
| 00 00 11 1 | 3 | 5, 6 i 7 |

Pozostałe cztery kluby mają odwrócone fazy. W szczególności klub rangi 1 w tabeli musi spotkać klub rangi 0 w kolejce 7. Poniżej wyprowadzamy regułę, która daje tę informację również dla większych lig.

### Dlaczego większa ranga wyznacza termin meczu

1. Dzielimy kluby według fazy w środkowej kolejce na dwie grupy po $m=n/2$ klubów. Na każdej granicy jeden klub każdej grupy zmienia fazę. Wynika to z bilansu gospodarzy i z tego, że idąc od środka, żaden klub nie może zmienić fazy drugi raz. W każdej grupie zostaje jeden klub bez zmiany.
2. Jeśli $n=4q$, po jednej stronie środkowego bloku są pełne bloki dające rangi $2,4,\ldots,2q-2$. Po drugiej stronie pojedyncza kolejka daje z pełnymi blokami rangi $1,3,\ldots,2q-1$. Po dodaniu zera każda grupa ma dokładnie po jednym klubie każdej rangi od 0 do $m-1$.
3. Dwa kluby z tej samej grupy mogą się spotkać tylko wtedy, gdy dokładnie jeden zmienił fazę względem środka. W grupie jest $m(m-1)/2$ spotkań. To dokładnie suma rang jej klubów. Wszystkie wystąpienia zmienionej fazy muszą więc przypadać na spotkania wewnątrz grupy. W meczu między grupami oba kluby zachowują fazę ze środka.
4. W każdej grupie klub o randze $m-1$ rozgrywa wszystkie swoje mecze wewnętrzne ze zmienioną fazą. Jego rywale zachowują wtedy fazę ze środka. Po usunięciu tego klubu pozostałym nadal trzeba przypisać wszystkie wystąpienia zmienionej fazy. Powtarzając argument, otrzymujemy regułę dla każdej pary. Zmienioną fazę ma klub o wyższej randze.

[constrain_phase_order](../kolejka/k3.py) wprowadza dla każdej pary jeden bit porównujący rangi. Jeśli mecz odbywa się w danej kolejce i klub ma zmienioną fazę, bit musi wskazać ten klub. Przy remisie kierunek jest dowolny, bo równe rangi należą do różnych grup. Gdy próba minimum się nie uda, solver usuwa te warunki razem z kopią modelu. Nie wykorzystuje ich do zgłoszenia sprzeczności całego zadania.

[Powrót do instrukcji](../README.md) · [Testy](TESTY.md) · [Literatura](Literatura.md)
