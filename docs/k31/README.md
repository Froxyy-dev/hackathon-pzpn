# K31 · Sprawdzenie aplikacji operatora

Z katalogu głównego uruchom `./demo/run` i otwórz [panel operatora](http://127.0.0.1:8765/classic). W aplikacji tę samą stronę otwiera **Narzędzia → Własna liga · JSON**. Do tych czynności wystarcza lokalny solver. Możesz użyć pliku jury przez **Wczytaj JSON**.

Poniższy przebieg odtworzono w Firefoksie na [przykładzie ośmiu drużyn](../../solver/examples/base.json). Każdy wiersz odpowiada jednemu kryterium za 5 punktów.

| Kryterium | Czynność | Co sprawdzić |
|---|---|---|
| Wybór TV | Wybierz **Przykład z karty**, Polonia i Gornik, kolejka 1, dowolny gospodarz. Kliknij **Dodaj i przelicz**. | [Terminarz](terminarz.png) ma 28 spotkań. Przy tej parze w K1 jest znacznik TV. |
| Terminarz i macierz | Przełącz na **Macierz dom–wyjazd**. Wybierz klub z listy, potem przywróć wszystkie. | [Macierz](macierz.png) ma 8 wierszy i 7 kolejek. D oznacza dom, W wyjazd, podkreślenie oznacza powtórzenie roli. |
| Eksport | Kliknij **Eksport CSV** przed uruchomieniem sprzecznego przykładu. | [Plik z próby](terminarz.csv) zawiera nagłówek i 28 meczów. Polonia i Gornik grają w K1 z oznaczeniem TV3. |
| Raport sprzeczności | Kliknij **Pokaż sprzeczność**, przeczytaj przyczynę, następnie **Zastosuj i przelicz**. | [Raport](konflikt.png) wskazuje TV1–TV4. W K1 zostają Polonia i Gornik, a ich spotkanie przypięto do K5. Po korekcie wraca pełny terminarz. |

Ostatni krok wczytuje [osobny zestaw warunków](../../solver/examples/conflict.json). Solver może zaproponować inną poprawną korektę. Zrzuty i CSV pochodzą z jednego przebiegu.

[Prezentacja PDF](../../demo/prezentacja/Prezentacja.pdf) · [Kadry z aplikacji](../../demo/prezentacja/Kadry.pdf) · [Instrukcja demo](../../demo/README.md)
