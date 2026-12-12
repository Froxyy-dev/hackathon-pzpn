# Trudne testy etapu 2

Z katalogu projektu, z lokalnym pakietem PZPN i zależnościami projektu, uruchom:

```bash
python hard_cases.py
python feed_cases.py
python rank_cases.py
python pack_cases.py --count 5 --diverse
```

Wyniki są w `out/challenge/`. Plik `mix-5.zip` zawiera sam zestaw testów. `mix-5.csv` opisuje pomiary wewnętrzne. Bez `--diverse` powstaje `top-5.zip` według malejącej trudności. Zastąp 5 dowolnym dodatnim X. Eksporter odmawia, gdy zabraknie zweryfikowanych przypadków. Bez `--count` wybiera wszystkie dopuszczone przypadki.

Archiwum odtwarza układ jawnego pakietu etapu 2. Zawiera własny `pzpn2026/tests/index.json` i pary `.input.json` oraz `.expected.json` we właściwych katalogach. Rozpakuj osobno, żeby zachować oryginalny indeks. Numeracja zaczyna się od 03 w każdej kategorii. Zmienia ją `--start`. Przed zapisem program ponownie otwiera ZIP i ocenia referencje walidatorem PZPN.

## Pomiar

Przesiew trwa do 3 sekund na wersję, wraz ze startem interpretera. `old` oznacza tag solver-v1, `current` kod z chwili pomiaru. Limit czasu może zatrzymać proces po zapisaniu poprawnej odpowiedzi. Każdy pomiar obejmuje jeden przebieg. Obciążenie komputera i czas wyszukiwania wpływają na wynik. Pomiar lokalny nie odtwarza limitów pamięci ani CPU jury.

Trudność 0–100 to średnia dwóch ocen. Wersja dostaje do 20 za zużyty ułamek czasu. Do tego dochodzi 70 za brak poprawnej odpowiedzi albo 80 za fałszywą sprzeczność. Przy poprawnej odpowiedzi dochodzi do 60 za względną stratę jakości. W K3 i K23 jest to 60 × (X − najlepszy) / max(1, X), gdzie najlepszy uwzględnia obie wersje i konstrukcję generatora w danym przebiegu. K4 ocenia poprawność. Wariant różnorodny zachowuje lidera i dobiera po jednym teście z każdej dostępnej kategorii. Następnie wybiera po jednym przykładzie z każdej rodziny przed kolejną turą. Różne rozmiary bloku i liczby transmisji w jednej rodzinie liczą się razem. Selekcja działa po sprawdzeniu wykonalności i kalibracji.

Dla limitu 20 s uruchom `python rank_cases.py --full`, potem `python pack_cases.py --full --count 5`. Pliki z prefiksem full- są oddzielne. Podczas ponownego skanowania poprzedni pomiar tego samego wejścia i budżetu pozostaje w rankingu do czasu zastąpienia. W CSV oznacza go kolumna „oczekuje na odświeżenie”. Zmiana kodu unieważnia pamięć pomiarów danej wersji.

Wartości B i T w eksporcie K3 i K23 to największy i najmniejszy zweryfikowany koszt wśród konstrukcji oraz dostępnych rozwiązań z obu budżetów. Przy jednym koszcie test czeka na kalibrację. To propozycje dla jury bez dowodu optymalności. Dla K23 sprawdzamy też poprzedni terminarz i rzeczywistą kolizję zamknięcia stadionu. Opcja `--conflicts` dopuszcza dodatkowo sprzeczne K4 po weryfikacji dowodu o pauzach lub liczbie dostępnych par.

## Praca równoległa

W trzech procesach uruchom poniższe polecenia. Nowe serie powinny mieć własny zakres ziaren.

```bash
python feed_cases.py --start 93000 --count 500
python rank_cases.py --watch
python watch_cases.py
```

Generator przekazuje przypadki po błędzie, po oczekiwaniu co najmniej 1,5 s na pierwszy plan, przy stracie względem konstrukcji lub poprawie o co najmniej 10 zmian. Inne generatory mogą wywołać `feed_cases.enqueue` ze sprawdzonym terminarzem. Ranking odczytuje nowe katalogi co 5 sekund po zakończeniu bieżącego skanu. Eksporter odświeża top-all, top-5 i mix-5 co 20 sekund po zmianie pomiarów. Procesy obserwujące działają do zatrzymania. Żaden skrypt nie wysyła testów.

## Eksport po zmianie solvera

Polecenie `python pack_cases.py --full --current --diverse --count 5` wybiera wyłącznie pełne pomiary bieżącego kodu pakietu `solver/` oraz plików `solver.py` i `check.py` bez oczekującego odświeżenia. Nazwa pliku zawiera pierwsze 12 znaków skrótu kodu. Przy aktywnym `python rank_cases.py --full --watch` i `python watch_cases.py` powstają automatycznie zestaw wszystkich takich przypadków i różnorodny zestaw pięciu, kiedy jest ich wystarczająco dużo. Kalibracja B i T nadal korzysta z całej historii. Dokładnie wybrane archiwum można porównać poleceniem `python verify_pack.py ścieżka.zip > porownanie.csv`.
