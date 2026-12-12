# Model terminarza

W [planning.py](../solver/planning.py) funkcja `solve(data, seconds, on_result)` wybiera sposób pracy. Przy zmianach w trakcie sezonu wywołuje `repair`. Przy układaniu nowego sezonu wywołuje `schedule_season`. Program zaczyna od statusu `UNKNOWN`. Po znalezieniu rozwiązania sprawdza je w [check.py](../check.py) i przekazuje do zapisu.

## Przykład od danych do modelu CP-SAT

Załóżmy, że A i B to pierwsze dwa kluby na liście, a transmisja wymaga, żeby A przyjął B w trzeciej kolejce pierwszej rundy.

```json
{"id": "TV1", "teams": ["A", "B"], "round": 3, "home": "A"}
```

[Season.add_inputs](../solver/model.py#L69) zamienia nazwy na indeksy, a numer kolejki z pliku na indeks liczony od zera. Poniżej ten sam wpis po podstawieniu wartości. Każda zmienna logiczna ma wartość 0 albo 1.

```python
enabled = season.gates["TV1"]
season.model.add(season.meet[0, 1][2] == 1).only_enforce_if(enabled)
season.model.add(season.h[0][2] == 1).only_enforce_if(enabled)
```

Pierwszy warunek ustala termin meczu. Drugi wybiera gospodarza. Z reguł ligi wynika już, że B gra na wyjeździe, oba kluby mają zajęty termin, a w pozostałych kolejkach tej rundy para A–B nie może się powtórzyć.

Oba warunki korzystają z jednego przełącznika `TV1`. Jeśli inny wpis zabrania A gry u siebie w tym samym terminie, `hard_search` może testować podzbiory reguł, wyłączając całe wymaganie telewizji jednym przełącznikiem. Reguły ligi pozostają aktywne.

## Kolejność obliczeń

1. **Nowy sezon.** W K3 i K4 sprawdzamy proste warunki konieczne. Przykładowo, jeśli dziesięć kolejek wymaga dziesięciu różnych pauzujących klubów, a dostępnych jest dziewięć, mamy dowód sprzeczności. Gdy takiego dowodu brak, próbujemy szybko zbudować terminarz.
2. **Pierwszy plan.** W K3 możemy zacząć od limitów przerw wyliczonych z narzuconych ról. W K4 przy niewielu możliwych datach liczymy skojarzenia w każdej kolejce. Z tych obliczeń wynikają wykluczenia i implikacje między meczami. Szczegóły opisują [okna przerw K3](../reports/k3-windows.md) i [wybór terminów K4](../reports/k4-dates.md).
3. **Pełny model.** Jeśli ograniczone próby nie dają planu, `hard_search` rozwiązuje model z warunkami twardymi. Po dowodzie sprzeczności szuka mniejszego zestawu kolidujących reguł. Po znalezieniu terminarza `Quality` może szukać poprawy do wyczerpania czasu.
4. **Zmiana w trakcie sezonu.** K23 ma osobną ścieżkę. Ustalamy, których kolejek dotyczy zmiana, sprawdzamy nowe daty i gospodarzy, a następnie dopuszczamy szersze zmiany w przyszłych kolejkach. Koszt jednego meczu wynosi 1, gdy zmienił się termin, gospodarz lub obie te rzeczy. [Przykład z zamkniętym stadionem](../reports/k23-streaks.md) pokazuje, jak historia ogranicza wybór rywala.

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

Dla K5 i L5 bez dodatkowych premii K6–K8 zaczynamy od [próby ułożenia koła](../solver/planning.py#L123), jeżeli liga jest parzysta i pozwala na serie występujące w tym wzorcu. Każdy klub ma w nim najwyżej jedną przerwę jesienią. Pomijamy próbę, gdy znane role któregoś klubu wymuszają co najmniej dwie. Przy sukcesie osiągamy matematyczne minimum. Przy niepowodzeniu pozostaje pełny model.

W K3 granicę może podwyższyć bilans gospodarzy w kolejnych terminach. [Opis przepływu](../solver/README.md#kiedy-można-skończyć-optymalizację-k3) pokazuje, jak policzyć ten efekt bez wyznaczania wszystkich meczów.

Najpierw próbujemy osiągnąć wszystkie oceniane cele. Dla dużych lig solver może najpierw spróbować wzorca z przerwami co drugą kolejkę. Potem zwalnia to ograniczenie. Następnie testujemy parzyste pułapy liczby przerw. Na styku dwóch kolejek liczba sekwencji dom–dom równa się liczbie wyjazd–wyjazd. Dzięki temu dla 16 zespołów w jednej rundzie sprawdzamy 14, 16, 18 i kolejne parzyste wartości. Dla każdego klubu rozróżniamy brak przerw i nadwyżkę ponad pierwszą przerwę. Przy pułapie 16 łączna nadwyżka względem 14 nie może przekroczyć dwóch. To dodatkowe ograniczenie bardzo skraca przeszukiwanie. Wynik negatywny próby osiągnięcia pułapu nigdy nie służy do stwierdzenia, że terminarz nie istnieje.

W końcowym etapie minimalizujemy nadwyżkę przerw oraz kary za niespełnione warunki K6, K7 i K8. Ich wagi to 5, 10 i 5, w lustrze pomnożone przez trzy. To przybliżenie przy kilku różnych celach, bo prywatne punkty odniesienia jury są nieznane. CP-SAT sprawdza rozwiązania w limicie czasu, bez gwarancji globalnego optimum każdej instancji.

## Dlaczego nie każda porażka jest dowodem

Rozważmy jeden sezon i narzucony budżet 14 przerw. Jeżeli CP-SAT wykaże, że nie da się dotrzymać budżetu, wciąż może istnieć rozwiązanie z 16 przerwami. Podobnie brak wyniku przy jednym wzorcu dom–wyjazd nie wyklucza innych wzorców. Jeśli wstępna próba z limitem przerw zawiedzie, solver może poluzować limit lub przejść do pełnego modelu. Wcześniej zapisany poprawny terminarz pozostaje dostępny.

| Status | Znaczenie w programie |
|---|---|
| `FEASIBLE` | Kontrola `validate` zaakceptowała wszystkie mecze. Jakość może być dalej poprawiana. |
| `INFEASIBLE_PROVEN` | Pełny model lub warunek konieczny wykazał sprzeczność. Przy redukcji konfliktu zapisujemy ostatni potwierdzony zbiór identyfikatorów. |
| `INVALID_INPUT` | Przy nieparzystym N zabrakło zgody na pauzy. |
| `UNKNOWN` | Brak rozstrzygnięcia lub nieobsługiwany tryb zmiany w trakcie sezonu. |

## Budżet czasu i uwagi implementacyjne

CLI na początku zapisuje `UNKNOWN`. Kolejne wyniki zapisuje do pliku tymczasowego w tym samym katalogu i podmienia go przez `os.replace`. Wyszukiwanie z założeniami działa jednowątkowo. Ostatnia próba poprawy może użyć dwóch wątków. Panel ma budżet 2 lub 5 s i osobne 1,5 s na poszukiwanie korekty. Ta różnica może wpływać na liczbę przerw w panelu względem CLI.

W [server.py](../server.py) funkcja `suggest_pick` na próbę pomija jeden wybór TV z konfliktu. Z kolejnego pełnego terminarza odczytuje propozycję dla tej samej pary. Sprawdza ją po przywróceniu zmodyfikowanego wpisu. Spośród znalezionych opcji preferuje zachowanie gospodarza, a następnie mniejsze przesunięcie terminu.

[Dalsza lektura](Literatura.md) · [Dowody i testy](TESTY.md) · [Powrót](../README.md)

## Etap 2

W ligach nieparzystych ocenianych wyłącznie w K4 przed wyszukiwaniem sprawdzamy konieczny warunek wykonalności. W grafie dwudzielnym po lewej są kolejki pierwszej rundy, po prawej kluby. Krawędź wskazuje możliwą pauzę. Gdy transmisja lub obowiązek gry u siebie wymaga obecności klubu, usuwamy krawędź i zapamiętujemy ID warunku. Rewanż ma te same pauzy, więc wystarczy jedna runda.

Funkcja `bye_conflict` próbuje przydzielić każdej kolejce inny klub, w razie potrzeby przesuwając już wybrane pauzy po ścieżce powiększającej. Jeśli próba się nie uda, osiągalne kolejki mają mniej dostępnych klubów niż wynosi liczba tych kolejek. Z twierdzenia Halla wynika, że nie istnieje przydział pauz, a więc również żaden terminarz. Zwracamy ID blokujące wyjście poza ten zbiór klubów. Wystarczają do dowodu i mogą zawierać nadmiarowe reguły. Dla K19 i K20 pozostaje pełne wyszukiwanie rdzenia. Znalezienie skojarzenia pozwala jedynie przejść do dalszego wyszukiwania.

Jeżeli klub nie może gościć w obu lustrzanych terminach, musi wtedy pauzować. Gdy w kolejce z N klubami dostępnych jest dokładnie h = ⌊N/2⌋ gospodarzy, każdy z nich musi grać. Mniejsza liczba gospodarzy dowodzi sprzeczności.

Funkcja `group_conflict` wybiera jako grupę kluby poza transmisjami jednej kolejki. Sprawdza też grupy klubów z najwyżej k kolejkami w TV dla każdego występującego progu k. Dzięki temu może wykryć sprzeczność nawet wtedy, gdy część spotkań wewnętrznych grupy ma narzucone transmisje. Liczba transmisji służy wyłącznie do wyboru grupy. Dla każdej kolejki t funkcja liczy mecze TV poza grupą, oznaczając ich liczbę przez c(t). Dla grupy m klubów zostaje h − c(t) miejsc na mecze. Każdy mecz wewnętrzny pozwala obsłużyć jednego dodatkowego członka grupy. W całej rundzie grupa ma dokładnie m pauz. Potrzeba więc co najmniej ∑ max(0, m − h + c(t)) − m spotkań wewnętrznych. Wynik większy niż m(m−1)/2 dowodzi sprzeczności. Liczymy pierwszą rundę, uwzględniając także wymagania lustrzanych rewanżów.

W K3 program najpierw próbuje przypisać kluby do pozycji w terminarzu kołowym. W kolejce t spotykają się pozycje t+d i t−d modulo długość rundy. Przy parzystej liczbie drużyn pozycja t gra z klubem nieruchomym. W K4 pozycja t pauzuje w obu rundach. Reguły TV i stadionów ograniczają dopuszczalne przypisania. Każdy znaleziony terminarz sprawdza jeszcze `check.py`.

W nieparzystej lidze [odd_positions](../solver/circle.py#L414) ogranicza pozycje klubów w kole jeszcze przed budową zmiennych CP-SAT. Dla każdej spójnej składowej grafu transmisji sprawdzamy kolejno możliwe pozycje jednego klubu. Każda krawędź TV wyznacza pozycję drugiego końca jednoznacznie. Odrzucamy sprzeczne cykle, powtórzenie pozycji oraz ustawienia, które nie spełniają znanych ról w żadnym z dwóch kierunków gry. Pozycja o numerze kolejki oznacza pauzę w obu rundach. Następnie CP-SAT uzgadnia pozycje pomiędzy składowymi i wybiera wspólny kierunek dla wszystkich klubów. [Przykład i pomiary](../reports/k4-v54.md) pokazują, kiedy to przyspiesza obliczenia.

W parzystej lidze K3 od 16 do 24 klubów z najwyżej czterema dostępnymi datami na parę średnio [osobny model terminów](../solver/even_dates.py) może wybrać skojarzenia przed przydziałem gospodarzy. Obsługuje zakazy dat, transmisje i ograniczenia stadionowe. Na przykład jeśli A musi grać u siebie w kolejce 1, a B nie może grać u siebie w rewanżu tej kolejki, oba kluby potrzebują roli gospodarza w kolejce 1. Wykluczamy więc ich bezpośredni mecz w tej kolejce.

Jeśli liga ma co najmniej 20 klubów i po zakazach par pozostaje średnio ponad trzy terminy na mecz, najpierw [ważymy skojarzenia](../solver/matchings.py) jak w K4. Każda kolejka podaje, jak często dana para występuje w jej skojarzeniach. Jeżeli para ma duży udział w innych kolejkach, obniżamy jej wagę w bieżącej. Przy udziale powyżej połowy dla każdego meczu w pewnej kolejce wybieramy te daty. Dwa mecze jednego klubu w tej samej kolejce nie mogą jednocześnie przekroczyć połowy, bo żadne skojarzenie nie zawiera obu. Jeśli wagi nie rozstrzygną wszystkich par, CP-SAT otrzymuje pełne listy dopuszczalnych terminów bez decyzji z tego etapu. [Porównanie z wersją bez ważenia](../reports/k3-v65.md) pokazuje też przypadki, gdzie straciliśmy plan w limicie.

Na tę konstrukcję przeznaczamy do 25% pozostałego czasu, maksymalnie 3,5 s. Z tego do 0,75 s zajmuje wybór gospodarzy z minimalizacją przerw. Jeśli brakuje wyniku, pozostały czas tej próby można wykorzystać na znalezienie dowolnych poprawnych ról. Brak planu dla wybranych dat pozostawia otwartą możliwość rozwiązania pełnego modelu. [Porównanie pierwszych planów](../reports/k3-v64.md) obejmuje też próby zakończone bez wyniku.

W pełnym modelu K3 o kolejności prób decyduje [solve_k3](../solver/planning.py#L216). Przy wielu ustalonych parach może zacząć od bezpośredniej minimalizacji. Gdy liga liczy co najmniej 16 klubów i pozostaje ponad 7 sekund, program bez pierwszego planu próbuje zbudować [wzorzec z minimalną liczbą przerw](../reports/k3-v49.md). Zwykle dostaje na to 1,45 s. Dla 20 klubów przy co najmniej 15 s zapasu i od 1 do 40 różnych par TV bez innych ograniczeń z listy HARD przeznaczamy na pierwszą próbę 2,5 s. Jeśli pierwszy układ wyczerpie czas, drugi może wykorzystać resztę wspólnego limitu 4 s. [Pomiary v75](../reports/v75.md) obejmują też ligi z niewielką liczbą transmisji. Dla co najmniej 24 klubów przydzielamy 25% pozostałego czasu, najwyżej 4,5 s, jeśli nie ma zakazów dat dla par albo TV ustala średnio co najmniej trzech rywali na klub. Każdą parę liczymy raz, nawet gdy TV obejmuje też rewanż. [Porównanie budżetów](../reports/k3-v53.md) pokazuje wpływ na czas pierwszego zapisu i koszt końcowy. Po nieudanej próbie minimum solver może dopuścić drugą przerwę jesienią u części klubów.

Jeśli koło lub podział na grupy dostarczył już poprawny plan K3, zapisujemy go od razu. Osiągnięcie dolnej granicy kończy pracę także wtedy, gdy wystarczyła do tego sama zmiana gospodarzy. Gdy plan jest droższy i spośród dodatkowych ograniczeń HARD występują co najwyżej transmisje, uruchamiamy tę samą próbę minimum z możliwością zmiany par w kolejkach. Obowiązują te same progi liczby klubów i czasu. Zapisany wcześniej terminarz pozostaje dostępny podczas poszukiwań. [Porównanie v72](../reports/k3-v72.md) podaje pierwszy i ostatni koszt.

Próba minimum ma dwa warianty. Pierwszy łączy kolejki 1–2, 3–4 i tak dalej. Drugi pozostawia pierwszą kolejkę osobno, a potem łączy 2–3, 4–5 i tak dalej. Zwykle obie próby dzielą jeden limit. Przy co najmniej 24 klubach i co najmniej 15 s zapasu możemy przyznać drugiemu układowi do 2,8 s więcej, jeśli pierwszy skończył się wynikiem UNKNOWN. Oba warianty łącznie dostają wtedy najwyżej 40% pozostałego czasu. Dotyczy to lig z transmisjami obejmującymi od jednej do dwukrotności liczby klubów różnych par i bez innych reguł z listy HARD. [Wyniki porównania](../reports/k3-v68.md) uwzględniają również opóźnienie pierwszego zapisu.

Dla 24 klubów z mniej niż 36 parami wyznaczonymi przez TV, bez zakazów terminów dla par i z ponad 7 s do końca, druga przerwa jest początkowo dostępna tylko dla 4 klubów. Pierwszeństwo mają kluby z powtarzającymi się rolami na obu końcach rundy. Potem wybieramy kluby z najmniejszą liczbą wymuszonych przerw, a przy remisie z najmniejszą liczbą znanych ról. Kolejne próby dopuszczają drugą przerwę u 6, potem 12 klubów, o ile pozwala na to pozostały czas. Jeżeli z bilansu końców wynika większa liczba, podnosimy domyślny limit 6 do tej liczby i pomijamy próby z za małym limitem. Każda próba pracuje na kopii pełnego modelu. Po pierwszym sukcesie zapisujemy sprawdzony plan i przechodzimy do poprawiania. [Porównanie pierwszych i końcowych wyników](../reports/k3-v58.md) pokazuje też, dlaczego przy zakazach terminów pomijamy próbę z 4 klubami.

W próbach z indywidualnymi limitami przerw program wykorzystuje znane role. Kod sprowadza ustalone role z wiosny do jesieni, odwracając gospodarzy. Następnie dla każdej ustalonej roli oblicza parzystość sumy indeksu kolejki i wskaźnika gry u siebie. Przy idealnej naprzemienności ta wartość jest stała. Każda zmiana między kolejnymi obserwacjami wymusza co najmniej jedną przerwę. Próby jakości dopuszczają co najmniej tyle przerw dla tego klubu. Po niepowodzeniu program wraca do pełnego problemu bez dodatkowych limitów.

W dłuższej próbie `bounded_start` zaczyna od limitu jednej przerwy na klub. Jeżeli po uwzględnieniu stałych ról część klubów ma wymuszone przerwy, a część nie, program przy dostatecznym zapasie czasu sprawdza pośredni wariant. Klubom bez wymuszonych przerw pozostawia limit jednej, pozostałym pozwala na dwie. Gdy zostaje przynajmniej 1,95 s i co najmniej dwa kluby mają dokładnie jedną wymuszoną przerwę, przed tym wariantem sprawdza jeszcze ściślejszy podział. Kluby z parzystym indeksem od zera w danych wejściowych dostają limit jednej, pozostałe zachowują limit wariantu pośredniego. To deterministyczny sposób podziału, więc zmiana kolejności klubów może zmienić wynik. Program pomija powtórzenia i przeznacza na tę próbę do 23% pozostałego czasu startu. Każdy z tych limitów podnosi w razie potrzeby do indywidualnej dolnej granicy. Następnie próbuje dwóch dla wszystkich, a jeśli próba skończy się przed czasem, dopuszcza trzy. Przy krótkim budżecie pomija pierwszą, najbardziej restrykcyjną próbę. Każdy model korzysta z jednego wątku i stałego ziarna. Granice czasu mogą zmieniać to, która próba zdąży znaleźć rozwiązanie.

W K23 program najpierw odwraca tylko pary, którym dotychczasowy gospodarz jest zabroniony lub przeciwnik musi zagrać w domu. Każda taka para i tak wymaga zmiany. Jeśli walidacja całego sezonu się uda, naprawa osiąga minimum zmian.

Gdy zmiany TV dotyczą dwóch lub trzech kolejek, program próbuje włączyć dodatkową kolejkę, by skrócić cykl przenoszonych spotkań. Mecze tworzą graf, a każdy termin jest kolorem krawędzi. W lidze nieparzystej pauza jest krawędzią do dodatkowego wierzchołka i ma koszt zero. Przegląd odrzuca m.in. zabronione terminy, mecze dwóch obowiązkowych gospodarzy i pauzy klubów zobowiązanych do gry u siebie. Odstęp od nieruchomego spotkania wyklucza terminy już na początku. Dla dwóch ruchomych par przegląd wyklucza kolidujące terminy już przy wyborze pierwszej z nich.

Każdy mecz zajmuje cztery bity jednej liczby. Najmłodszy bit w grupie odpowiada starej dacie. Pozostałe oznaczają alternatywne terminy. Po wyborze daty jedna maska usuwa pozostałe terminy tego meczu, kolizje obu zespołów i naruszenia odstępów. Dodanie czterech przesuniętych i zamaskowanych kopii liczby daje jednocześnie liczbę dostępnych terminów każdego spotkania. Wynik wynosi od 0 do 4, więc mieści się w czterech bitach bez przeniesienia do sąsiedniej grupy. Najpierw rozpatrujemy mecz o najmniejszej liczbie opcji, przy remisie preferujemy wymuszone przeniesienie. Limit 3000 węzłów na dodatkową kolejkę i wspólny limit czasu oznaczają, że nie zawsze sprawdzimy wszystkie układy.

Dla każdego znalezionego przydziału liczymy sumę zbiorów par przeniesionych i par, które przy pierwotnej dacie muszą zmienić gospodarza ze względu na dostępność stadionu lub transmisję. Liczność tej sumy to dolna granica kosztu przydziału. Pomijamy powtórzenia i układy, których granica osiąga lub przekracza koszt najlepszego sprawdzonego planu. Pierwszą odpowiedź publikujemy po porównaniu pozostałych konkurencyjnych przydziałów w dostępnym czasie.

Przed budową pełnego modelu funkcja `orient_plan` rozwiązuje mniejszy problem. Przy ustalonych terminach dla każdej pary wystarczy jedna zmienna logiczna opisująca zachowanie gospodarza. Rola drugiego klubu jest jej negacją. Pauza przerywa serię. Model uwzględnia rozegrane mecze, ustalenia TV, stadiony, bezpieczeństwo i długość serii. Minimalizuje tylko odwrócenia gospodarza w parach bez zmiany daty. Koszt przeniesionych spotkań jest już znany i każdą taką parę liczymy raz. Przed zapisem `check.py` sprawdza cały sezon, również ograniczenia dat i odstępów. Odrzucenie planu terminów nie jest dowodem sprzeczności. Pełny model nadal może znaleźć rozwiązanie z innym przydziałem spotkań.

W dużej lidze program może też odblokować po jednej dodatkowej kolejce albo spotkania klubów z nowych transmisji we wszystkich przyszłych kolejkach. Ostatnie wyszukiwanie obejmuje całą pozostałą część sezonu. Gdy istnieje sprawdzony wynik, solver szuka wyłącznie lepszego. Dowód niewykonalności w takiej próbie potwierdza optymalność dotychczasowego wyniku. Sprzeczność całej ligi można zgłosić tylko po sprawdzeniu pełnego modelu bez limitu kosztu. Limity czasu i wielowątkowa optymalizacja mogą powodować różnice wyników między uruchomieniami.

## K3 przy wielu transmisjach i przestawionych kolejkach

Przed próbami z limitami przerw program może odtworzyć układ kołowy z dat transmisji. W tej konstrukcji kolejność kolejek jest dowolna. Solver korzysta wyłącznie z danych wejściowych. Dla parzystej liczby klubów przyjmujemy $r=n-1$ i sprowadzamy rewanże do pierwszej rundy z zamianą gospodarzy.

1. Wybieramy kandydata na nieruchomy klub. Pozostałe mają różne pozycje $x_i$ modulo $r$. W kolejce o środku $c$ każda para ruchomych klubów spełnia $x_i+x_j=2c$ modulo $r$. Przeciwnik nieruchomego klubu stoi na $c$.
2. Dwie transmisje w jednej kolejce eliminują nieznany środek. Przykładowo dla par A–B i C–D dostajemy $x_A+x_B-x_C-x_D=0$ modulo $r$. Przy meczu z nieruchomym klubem wstawiamy dwukrotność pozycji przeciwnika.
3. Ustalamy początek koła i rozwiązujemy układ eliminacją Gaussa. Dla 16 klubów pracujemy osobno modulo 3 i 5, a wyniki łączymy chińskim twierdzeniem o resztach. Gdy zostaje jedna swobodna współrzędna, normalizujemy ją do 1. Sprawdzamy różność pozycji i odtwarzamy środki kolejek. Jedną kolejkę bez transmisji można uzupełnić przez wykluczenie.
4. Sprawdzamy odwracalne skale, przesunięcia i dwa warianty gospodarza przy nieruchomym klubie. Każdy przyjęty terminarz przechodzi pełną walidację. Z rozpatrzonych poprawnych planów zachowujemy ten z najmniejszą liczbą przerw.

W `construct_schedule` próba `permuted_circle` dostaje do 250 ms. Działa tylko dla określonej rodziny terminarzy. Jeśli równań jest za mało, nie uda się przypisać ról lub skończy się czas bez wyniku, solver wraca do pełnego modelu CP-SAT. Rekonstrukcja nie służy do dowodzenia sprzeczności ani globalnej optymalności.

## Cel pierwszego wyszukiwania przy wielu ustalonych parach

Jeżeli transmisje wyznaczają co najmniej połowę wszystkich nieuporządkowanych par w K3, `bounded_start` dodaje do każdego modelu z limitami cel minimalizacji sumy przerw w całym sezonie. Liczymy parę tylko raz, nawet gdy TV ustala obie rundy. Parametr `stop_after_first_solution` kończy wyszukiwanie po pierwszym poprawnym rozwiązaniu. CP-SAT zna więc koszt w trakcie podejmowania decyzji, a zapis planu nie czeka na dowód optymalności. Próg połowy to wybór empiryczny. Przy nielicznych transmisjach wersja z celem częściej wydłużała wyszukiwanie przy niewielkiej zmianie jakości.

Dolna granica przerw wykorzystuje też transmisje bez wskazanego gospodarza. Jeśli na przykład A gra z B wiosną, a stadion A jest wtedy zamknięty, zespół B musi grać w domu. Jesienią w tej samej kolejce gospodarzem jest A. Po sprowadzeniu reguł do jesieni uzupełniamy przeciwną rolę drugiego zespołu i dopiero wtedy liczymy wymuszone zmiany fazy. Sprzeczne wymagania rozstrzyga pełny model.

## Naprzemienne role w długim przedziale kolejek

W K3 dla co najmniej 16 klubów, liczby klubów podzielnej przez cztery i co najmniej jednej czwartej par ustalonych przez TV, solver sprawdza dodatkowy model. Zaczyna tylko wtedy, gdy pozostało co najmniej 1,5 s na pierwszy plan.

Szukamy $n/2$ kolejnych terminów jesieni, w których każdy klub może grać na przemian u siebie i na wyjeździe. Przy tym założeniu każdy klub ma stałą fazę w całym przedziale. Wymuszone role ustalają część faz, a każda transmisja łączy kluby o przeciwnych fazach. Kolorujemy graf transmisji, zaczynając od znanych faz. Próbujemy pierwszego przedziału, w którym wszystkie kluby dostają spójne kolory, po połowie każdego koloru.

Każdy zespół ma dokładnie $n/2$ możliwych rywali i tyle samo terminów w przedziale. Ponieważ nie wolno grać dwukrotnie z tym samym rywalem, wszystkie mecze między grupami muszą się odbyć w tym przedziale. Pozostałe kolejki służą spotkaniom wewnątrz grup. W kopii pełnego modelu ustalamy role w przedziale i wymagamy jednego spotkania dla każdej pary międzygrupowej. Poza przedziałem, z pominięciem jego granic, próbujemy uzyskać co najwyżej jedną przerwę na klub i łącznie co najwyżej $n-4$. W całej jesieni limit wynosi dwie przerwy na klub lub więcej, jeżeli wymuszają to ustalone role.

To próba znalezienia dobrego pierwszego rozwiązania. Podział i limity są lokalne dla kopii modelu. Po niepowodzeniu lub przekroczeniu budżetu (22% czasu pozostałego na start, maksymalnie 0,45 s) solver przechodzi do standardowych prób.

## Dolna granica liczby przeniesień w K23

Jeśli nowe transmisje dotyczą od czterech do sześciu przyszłych kolejek, program może przed budową pełnego modelu rozwiązać mniejszy problem. Do zbioru kolejek należą stare i nowe daty przenoszonych par. Poza tym zbiorem terminy są na razie stałe. Model dostaje do 6% pozostałego czasu, maksymalnie 0,35 s, przy zapasie ponad dwóch sekund.

Każda para w tym zbiorze musi dostać dokładnie jeden termin. W każdej kolejce klub ma jeden mecz albo pauzę. Pauzować może tylko klub, który miał już pauzę w rozpatrywanym zbiorze, a liczba pauz w każdej kolejce nieparzystej ligi wynosi jeden. Uwzględniamy stare i nowe transmisje, zakazy spotkań, odstępy oraz konieczne warunki wynikające z dostępności stadionów.

Zmienna $y_{p,t}$ mówi, czy para $p$ spotka się w terminie $t$. Jeśli $t_p$ oznacza pierwotną datę, minimalizujemy sumę $1-y_{p,t_p}$ po parach. Każde przeniesienie kosztuje co najmniej jedną zmianę, niezależnie od gospodarza. Koszt z modelu terminów jest więc dolną granicą kosztu pełnej naprawy przy ustalonych datach poza zbiorem.

Po dowodzie optymalności terminów procedura `orient_plan` wybiera gospodarzy. Jeśli zwalidowany plan osiąga tę samą granicę, publikujemy go i pomijamy powtórne szukanie w tym samym zbiorze. Nadal sprawdzamy zmiany w innych kolejkach. Gdy nie uzyskamy takiego planu, pozostaje standardowa ścieżka CP-SAT. Tylko pełny model może dowodzić braku naprawy w całym sezonie.

## Zapasowa naprawa w K23

Dla sześciu zmienionych kolejek i co najmniej 20 klubów model dat wykorzystuje relaksację liniową CP-SAT. Solver może zwrócić kompletny przydział dat przed udowodnieniem optymalności. Wtedy osobno odczytujemy dolną granicę kosztu z `best_objective_bound`. Koszt znalezionego przydziału może być wyższy.

Po wyborze gospodarzy i walidacji całego sezonu mamy dwie możliwości. Plan o koszcie równym granicy publikujemy od razu. Droższy plan zachowujemy w pamięci na czas pierwszego wyszukiwania obejmującego jednocześnie terminy i gospodarzy. Jeśli otrzymamy droższą propozycję albo skończy się czas tej próby, publikujemy zachowany plan. Ta druga reguła dotyczy również czterech i pięciu kolejek, gdy wybranie gospodarzy kosztuje dodatkowe zmiany. Przed rozpoczęciem szukania w kolejnych terminach mamy już zapisany najlepszy dotychczasowy wynik, o ile znaleziono poprawny plan.

## K23 z dodatkową kolejką

Jeśli nowe transmisje dotyczą sześciu przyszłych kolejek w lidze liczącej co najmniej 20 klubów i mamy poprawną odpowiedź o koszcie B, kolejno dołączamy do tych sześciu po jednej dodatkowej kolejce. W każdej próbie model dat wymaga ściśle mniej niż B przeniesień. To warunek konieczny poprawy, bo każda przeniesiona para kosztuje jedną zmianę, a odwrócenie gospodarzy przy tym samym terminie może tylko zwiększyć koszt.

Każdy przydział dat wymaga jeszcze wyboru gospodarzy. Publikujemy wyłącznie lepszą odpowiedź po walidacji całego sezonu. Limit jednej próby dat wynosi 0,15 s w ramach wspólnego budżetu do 2,3 s. Brak wyniku nie wyklucza lepszej naprawy. Po próbach z siódmą kolejką pozostaje wyszukiwanie obejmujące pozostałe daty.

## Naprawa dużej liczby kolejek w K23

Od siedmiu zmienionych kolejek model dat dostaje do 18% pozostałego czasu, maksymalnie 1,05 s. Obejmuje wszystkie stare i nowe terminy par z nowych transmisji, o ile dotyczą wyłącznie przyszłych kolejek. Poza tym oknem pary zachowują daty. Dla 7–9 kolejek wykorzystujemy relaksację liniową, a od 10 kolejek narzucamy kolejność decyzji CP-SAT przez `FIXED_SEARCH`. Przy kolejnych zmiennych kosztu w kolejności z poprzedniego terminarza solver próbuje najpierw wartości zero, czyli zachowania spotkania w jego dotychczasowym terminie. W razie konfliktu nadal może wycofać decyzję.

Po ustaleniu dat wybieramy gospodarzy i walidujemy cały sezon. Wcześniejsza procedura z planem zapasowym nadal obowiązuje. Stała kolejność decyzji w modelu dat nie gwarantuje identycznego wyniku całego programu. Wpływ mają limit czasu i równoległe wyszukiwanie na końcu.

## K4 przy kilku dozwolonych terminach na parę

### Jak znaleźć prawdopodobne terminy pauz?

[Algorytm wyboru pauz](../solver/bye_dates.py) korzysta z zakazów spotkań par. Niech $k$ oznacza długość najdłuższej listy dozwolonych terminów. Wyobraźmy sobie $k$ terminarzy, które razem wykorzystują każdą dozwoloną datę każdej pary co najmniej raz. Dla każdego klubu w każdej kolejce rezerwujemy $k$ miejsc. Każdy dozwolony rywal zajmuje jedno miejsce.

Dla $k=4$ klub mający czterech dozwolonych rywali w danej kolejce wykorzystuje wszystkie cztery miejsca. W takim pokryciu nie może wtedy pauzować. Jeśli rywali jest pięciu, rezygnujemy z tej próby. Indywidualny terminarz nadal może istnieć.

Jeżeli A i B mogą zagrać w trzech terminach, do czterech planów brakuje jednego wystąpienia tego meczu. Gdy oba kluby mają wspólne wolne miejsce tylko w kolejce 7, zajmujemy je dla powtórki. To może rozstrzygnąć kolejną parę. Kończymy, gdy żaden kolejny wybór nie wynika z tej reguły. Dopuszczamy niepełne pokrycie. Niektóre miejsca mogą pozostać wolne.

[Próba z proponowanymi pauzami](../solver/matchings.py#L344) pozwala pauzować tylko w miejscach, które pozostały wolne. Przed wyborem planu uwzględniamy transmisje i zakazy stadionowe. Każdy wynik wymaga doboru gospodarzy i walidacji. Po niepowodzeniu przywracamy wszystkie legalne daty. Wykluczenia w tej próbie nie służą do dowodzenia sprzeczności.

Próbę wykonujemy dla nieparzystych lig do 25 klubów, przy $3 \le k \le 5$ i ponad sekundzie zapasu. Budżet liczymy od czasu pozostałego na wybór terminów.

| Liczba klubów | Pierwsza próba z ograniczonymi pauzami | Limit tej próby |
|---|---|---|
| do 17 | CP-SAT z implikacjami między meczami | 40%, najwyżej 5 s |
| 19–25 | Ważenie skojarzeń, potem CP-SAT, jeśli brakuje dat i został czas | 60%, najwyżej 8 s |

[Pomiary dla 17 klubów](../reports/k4-v59.md) i [pomiary dla 25 klubów](../reports/k4-v60.md) pokazują, kiedy zawężenie pomaga.

### Wybór dat meczów

Przy budowaniu list terminów [restrict_stadium_dates](../solver/matchings.py#L315) łączy ograniczenia z obu rund. Jeżeli w kolejce 1 klub A musi grać u siebie, a B nie może grać u siebie w lustrzanym rewanżu, A i B nie mogą się wtedy spotkać. Oba kluby musiałyby być gospodarzami jesienią. A nie może też pauzować. B może pauzować, bo zakaz gry u siebie nie wymaga rozegrania meczu.

Po tych wykluczeniach liczymy średnią liczbę dostępnych terminów na parę, pomijając pauzy. Przy średniej do pięciu sprawdzamy skojarzenia. Gdy obowiązują tylko wymagania i zakazy gry u siebie, transmisje lub zakazy terminów spotkań, przeznaczamy na tę metodę do 78% pozostałego czasu. Dodatkowe reguły bezpieczeństwa albo odstępu między meczami wymagają zachowania większej części czasu na pełny model. Wtedy próba dostaje do 30% czasu i najwyżej dwie sekundy.

Gdy dla co najmniej 19 klubów nie ma wstępnej propozycji pauz, przed budową grafów [usuwamy sprzeczne daty](../solver/forced_dates.py). Dla każdej pary tworzymy zbiór dozwolonych spotkań. Dla każdego klubu tworzymy też zbiór dostępnych rywali w każdej kolejce. Pauza odpowiada spotkaniu z fikcyjnym klubem. Każdy z tych zbiorów musi dostarczyć dokładnie jeden element. Gdy para A–B może zagrać tylko w kolejce 5 albo B jest jedynym rywalem A w kolejce 5, usuwamy pozostałe daty tej pary i pozostałych rywali obu klubów w tej kolejce. W ten sposób mogą powstać kolejne wymuszenia. Pusty zbiór kończy próbę konstrukcji. Raportowanie konfliktów pozostaje zadaniem pełnego modelu.

W [likely_dates](../solver/matchings.py#L200) zaczynamy od 80 kroków z równymi wagami początkowymi. Przy proponowanych pauzach w ligach 19–25 klubów z zakazami gry u siebie możemy następnie wykonać do pięciu prób po maksymalnie 80 kroków. [Preferencje stadionowe](../solver/matchings.py#L368) dotyczą wyłącznie meczów i pauz występujących w grafie skojarzeń danej kolejki.

Przykładowo A musi grać w domu, a B ma zamknięty stadion. Dopuszczalny mecz A–B otrzymuje w pierwszej próbie stadionowej wagę 2, a pauza B wagę 0,05. W drugiej próbie osłabiamy jedynie pauzę. Następne trzy próby dają meczowi A–B wagę 2, a pauzie B kolejno 1, 0,5 i 2. Jeśli w całym grafie można zmienić tylko jeden rodzaj wagi, wykonujemy jedną próbę. Gdy nie ma czego zmieniać, pomijamy ten etap. Żadna z tych liczb nie zmienia reguł walidacji. [Porównanie](../reports/k4-v69.md) obejmuje też zamknięcia stadionów podczas pauz.

W lidze z 25 klubami wykorzystujemy też [serie domowe i wyjazdowe](../solver/role_weights.py). Przykładowo po trzech domowych spotkaniach klub musi wyjechać lub pauzować. Jeśli zagra, warto szukać rywala, który może go przyjąć. Liczymy dopuszczalne ciągi ról osobno dla każdego klubu, bez pauz. Dla każdej kolejki łączymy prefiksy i sufiksy z tą samą rolą. Suma długości ich stykających się serii pomniejszona o jeden musi mieścić się w limicie H6. Przy rewanżach uśredniamy oszacowania z obu rund po odwróceniu ról.

Jeżeli udział gospodarza wynosi p, zapisujemy x = 2p − 1. Dla dwóch niezależnych klubów o wartościach x i y podwojone prawdopodobieństwo przeciwnych ról to 1 − xy. Używamy tej wartości jako wagi meczu z minimum 0,02. W trzech kolejnych próbach pauza przy zamkniętym stadionie dostaje wagę 0,05, 1 i 2. Ta metoda pomija zależności między klubami i możliwość pauzy w ciągu ról. Gdy nie ma dopuszczalnego ciągu, zostawiamy nieznane role neutralne. Ostateczne role zawsze ustala CP-SAT.

Podczas prób z seriami zapisujemy [propozycje pauz](../solver/bye_dates.py) po 6 i 12 krokach. W każdej kolumnie odpowiadającej fikcyjnemu rywalowi wybieramy kolejkę o największym udziale. Kluby rozpatrujemy od największego udziału. Jeżeli dwa kluby wskazują ten sam dzień, zachowujemy tylko pierwsze wskazanie. W lidze 25 klubów przygotowujemy dwa warianty, z 6 i 9 preferowanymi pauzami. Dla każdej wybranej pauzy jej waga w odpowiedniej kolejce wynosi $10^6$, a w innych $10^{-6}$. Pozostałe wagi zachowują wartości z próby z seriami.

[Porządek prób](../solver/matchings.py#L287) pozwala najpierw sprawdzić dotychczasowe warianty do pierwszego startu z losowymi wagami włącznie. Potem próbujemy zapisanych propozycji pauz, pomijając identyczne tablice wag. Każda próba ma do 80 kroków i korzysta z tego samego budżetu co pozostałe. Dalsze próby losowe pozostają dostępne do wyczerpania czasu. Nie usuwamy żadnego dopuszczalnego terminu. [Porównanie v73](../reports/k4-v73.md) obejmuje również ligi, dla których żadna wersja nie znalazła terminarza.

Jeśli nie mamy propozycji pauz w lidze 25 klubów, na pełnych listach dat po neutralnej próbie sprawdzamy do dwóch pierwszych wariantów stadionowych. Gdy mamy propozycje pauz i używamy wag serii, po próbach z preferowanymi pauzami wracamy do pierwszego losowania wag. Dla każdej pozycji losujemy raz wartość z rozkładu normalnego o średniej 0 i odchyleniu 1,25. Sprawdzamy wagi startowe $e^x$ oraz $e^{2x}$ z pierwszą dostępną preferencją stadionową i preferencjami serii. Dzięki użyciu tej samej próbki dalsze próby neutralne zachowują kolejność losowań. Ziarno 42 jest stałe. Limit czasu może zatrzymać różne uruchomienia na różnych etapach. [Wyniki v74](../reports/k4-v74.md) obejmują też osobny eksperyment z zależnościami między datami.

Przy co najmniej 19 kolejkach [kompresujemy indeksy](../solver/matching_dp.py) przed obliczaniem udziałów. W tablicach sum częściowych mieszczą się tylko te daty par, które występują na ścieżkach grafu. Po obliczeniu udziałów przywracamy pierwotne indeksy i zera dla pozostałych dat.

W lidze z 25 klubami kolejna próba obejmuje do 450 kroków z cyklicznie zmienianym tłumieniem. Dopiero potem wyróżniamy pojedyncze daty. Na wszystkie próby z wagami przeznaczamy do 80% czasu pozostałego po budowie grafu skojarzeń, najwyżej 9 s. W mniejszych ligach próby z wyróżnionymi datami są wcześniej, długie przebiegi mają do 250 kroków, a budżet wynosi 16% i najwyżej 1,8 s. W obu wariantach pierwsze 60 kroków może korzystać z całego czasu metody skojarzeń. Pozostały czas wykorzystuje CP-SAT.

W każdym kroku ważenia dwa razy przechodzimy przez graf skojarzeń. [Pomiary kosztu i dokładności](../reports/matching-v67.md) pokazują, które wartości można wykorzystać ponownie.

W [matching_support](../solver/matching_dp.py#L98) liczba ścieżek z korzenia do liścia daje liczbę skojarzeń danej kolejki. Każdy licznik wystąpień meczu lub dwóch meczów jest co najwyżej tak duży. Możemy więc zapisać wiele liczników w jednej liczbie całkowitej, rezerwując dla każdego tyle bitów, ile potrzeba do zapisania największej liczby skojarzeń. [Przykład i pomiary](../reports/k4-v55.md) pokazują, dlaczego operacje na całych wierszach zachowują dokładne wyniki.

Gdy nie uda się przypisać dat na podstawie wag skojarzeń, [supported_dates](../solver/matchings.py#L18) tworzy model wyboru terminów. Dla każdej pary wymagamy dokładnie jednej daty, a dla każdego klubu jednego meczu lub pauzy w każdej kolejce. Jeżeli w danej kolejce żadne skojarzenie nie zawiera jednocześnie meczów A i B, dodajemy warunek ¬A ∨ ¬B. Gdy każde skojarzenie z A zawiera B, dodajemy implikację A ⇒ B.

[search_dates](../solver/matchings.py#L59) uruchamia dwie jednowątkowe próby CP-SAT z tymi samymi ograniczeniami. Pierwsza używa zwykłych ustawień wyszukiwania dat. Druga wyłącza upraszczanie SAT podczas wyszukiwania i blokowanie restartów. Gdy pozostaje mniej niż sekunda, limit stosu wyklucza drugi wątek albo nie można go utworzyć, działa tylko pierwsza próba. Obie mają ten sam termin zakończenia. Kolejność ukończenia zależy od obciążenia maszyny i może zmienić wybrany terminarz.

Znalezione daty muszą jeszcze przejść kontrolę pokrycia, przydział gospodarzy i walidację pełnego planu. Brak wyniku uruchamia kolejne ścieżki w budżecie sezonu. Nawet jeśli jedna próba CP-SAT wykluczy wszystkie daty w tym modelu, do ogłoszenia konfliktu stosujemy zwykłą procedurę z identyfikatorami reguł.

## Limit pamięci wirtualnej

Na Linuksie przy skończonych limitach przestrzeni adresowej i stosu sprawdzamy, czy stosy wszystkich planowanych pracowników zajęłyby co najmniej całą dozwoloną przestrzeń. W takiej sytuacji używamy jednego pracownika CP-SAT, żeby uniknąć tworzenia puli wątków. Program nie zmienia limitów systemowych.

## K3 przy zbyt ciasnych limitach indywidualnych

Gdy próby z limitami na klub nie dały terminarza, a liczba wpisów TV wynosi co najmniej trzy razy tyle co liczba drużyn, `K3Quality.open_start` minimalizuje łączną liczbę przerw bez dodatkowych limitów indywidualnych. Wszystkie twarde warunki pozostają w modelu. Próba wymaga ponad 1,6 s zapasu i dostaje do 25,5% pozostałego czasu, najwyżej 1,25 s. Na pierwszy model przypada 58% budżetu próby.

Jeśli pozostaje ponad 0,15 s budżetu próby, `Quality.reorient` zachowuje daty i przeciwników. Dla każdej pary tworzy jedną zmienną logiczną. Zmienna wskazuje, czy pozostawić dotychczasowego gospodarza. Rola drugiego klubu jest przeciwna, a rewanż odwraca obie role. Ograniczenia stadionów, transmisji, bezpieczeństwa i długości serii pozostają aktywne. Ograniczenia zależne wyłącznie od dat są już spełnione.

Dla dwóch kolejnych ról zmienna kosztu równa zero wymaga zmiany roli. Minimalizacja obciąża więc każdą parę identycznych ról. Przy rewanżach przerwa wewnątrz rundy ma wagę dwa, a przerwa na styku rund wagę jeden. Ostateczne porównanie obu terminarzy opiera się na przeliczeniu rzeczywistych przerw w `check.py`. Jeżeli próba wyboru gospodarzy nie zwróci planu, pozostaje pierwszy terminarz. Jeżeli nie udało się nawet przypisać dat, solver przechodzi do dalszego wyszukiwania. Niepowodzenie lokalnej próby nie rozstrzyga sprzeczności.

## Dostępne terminy rywali w K3 i K4

Przed CP-SAT funkcja `opponent_conflict` rozpatruje każdy klub osobno. Po lewej stronie grafu są kolejki, po prawej rywale oraz jedna pauza dla nieparzystej ligi. Transmisje, zakazane terminy par i wymuszone role eliminują krawędzie. Rewanże sprowadzamy do terminów pierwszej rundy z zamianą gospodarza i gościa. Zakaz gry u siebie pozwala na pauzę, natomiast obowiązek gry u siebie ją wyklucza.

Jeżeli nie ma skojarzenia pełnego, zbiory osiągalne po ostatniej nieudanej próbie powiększenia skojarzenia dają dowód z twierdzenia Halla. Zwracamy ID blokad wystarczających do wykazania braku terminarza. Znalezienie skojarzeń dla wszystkich klubów jest tylko warunkiem koniecznym. Przypisania różnych klubów mogą się wzajemnie wykluczać.

## Pojemność grup w K3 i K4

Czasami każdy klub z osobna może zmieścić wszystkich rywali w dostępnych terminach, ale całej grupie brakuje miejsca. Przykładowo 13 klubów musi rozegrać między sobą 78 meczów. W 12 kolejkach zmieści się najwyżej 12 × 6 = 72, bo w każdej kolejce przynajmniej jeden klub z grupy pozostaje bez partnera z tej grupy.

Funkcja `overfull_conflict` sprowadza rewanże do pierwszej rundy i zapisuje dopuszczalne kolejki każdej ograniczonej pary jako maskę bitową. Kandydatami na zbiór dat Q są maski pojedynczych par oraz sumy zbiorów terminów ograniczonych par danego klubu. Krawędzią grafu jest każda para, która musi zagrać w Q. Po odrzuceniu wierzchołków o stopniu co najwyżej ⌊|Q|/2⌋ sprawdzamy każdą pozostałą spójną składową S. Dowodem jest wyłącznie nierówność

    liczba krawędzi w S > |Q| × ⌊|S|/2⌋

Zwracamy identyfikatory reguł ograniczających te krawędzie. Dobór Q i S jest heurystyczny i może przeoczyć konflikt. Wtedy wyszukiwanie trwa dalej.

### Konstrukcja dla dwóch grup

Jeżeli ograniczenia skupiają kompletny podgraf w odpowiedniej liczbie kolejek, `split_schedule` próbuje podzielić ligę na dwie grupy po h = ⌈n/2⌉ klubów. W nieparzystej lidze dodatkowy fikcyjny klub oznacza pauzę. Przy parzystym h dopuszczamy uzupełnienie grupy h−1 klubów o jeden klub. Mecze wewnętrzne układamy metodą kołową w h−1 kolejkach dla parzystego h lub w h kolejkach dla nieparzystego h. W drugim przypadku dwa kluby bez pary grają ze sobą. Pozostałe mecze między grupami wyznaczają cykliczne przesunięcia.

Najpierw sprawdzamy ustalony wzór gospodarzy i jego pełne odwrócenie. Potem przy stałych terminach CP-SAT może dobrać role, używając jednej zmiennej logicznej na parę. Każdy kandydat przechodzi pełną walidację. W K3 zachowujemy pierwszy poprawny wynik przed dalszą minimalizacją przerw. W K4 wystarcza poprawny plan. Porażka konstrukcji uruchamia pozostałe metody.

## Bilans pierwszej i ostatniej kolejki K3

W lidze parzystej połowa klubów gra u siebie w pierwszej kolejce i połowa w ostatniej kolejce jesieni. Tyle samo zespołów zaczyna i kończy u siebie, co zaczyna i kończy na wyjeździe. Ponieważ jesień ma nieparzystą liczbę kolejek, powrót do tej samej roli oznacza parzystą liczbę przerw.

Przykład dla 24 klubów. A, B i C muszą grać u siebie w kolejkach 1 i 23. Gdyby A i B nie mieli żadnej przerwy, zawsze graliby w tej samej roli i nie mogliby się spotkać. Z tej trójki co najmniej dwa kluby potrzebują więc po dwie przerwy. Taki sam wniosek dotyczy co najmniej trzech klubów zaczynających i kończących na wyjeździe. Łącznie cztery kluby potrzebują co najmniej dwóch przerw każdy.

[repeated_endpoints](../solver/bounds.py#L117) liczy większą z liczebności obu znanych grup. Jeśli jest to $k$, co najmniej $d=2\max(0,k-1)$ klubów ma dodatnią parzystą liczbę przerw. Podnosi to granicę $n-2$ do $n-2+d$ i granicę z rewanżami do $3(n-2)+d$. W przykładzie dolne granice rosną z 22 do 26 i z 66 do 70. Klub z jedną przerwą jesienią kosztuje w lustrze 3, z dwiema kosztuje 4.

Liczba takich klubów wynika z bilansu. Wybór konkretnego klubu, który może pozostać bez przerw, jest próbny. W modelu z parami kolejek dajemy pierwszeństwo pozostałym klubom z grupy. Jeśli wybór zawiedzie, kolejne modele mogą przydzielić przerwy inaczej. [Pomiary K3](../reports/k3-v62.md) obejmują serie z osiągalnym i nieosiągalnym podstawowym minimum.

## Porządek faz K3 przy próbie minimum

[Model pierwszego planu](../solver/k3.py#L107) może szukać terminarza z najwyżej jedną przerwą jesienią na klub. Rozpatrujemy tu wyłącznie wariant, w którym liczba klubów jest podzielna przez cztery. Łączymy kolejki w bloki po dwie, pozostawiając jedną kolejkę na początku albo na końcu. Wewnątrz bloku każdy klub gra naprzemiennie. Na każdej granicy bloków dokładnie dwa kluby mają przerwę.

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

[constrain_phase_order](../solver/k3.py#L317) wprowadza dla każdej pary jeden bit porównujący rangi. Jeśli mecz odbywa się w danej kolejce i klub ma zmienioną fazę, bit musi wskazać ten klub. Przy remisie kierunek jest dowolny, bo równe rangi należą do różnych grup. Gdy próba minimum się nie uda, solver usuwa te warunki razem z kopią modelu. Nie wykorzystuje ich do zgłoszenia sprzeczności całego zadania.

## Naprzemienne role w parach kolejek K3

Dla konstrukcji dwugrupowej w lidze parzystej do 24 klubów `paired_roles` rozpatruje kolejki (1, 2), (3, 4) i tak dalej. Ostatnia zostaje pojedyncza. W każdej parze kolejek wymagamy, by każdy klub raz był gospodarzem. Suma dwóch skojarzeń pełnych to rozłączne cykle parzyste. Każdy cykl ma dwa naprzemienne kolorowania, a po wyborze jednego z nich znamy gospodarzy w obu kolejkach.

Maska oznacza gospodarzy w pierwszej kolejce bloku i gości w drugiej. Między blokami liczba przerw jest odległością Hamminga masek. Dla każdej maski zapamiętujemy najtańszą drogę do niej. Przy rewanżach zapamiętujemy również maskę początkową, ponieważ styk rund kosztuje dodatkowo. Zamiana wszystkich ról zachowuje koszt, więc wystarczy połowa masek początkowych. W ostatniej kolejce każdy mecz można zorientować osobno. Najważniejsze jest przejście z przedostatniej kolejki, bo przy rewanżach ma wagę dwa. Remisy rozstrzyga styk rund o wadze jeden.

Powtarzamy obliczenie od końca sezonu i porównujemy oba plany z pierwotną konstrukcją. To minimum w określonej rodzinie dla ustalonych dat, bez dodatkowych reguł gospodarzy. Pełna walidacja sprawdza te reguły osobno i odrzuca błędne warianty. Nie ma gwarancji globalnego minimum K3.

## Dopasowanie transmisji do dwóch grup

Jeżeli termin transmisji nie pasuje do pierwotnej kolejności klubów, `fit_group_slots` przypisuje klubom różne pozycje w tym samym szablonie. Dla każdej transmisji dozwolone pary pozycji pochodzą z odpowiedniej kolejki szablonu. Kluby wykrytej grupy trafiają do pierwszej połowy pozycji. Jeśli trzeba ją uzupełnić, model sam wybiera dodatkowy klub. Obowiązek gry u siebie wyklucza pozycję z pauzą i spotkanie z innym klubem, który w tej samej kolejce także musi być gospodarzem.

Osobny krok dobiera gospodarzy, a pełna walidacja decyduje o przyjęciu planu. Brak przypisania w tym szablonie pozostawia otwartą możliwość znalezienia rozwiązania przez model ogólny.

## Wspólny wybór terminów i ról w grupach

W v21 `role_exclusions` sprowadza wykluczenia ról z obu rund do pierwszej. Jeżeli oba kluby mają wykluczoną tę samą rolę, nie mogą grać ze sobą w tej kolejce. Dotyczy to również dwóch zamkniętych stadionów. Pauzę wyklucza tylko obowiązek gry u siebie.

Dla licznych transmisji lub ograniczeń odstępów `fit_role_template` próbuje od razu przypisać kluby do miejsc o znanych przeciwnikach i rolach. Przy parzystej liczbie klubów w grupie można niezależnie permutować miejsca w meczach wewnętrznych i międzygrupowych, zachowując przynależność do grupy. Przy nieparzystej liczbie obie części łączy wspólna permutacja. W lidze parzystej z niezależnymi permutacjami jedno miejsce międzygrupowe jest ustalone. Jednoczesny obrót obu grup pozostawia wszystkie mecze bez zmian.

Przed CP-SAT usuwamy pozycje wykluczone przez role, zajęte miejsca, zapełnienie grupy oraz brak rywala na potrzeby transmisji. W modelu każdy klub zajmuje jedną pozycję w każdej części, a ograniczenie AllDifferent zapobiega kolizjom. Tabele pozycji opisują transmisje i zakazy. Zmienne gospodarzy są potrzebne tylko dla nierozstrzygniętych limitów bezpieczeństwa. Daty tworzymy dla par z warunkami odstępu. Dla par międzygrupowych w kolejnych terminach datę można wyznaczyć bez tabeli jako różnicę pozycji modulo rozmiar grupy. W dwóch rundach minimalny odstęp g oznacza g ≤ |t₁−t₂| ≤ r−g, gdzie r jest liczbą kolejek pierwszej rundy.

To ograniczona rodzina rozwiązań. Walidacja obejmuje cały terminarz, w tym długości serii. Gdy przypisanie zawiedzie, pozostają wcześniejszy model ze swobodnym wyborem gospodarzy i pełne wyszukiwanie.

## Częściowe grupy w v22

Jeżeli nie wykryto kompletnej grupy, szukamy co najmniej trzech par z identycznym zbiorem q dopuszczalnych terminów. Liczba q musi się zgadzać z długością części wewnętrznej szablonu. Rozważamy najpierw zbiory o największej liczbie par. Gdy ich końce mieszczą się w jednej połowie ligi, traktujemy te kluby jako zalążek grupy. Pozostałe miejsca wypełnia konstrukcja, a w modelu przypisania można na nie wybrać dowolne pozostałe kluby. Próg trzech par służy wyłącznie do wyboru próby. Nie ma wpływu na dowody sprzeczności.

## Rozpoznawanie grup po rolach w v23

Jeżeli konstrukcja wynikająca z ograniczeń par i metoda kołowa nie dały terminarza, `group_from_roles` sprawdza jeszcze hipotezę o meczach międzygrupowych na końcu rundy. Przy kolejnych przesunięciach gospodarzem jest na przemian jedna lub druga grupa. Gospodarz wskazany przez TV lub obowiązek gry u siebie pozwalają więc ustalić stronę klubu. Rewanże odwracają role. W lidze parzystej podobnie działa zamknięcie stadionu. W nieparzystej klub może wtedy pauzować, dlatego taki wniosek pomijamy.

Sprzeczność przypisań wyklucza tylko ten szablon. Pełny model może nadal znaleźć rozwiązanie. Po walidacji planu dwugrupowego program od razu przekazuje wynik do zapisu. Dopiero potem w K3 przy dostatecznym budżecie powstaje pełny model jakości. Pierwszy wynik pozostaje dostępny, dopóki solver nie znajdzie lepszego.

## Bezpośrednia minimalizacja przy gęstych transmisjach w v24

W K3 przy ustaleniu co najmniej dwóch trzecich różnych par przez TV i ponad dwóch sekundach na dalsze obliczenia funkcja `dense_start` minimalizuje łączną liczbę przerw w pełnym modelu. Włącza relaksację liniową CP-SAT na poziomie 2. Ta próba ma do 32% pozostałego czasu i najwyżej 4,5 s. Nie wprowadzamy indywidualnych ograniczeń na liczbę przerw. Wybór gospodarzy i dat następuje w jednym modelu z aktywnymi regułami wejściowymi.

Status OPTIMAL kończy wyszukiwanie. Przy FEASIBLE zachowujemy najlepszy poprawny wynik i kontynuujemy optymalizację. Jeżeli próba nie znalazła planu, solver może skorzystać z wcześniejszych metod. Gdy nie uda się znaleźć rozwiązania, ustalenie konfliktu nadal wymaga oddzielnej procedury.

## Wymuszone serie i dokładny koszt naprawy K23

W v25 dla okna co najmniej dziesięciu kolejek, gdy akceptujemy także nieoptymalny przydział dat, model uwzględnia serie wynikające z historii, wskazanych gospodarzy i zamknięć stadionów. Jeżeli stadion A jest zamknięty i A gra z B w tej kolejce, to B musi być gospodarzem. Suma zmiennych terminów opisujących ten warunek w jednej kolejce jest zerem albo jedynką, bo klub nie może grać dwa razy. Przy pauzie żadna z ról nie jest wymuszona przez zamknięcie stadionu. Gdy w każdym terminie okna długości limit+1 znana jest stała lub warunkowa przesłanka tej samej roli, suma jej wystąpień nie może przekroczyć limitu. Jest to warunek konieczny. Pozostałe decyzje sprawdza model gospodarzy i walidator.

Koszt przy zmianie dat liczymy jako liczbę przeniesionych par plus sumę zmian gospodarza w pozostałych parach. W pełnym modelu liczymy bezpośrednio sumę wskaźników zmian. W obu przypadkach odczytujemy całkowitą wartość wyrażenia z rozwiązania CP-SAT. Obcięcie zmiennoprzecinkowej wartości celu mogło zaniżyć wynik o jeden i wykluczyć poszukiwanie poprawy o dokładnie jedną zmianę.

## K23 przy zachowanych terminach transmisji

Jeśli wszystkie pary wskazane przez TV mają już odpowiednie daty, najpierw sprawdzamy wymuszone zamiany gospodarzy. Gdy to nie wystarcza, CP-SAT dobiera gospodarzy przy stałych terminach i minimalizuje liczbę odwróconych spotkań. Zapisujemy wynik po sprawdzeniu przez walidator. Do zakończenia całej naprawy potrzebujemy jeszcze dowodu, że przeniesienie spotkań nie da tańszego rozwiązania.

Niech K oznacza liczbę przyszłych meczów, które muszą zmienić gospodarza lub datę, bo dotychczasowy gospodarz ma zamknięty stadion albo rywal musi być gospodarzem. Każdy mecz liczymy tylko raz. Przy zmianie dat co najmniej dwie kolejki tracą pierwotne pary, bo liczba spotkań w kolejce jest stała. W lidze parzystej każda taka kolejka traci co najmniej dwie pary. Gdyby usunąć tylko jedną, do gry zostałyby te same dwa kluby. Przy pauzie wystarczy jedna para. Oznaczmy to minimum przez m.

W kolejce t spośród K wymuszonych zmian liczymy te, których daty nie blokuje TV. Oznaczmy ich liczbę przez f(t). Utrata par kosztuje dodatkowo co najmniej max(0, m − f(t)). Do K dodajemy dwie najmniejsze takie wartości z przyszłych kolejek. Jeśli optimum dla stałych dat nie przekracza tej granicy, jest globalnie optymalne. Gdy wynik jest droższy, kontynuujemy poszukiwanie w pełnym modelu. Sam status FEASIBLE nie potwierdza optimum.

Kod znajduje się w [host_changes.py](../solver/host_changes.py), [orientation.py](../solver/orientation.py) i [repairs.py](../solver/repairs.py). [Pomiary v70](../reports/k23-v70.md) dotyczą pierwszego zapisu.
