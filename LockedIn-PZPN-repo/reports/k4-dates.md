# K4 przy małej liczbie dostępnych terminów

Wersja v39 dodaje próbę przed pełnym modelem CP-SAT. Dla każdej kolejki budujemy graf dostępnych par. Dodatkowy wierzchołek oznacza pauzę, więc szukamy skojarzeń doskonałych. Ograniczenia wynikają z zakazów i terminów telewizyjnych. Daty rewanżów przeliczamy na pierwszą rundę.

Dla zbioru pozostałych drużyn S wybieramy klub i o najmniejszej liczbie dostępnych rywali. Suma wag skojarzeń F(S) jest sumą składników w(i,j) × F(S bez i,j) po dostępnych rywalach j. F zbioru pustego wynosi 1. Zapamiętanie wyniku dla każdego odwiedzonego podzbioru pozwala policzyć udział par w skojarzeniach bez zapisywania wszystkich pełnych kolejek. Test jednostkowy sprawdza te udziały przez pełne wyliczenie na małej lidze.

Udziały w poszczególnych kolejkach są podstawą propagacji przekonań. Każda para może zagrać tylko raz, więc atrakcyjna alternatywa w jednej kolejce zmniejsza wagę tej pary w innych kolejkach. Jest to metoda przybliżona dla całej ligi. Kiedy każda para ma udział ponad połowę w którejś kolejce, sprawdzamy pokrycie wszystkich klubów, ustalamy gospodarzy w CP-SAT i walidujemy wynik. Niepowodzenie przekazuje zadanie do dalszego wyszukiwania. Nie wyciągamy z niego wniosku o sprzeczności.

Próba obejmuje K4 z zakazami, do 25 drużyn i średnio najwyżej 4,5 dostępnej kolejki na rzeczywistą parę. Ma budżet do dwóch sekund i do 30% pozostałego czasu. Granica 300 tysięcy przejść jest sprawdzana okresowo. Dane generatora powstają z niezależnego rozkładu na skojarzenia z zachowaniem wykonalnego planu.

## Wyniki lokalne

W [porównaniu](k4-dates.csv) 12 lig po 25 klubów z czterema dostępnymi terminami na parę v38 znalazła 2 poprawne terminarze, v39 znalazła 12. Mediana czasu do pierwszego zapisu v39 wyniosła 0,294 s. Pomiar obejmuje wywołanie funkcji solvera z budżetem 4 s, bez uruchomienia interpretera. Pojedyncze przebiegi pod zmiennym obciążeniem mogą się różnić. Serię dla bieżącego kodu odtwarza polecenie

```bash
python verify_restricted_dates.py --teams 25 --width 4 --start 156000 --count 12 --seconds 4
```

W oddzielnej próbie 100 instancji z czterema terminami na parę v39 uzyskała 20/20 dla 9 klubów, 15/20 dla 17 i 60/60 dla 25. Dla pięciu terminów na parę prototyp często nie uzgadniał dat, dlatego v39 pozostawia ten przypadek pełnemu modelowi. Pomiary nie obejmują środowiska jury.

## V40 i zależności między meczami

Jeśli propagacja nie uzgodni terminów, wykorzystujemy ten sam graf przejść do policzenia liczby skojarzeń zawierających każdą parę meczów. Dla każdej krawędzi łączymy liczbę ścieżek prowadzących do niej z liczbą dokończeń zawierających drugi mecz. Każde skojarzenie zawierające obydwa mecze liczymy przy pierwszym z nich na jego ścieżce.

W dodatkowym modelu CP-SAT mecze, które zawsze współwystępują w danej kolejce, korzystają z jednej zmiennej. Brak wspólnego skojarzenia daje wykluczenie. Jeżeli każdy wariant zawierający A zawiera też B, dodajemy implikację A ⇒ B. Dla każdej pary i każdego miejsca klubu w kolejce wymuszamy dokładnie jeden wybór. Daty przechodzą przez ten sam model gospodarzy i walidację co w v39. Przy samych zakazach spotkań i transmisjach przeznaczamy na próbę do 78% pozostałego czasu. Dla dodatkowych ograniczeń pozostaje krótszy budżet v39.

W [porównaniu 40 lig](k4-support.csv) po 17 klubów z czterema terminami na parę, w budżecie 4 s na wywołanie funkcji solvera, v39 uzyskała 28/40, v40 uzyskała 36/40. Było dziewięć nowych sukcesów i jedna regresja. W osobnym pomiarze programu z limitem 20 s wszystkie cztery wcześniejsze niepowodzenia v40 dały poprawny wynik. Wcześniej trudne przypadki 155033 i 155043 zajęły 1,31 i 9,20 s z uruchomieniem interpretera. Nadal pozostaje wykonalna instancja 158022 bez wyniku w pełnym limicie. Pomiary lokalne są pojedynczymi przebiegami pod zmiennym obciążeniem.

```bash
python verify_restricted_dates.py --teams 17 --width 4 --start 162000 --count 40 --seconds 4
```
