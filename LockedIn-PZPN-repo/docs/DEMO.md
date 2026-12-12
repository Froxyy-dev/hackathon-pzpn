# Pokaz dla operatora ligi

**Pytanie na otwarcie**
„Telewizja chce jeszcze jednego meczu w piątej kolejce. Czy da się go dodać bez złamania zasad ligi? A jeśli nie, co możemy jej zaproponować?”

Uruchom `python server.py` i otwórz [panel decyzji TV](http://127.0.0.1:8765/classic). Na pokazie pierwszeństwo ma scenariusz jury. Poniższy przykład służy do próby i jako wariant rezerwowy.

## Wersja pięciominutowa

| Czas | Co zrobić na ekranie | Co pokazać jury |
|---|---|---|
| 0:00–0:45 | Wybierz „Przykład z karty”. Pokaż TV1 i TV2. | 8 drużyn, 28 spotkań. Dla TV2 ustalono gospodarza. |
| 0:45–1:25 | Dodaj Polonia – Gornik w pierwszej kolejce z dowolnym gospodarzem. Kliknij „Dodaj i przelicz”. | Pokaż nowy mecz w terminarzu i oznaczenie transmisji. |
| 1:25–2:35 | Kliknij „Pokaż sprzeczność”. Odczytaj wyjaśnienie i identyfikatory TV1–TV4. | Trzy transmisje zostawiły tylko dwa wolne kluby. Obowiązek ich gry w piątej kolejce powoduje konflikt. B1 jest niezależne. |
| 2:35–3:15 | Wybierz „Zastosuj i przelicz”. Gdy brakuje propozycji, usuń TV4 i przelicz. | Program sprawdził istnienie całego sezonu po proponowanej zmianie. Operator podejmuje decyzję. |
| 3:15–4:05 | Otwórz „Macierz dom–wyjazd”, przefiltruj jeden zespół i wskaż dwie kolejne takie same role. | D oznacza dom, W oznacza wyjazd. Podkreślenie wskazuje przerwę w naprzemienności. |
| 4:05–4:45 | Wybierz „Liga 16”, przejdź do terminarza, porównaj kolejki 1 i 16. Kliknij „Eksport CSV” i otwórz plik. | 30 kolejek, 240 meczów. Te same pary w rewanżach grają z zamianą gospodarzy. |
| 4:45–5:00 | Podsumuj wynik automatycznych testów. | 73/73 w API treningowym i 39/39 na jawnych. Ocenę finałową wystawi jury. |

Przy dłuższym pokazie wczytaj plik jury przez „Wczytaj JSON”, wskaż jeden warunek z danych i pokaż jego konsekwencje w macierzy. „Zapisz dane” pobiera ustawienia wejściowe. „Eksport CSV” zapisuje cały terminarz, również przy zawężonym filtrze. Plik ma kodowanie UTF-8 z BOM i średnik jako separator.

## Co punktuje jury

- **K31, po 5 pkt** za dodanie wyboru TV z przeliczeniem, czytelne wyjaśnienie konfliktu, terminarz z macierzą oraz eksport CSV lub XLSX. Aplikacja oferuje CSV.
- **K32, 4 + 3 + 3 pkt** za uruchomienie według instrukcji, kod z własnymi testami oraz opis rozwiązania i licencję. Warto mieć otwarte [README](../README.md), [testy](../test_solver.py), [algorytm](ALGORYTM.md) i [MIT](../LICENSE).

## Materiały na wypadek problemów z ekranem

[Terminarz](screens/operator.png) · [Macierz](screens/matrix.png) · [Widok na telefonie](screens/mobile.png)

![Przykład raportu sprzeczności i sprawdzonej zmiany](screens/conflict.png)

## Odpowiedzi na typowe pytania

**Skąd wiemy, że się nie da?** CP-SAT musi wykazać niewykonalność pełnego modelu. Następnie ponownie rozwiązujemy mniejsze zbiory warunków. Sam upływ czasu kończy się `UNKNOWN`, jeśli nie udało się wcześniej niczego rozstrzygnąć.

**Czy zmiana jest najmniejsza?** Pokazujemy sprawdzoną zmianę jednego wyboru telewizji, jeśli uda się ją znaleźć. Pozostałe wybory TV są zachowane. Liczba przestawionych nieustalonych spotkań może być większa.

**Czy 14 przerw przy 16 drużynach to optimum?** Dla jednej rundy bez pauz tak. Tylko dwie drużyny mogą mieć różne ciągi idealnie naprzemienne. Dwie o takim samym ciągu nigdy nie mogłyby się spotkać. Pozostałe 14 musi mieć po przynajmniej jednej przerwie.

**Jak działa system bez internetu?** Obliczenia i widok działają lokalnie. Kontakt z API jest osobnym krokiem treningowym.
