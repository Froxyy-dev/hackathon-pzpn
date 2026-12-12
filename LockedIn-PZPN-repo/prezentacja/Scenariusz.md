# Kolejka · scenariusz do pokazania rozwiązania

**Plan na 9 min 30 s.** Pierwsze 5 minut prowadzi przez jedną ligę. Potem około 3 minuty na panel i 1,5 minuty na kod, testy i wynik. Skończ na stronie 14. Strony 15–20 otwieraj tylko do pytań. Jeżeli jury daje własny scenariusz, zarezerwuj dla niego czas w pierwszej kolejności.

## Przygotowanie

W katalogu repozytorium, z Pythonem 3.12 na Linuksie lub macOS, przygotuj środowisko i materiały.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prezentacja/dowody.py
python prezentacja/przebieg.py
python server.py
```

Otwórz http://127.0.0.1:8765/classic i zostaw serwer włączony. W drugim terminalu aktywuj to samo środowisko i przygotuj polecenie `python prezentacja/przebieg.py`. Obok otwórz solver/model.py przy Season.add_inputs, check.py i prezentacja/K33.txt. Włącz pełny ekran PDF. Zamknij karty z kluczami i wyłącz powiadomienia. Skrypty wymagają pełnego repozytorium z walidatorem. Do pokazu wystarczą lokalne pliki.

## 1 · 0:00–0:15 · Pytanie

„Telewizja chce Polonię z Górnikiem w piątej kolejce. W kalendarzu są już trzy inne transmisje. Jak stwierdzić, czy to się zmieści, i co przesunąć, jeśli się nie zmieści?”

## 2 · 0:15–0:45 · Pokaż cztery czerwone krawędzie

„Zaczynamy od grafu. Każdy klub to wierzchołek, a każdy mecz to krawędź. Dla ośmiu drużyn mamy 28 krawędzi. Ich kolory oznaczają kolejki. Dwie krawędzie spotykające się w jednym klubie muszą mieć różne kolory, bo klub nie może grać dwa razy tego samego dnia ligowego. Tu pokazujemy na czerwono jedną kompletną kolejkę. Każdy klub występuje dokładnie raz.”

To graf pełny K₈. Kolor tworzy skojarzenie doskonałe, a podział na siedem takich skojarzeń to 1-faktoryzacja. Nazwy przydadzą się do pytań. Czerwone pary są z pierwszego poprawnego planu po korekcie TV3.

## 3 · 0:45–1:15 · Przejdź palcem po siedmiu polach

„Zamiast zapisywać kolor jako nazwę, pytamy o każdą kolejkę osobno. Czy ta para gra w piątej? Jedynka oznacza tak. W pierwszej sumie ustalamy parę i szukamy jednego terminu. W drugiej ustalamy klub i termin, a szukamy jednego przeciwnika. Obie reguły zapisujemy w OR-Tools jako exactly one.”

Dla tej ligi to 28 × 7 = 196 zmiennych meczu i 8 × 7 = 56 zmiennych gospodarza, przed dodaniem przełączników i zmiennych jakości. Para jest nieuporządkowana, więc Polonia–Górnik i Górnik–Polonia mają wspólną zmienną meczu.

## 4 · 1:15–1:55 · Jedna reguła od logiki po Pythona

„SAT odpowiada na pytanie, czy istnieje przypisanie zer i jedynek spełniające wszystkie warunki. CP-SAT łączy takie rozumowanie z ograniczeniami na sumy i z optymalizacją. Dla każdego żądania z ID tworzymy przełącznik. Gdy włączymy TV4, mecz Polonii z Górnikiem musi mieć jedynkę w piątej kolejce. To implikacja. Po prawej widać tę samą regułę jako alternatywę logiczną.”

Wskaż końcówkę `only_enforce_if(g)`. „Wyłączenie tej reguły daje solverowi wybór. Dzięki temu później możemy testować, kto uczestniczy w konflikcie.”

Kod na slajdzie pochodzi z Season.add_inputs. Modulo r mapuje rewanż na odpowiadającą mu parę w pierwszej rundzie. W tabeli K5 oznacza piątą kolejkę, a w nazwie kryterium K5 oznacza minimalizację przerw. Mówiąc, zawsze używaj pełnych słów.

## 5 · 1:55–2:15 · Pozostałe warunki

„Kolor określa termin. Potrzebujemy jeszcze gospodarza. Jeśli dwa kluby grają ze sobą, dokładnie jeden gra u siebie. Na tych samych zmiennych zapisujemy zakazy stadionowe, limity bezpieczeństwa, rewanże i długości serii. Gdy drużyn jest nieparzyście, dochodzi pauza.”

Nie czytaj wszystkich wierszy. Na pytanie o B1 pokaż nierówność h(Legia,t) + h(Polonia,t) ≤ 1.

## 6 · 2:15–2:50 · Co robi solve

„Aktywujemy wszystkie wymagania i uruchamiamy solver. Zobaczmy, co można wywnioskować bez zgadywania. Pierwsze trzy transmisje zajmują sześć klubów. W pierwszej kolejce Polonia musi więc grać z Górnikiem. Tymczasem TV4 zamawia ich mecz w piątej. Ponieważ para gra tylko raz, w pierwszej kolejce musiałaby mieć jednocześnie jedynkę i zero.”

To ilustracja propagacji wynikającej z reguł. Rzeczywista kolejność wnioskowania CP-SAT może być inna. Jeśli brakuje wymuszonych decyzji, solver rozgałęzia poszukiwanie, a po konflikcie wyklucza sprzeczną kombinację decyzji. Dopiero dowód braku rozwiązania pełnego modelu pozwala zgłosić sprzeczność.

## 7 · 2:50–3:25 · Rdzeń sprzeczności

„CP-SAT potrafi zwrócić zestaw założeń wystarczających do sprzeczności. W hard_search sprawdzamy go ponownie i testujemy usuwanie pojedynczych ID. Bez B1 konflikt nadal istnieje. Gdy wyłączymy dowolną z czterech transmisji, dostajemy poprawny terminarz. Wiemy więc, z kim rozmawiać. Wymóg bezpieczeństwa zostawiamy w spokoju.”

W tej instancji cztery reguły tworzą rdzeń minimalny względem usuwania. Ogólnie solver może skończyć czas z większym rdzeniem. Nie obiecuj najmniejszego możliwego zbioru. Funkcja `sufficient_assumptions_for_infeasibility()` zwraca wystarczający podzbiór. W raporcie pozostawiamy regułę, gdy po jej usunięciu wynik jest nierozstrzygnięty.

## 8 · 3:25–3:50 · Naprawa

„Zdejmujemy próbnie TV3. W znalezionym planie Jagiellonia z Pogonią mogą zagrać w drugiej kolejce. W pierwszej Polonia zagra z Jagiellonią, a Pogoń z Górnikiem. Weryfikujemy pełne 28 meczów po zmianie. Wszystkie cztery transmisje zostają.”

Panel testuje kilka możliwych zmian i wybiera spośród znalezionych. Lewa kolumna przedstawia sprzeczne wymagania i ich konsekwencje. Prawa pokazuje fragment rozwiązania. Kolejność gospodarzy może się zmienić podczas poprawy.

## 9 · 3:50–4:35 · Skąd 20 → 6

„Mamy już legalny terminarz. Teraz włączamy kryterium jakości K5. W wierszu Polonii trzy wyjazdy z rzędu dają dwie przerwy. Zliczamy równe sąsiednie role dla każdego klubu. W całej lidze wychodzi dwadzieścia. Jak nisko możemy zejść? Idealnie naprzemienny ciąg można zacząć w domu albo na wyjeździe. Dwa kluby z takim samym ciągiem nigdy ze sobą nie zagrają. Tylko dwa kluby mogą więc mieć zero przerw. Pozostałe sześć musi mieć przynajmniej jedną. Solver osiąga sześć, więc mamy dowód optimum.”

Przypadek pochodzi z examples/conflict.json po przeniesieniu TV3 do drugiej kolejki i włączeniu K5. Jeśli chcesz pokazać obliczenie, wykonaj `python prezentacja/przebieg.py` i wskaż wiersze Polonii. Wynik z próby zapisano w Przebieg.txt. Panel konfliktu sam nie uruchamia tego dodatkowego eksperymentu z K5.

## 10 · 4:35–5:00 · Gdy dolna granica jest zbyt ambitna

„W tym przykładzie trafiliśmy od razu. W trudniejszych ligach zachowujemy pierwszy poprawny wynik i pytamy o kolejne limity. Idziemy co dwa, bo bez pauz każdemu powtórzeniu gry u siebie odpowiada powtórzenie wyjazdu. Potem możemy wprost minimalizować liczbę przerw. Lepszy plan zastępuje poprzedni dopiero po sprawdzeniu.”

Niepowodzenie próby jakości nie oznacza sprzeczności ligi. Po upływie czasu oddajemy najlepszy zapisany wynik. Jeśli nie ma ani planu, ani dowodu, zwracamy UNKNOWN.

## 11 · 5:00–8:00 · K31, cztery czynności po 5 pkt

Powiedz „Teraz sami zmienimy dane” i przełącz okno. Poniższe dwa scenariusze są do własnej próby, gdy jury nie narzuci innych danych.

1. **Wybór i przeliczenie.** Kliknij **Przykład z karty**. Wybierz **Polonia**, **Gornik**, kolejkę **1**, gospodarza **Dowolny**. Kliknij **Dodaj i przelicz**. Pokaż nowy wpis na liście oraz mecz w kolejce 1. „Ta prośba jest wykonalna. Zobaczmy sytuację, w której transmisje wzajemnie się blokują.”
2. **Raport.** **Pokaż sprzeczność** wczytuje osobny zestaw ze slajdu 6. Pokaż opis, TV1–TV4 i brak B1 wśród przyczyn. „Wiemy, z którymi ustaleniami trzeba wrócić do telewizji. Reguła bezpieczeństwa B1 może zostać.” Przeczytaj faktyczną propozycję. Kliknij **Zastosuj i przelicz**. Pokaż cztery transmisje. Jeśli brak podpowiedzi, usuń TV4 krzyżykiem, następnie dodaj tę parę w kolejce 1.
3. **Oba widoki.** W **Terminarzu** odszukaj przeniesiony mecz. Otwórz **Macierz dom–wyjazd** i wskaż obok siebie DD albo WW w jednym wierszu. „Tu operator od razu widzi serię domową lub wyjazdową.” Wybierz klub w filtrze, następnie wróć do wszystkich drużyn.
4. **Eksport.** Kliknij **Eksport CSV** i otwórz terminarz.csv. Pokaż kolumny Kolejka, Gospodarz, Gość, Wybory TV oraz wiersz z poprawionym meczem. Dla tej ligi jest 28 meczów plus nagłówek. W razie problemu z arkuszem użyj edytora tekstu. Wróć do PDF i przejdź na stronę 12.

## 12 · 8:00–8:35 · K32, 20 pkt

Pokaż polecenie serwera i otwórz fragment kodu z końca slajdu. „Season opisuje terminarz, hard_search szuka rozwiązania, Quality ocenia jego jakość, a check.py osobno sprawdza mecze. Zobaczmy, jak można rozszerzyć model. Dla K15 rejestrujemy forbidden_match w HARD. W add_inputs liczba spotkań danej pary w zakazanej kolejce ma wynosić zero. Przełącznik g łączy warunek z ID, więc umiemy wskazać go w raporcie. Dodajemy kontrolę wyniku i test. Opis działania jest w docs/ALGORYTM.md, uruchomienie w README, licencja MIT w LICENSE.”

Jeśli jest czas, pokaż też test_mirror_home_forbidden_and_match_ban w test_solver.py. Przy rozszerzaniu reguł sprawdź również ścieżki konstrukcyjne i naprawę sezonu.

## 13 · 8:35–9:10 · K33, 15 pkt

Pokaż zapis przebiegu **prezentacja/K33.txt**. „Jedno polecenie odtwarza pięć kontroli. Rewanż musi zmienić gospodarza. Pełny program ma zwrócić dokładnie cztery transmisje bez B1. Przy zerowym czasie oczekujemy UNKNOWN. Z ziarna 2026 tworzymy 30 lig i w każdej przesuwamy jeden mecz, żeby wymusić konflikt. Wszystkie 60 odpowiedzi przeszło walidator PZPN. Dla K3 sprawdzamy też, czy proces kończy się w 10 sekund i uzyskuje dokładnie 66 przerw.”

Limit 10 s dotyczy lokalnej kontroli regresji z ziarnem 45 i budżetem solvera 5 s. Oficjalny limit K3 wynosi 20 s. Ostatnie dwie kontrole mają własne dane syntetyczne. Ziarno odtwarza wejście, czas może się zmieniać.

## 14 · 9:10–9:30 · Zakończenie

„Przeszliśmy 45 z 45 testów jawnych. Na treningowym API mamy 195 na 195 punktów. To dwa osobne pomiary. Dla operatora najważniejsze jest to, że po rozmowie z telewizją może wskazać konflikt, sprawdzić zmianę i przekazać klubom poprawiony terminarz.”

Zatrzymaj się na stronie 14. Raporty są w reports/public-stage2.json i reports/api-stage2.json. Wynik ukryty i punkty jury pozostają otwarte.

## Materiały do pytań i wariant krótki

- **15–16** pokazują konflikt i macierz, jeśli trzeba zrestartować panel. Przygotuj też CSV z próby. Wróć do działania na żywo, bo jury ocenia aplikację.
- **17** pokazuje 300 symulacji zamknięcia stadionu z zachowaniem terminu TV. Gdy pierwsza zamiana gospodarza łamie limit serii, odpowiedź z dwiema zmianami jest optymalna. Uruchom `python verify_closures.py`.
- **18** rozszerza dowód o przerwach na 16 klubów. Dla jednej rundy bez pauz dolna granica to 14.
- **19** przedstawia K23. Zamrażamy rozegrane kolejki i poprzednie ustalenia TV. Zmieniona para kosztuje jeden punkt nawet po zmianie terminu i gospodarza. Wcześniejszy pomiar z reports/k23-first.csv dla ziarna 45 pokazał 24 → 13 w cztery sekundy. To historyczny przykład działania silnika, nie gwarancja dla każdego uruchomienia. Panel obsługuje do 20 klubów.
- **20** opisuje K3. Sprawdzamy przypisanie klubów do wzoru kołowego, potem próbujemy indywidualnych limitów przerw. W reports/k3-adaptive.csv porównano wyłącznie pierwsze wyniki bounded_start dla 52 syntetycznych lig. Mniej przerw w 36 ligach i remis w 16.
- **5 minut** — 20 s na slajdy 1–2, 35 s na 3–4, 45 s na 6–8, 30 s na 9, 2 minuty na panel i 50 s na slajdy 12–14.
- **Kompilacja** — z katalogu prezentacja uruchom dwukrotnie `pdflatex Kolejka.tex`. W archiwum do Overleaf plik główny to Kolejka.tex, kompilator pdfLaTeX.
