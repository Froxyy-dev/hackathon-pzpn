# K3 przy ustalonych terminach

Po zapisaniu poprawnego planu v37 może poświęcić 0,35 s na osobny model gospodarzy. Dla każdej pary tworzymy jedną zmienną logiczną, która określa, czy zachować gospodarza. Obie drużyny dostają przeciwne role. Rewanż zamienia je miejscami. Kolejki pozostają stałe, więc wybory par przez telewizję i odstępy między spotkaniami pozostają spełnione.

Model narzuca role wskazane przez telewizję, dostępność stadionów, ograniczenia bezpieczeństwa i dopuszczalną długość serii. Minimalizuje liczbę przerw. Wynik może być nieoptymalny, jeśli upłynął czas na dowód. Solver sprawdza poprawność terminarza i ponownie liczy przerwy przed zapisaniem poprawy. W K3 ta próba odbywa się w metodzie `Quality.improve`, jeśli do końca zostały ponad dwie sekundy, a plan przekracza dolną granicę o przynajmniej cztery przerwy.

## Sprawdzenie wyniku

`python verify_k3_orientations.py` porównuje CP-SAT z pełnym przeglądem przy stałych terminach i małych ligach. Dla sześciu klubów część decyzji jest ustalona przez telewizję. Dla obu rozmiarów sprawdzamy jedną rundę oraz lustrzane rewanże. W pierwszej serii wszystkie 151 minimów i 9 niewykonalnych przydziałów dat zgodziło się z przeglądem.

## Pomiar samej zmiany gospodarzy

[Pomiar dla 48 lig](k3-hosts.csv) wykonano na wejściach z 24 drużynami. Pierwszą próbą było `Quality.bounded_start` z budżetem 2,6 s w v36, a po niepowodzeniu `Quality.forced_start` z budżetem 1,55 s. Pięć pustych wierszy oznacza brak wyniku obu prób. Pełny solver ma jeszcze inne ścieżki.

Na pozostałych 43 terminarzach model gospodarzy obniżył koszt w 37 przypadkach i zachował go w 6. Łączna liczba przerw spadła z 6594 do 6216. To porównanie izoluje jeden krok przed dalszą optymalizacją. Nie określa różnicy w punktacji między pełnymi wersjami solvera.
