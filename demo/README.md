# Demo operatora ligi · K31

Z głównego katalogu repozytorium wykonaj `./demo/run`. Wymaga [uv](https://docs.astral.sh/uv/). Jeśli masz już Python 3.12 z zależnościami solvera, możesz użyć `python demo/server.py`. Serwer nasłuchuje tylko na `127.0.0.1`. Inny port wybierzesz przez `./demo/run --port 8080`. Zatrzymasz go przez Ctrl+C.

**[Panel TV i macierz](http://127.0.0.1:8765/classic)** służy do pokazu K31. [Strona główna](http://127.0.0.1:8765/) zawiera też widok sezonu i przykład bonusowy z ośmioma zmianami po wycofaniu klubu. Bonus jest osobnym przykładem w aplikacji.

## Pokaz do 10 minut

Otwórz [prezentację](prezentacja/Kolejka-pokaz.pdf) oraz panel. Jeśli jury podaje własne dane, wczytaj je przez **Wczytaj JSON**. Poniżej przykładowy przebieg dla danych z karty.

| Czas | Co pokazać |
|---|---|
| 0–4 min | Slajdy z grafem, kodowaniem transmisji w CP-SAT i rozpoznawaniem konfliktu. |
| 4–5 min | **Wybór TV · 5 pkt.** Wybierz „Przykład z karty”, dodaj Polonia – Gornik w pierwszej kolejce i kliknij „Dodaj i przelicz”. Sprawdź oznaczenie TV3. |
| 5–6 min | **Sprzeczność · 5 pkt.** Kliknij „Pokaż sprzeczność”. TV1–TV3 zostawiają dwa wolne kluby, których spotkanie przypięto do piątej kolejki. Odczytaj raport i wybierz „Zastosuj i przelicz”. |
| 6–7 min | **Terminarz i macierz · 5 pkt.** Przełącz widok na „Macierz dom–wyjazd”. Pokaż serię jednego klubu i wróć do terminarza. |
| 7–8 min | **Eksport · 5 pkt.** Kliknij „Eksport CSV”. Plik zawiera wszystkie mecze, gospodarzy, gości i oznaczenia TV. |
| 8–10 min | Wróć do slajdów K32 i K33. Pokaż [przykład dodania reguły](../solver/docs/ALGORYTM.md) oraz [testy i kryteria zaliczenia](../solver/docs/TESTY.md). |

[Terminarz](docs/screens/operator.png) · [Raport](docs/screens/conflict.png) · [Macierz](docs/screens/matrix.png) · [Widok mobilny](docs/screens/mobile.png)

## Granica aplikacji

[server.py](server.py) obsługuje formularze i wywołuje `solve` z sąsiedniego [katalogu solvera](../solver/). Panel ma krótszy czas na obliczenia niż CLI, więc jakość planów może się różnić. Serwer sprawdza proponowaną korektę na pełnym sezonie, zanim pokaże ją operatorowi. Aplikacja nie trafia do obrazu ocenianego przez jury.

Kod aplikacji jest na [licencji MIT](LICENSE). Pliki fontów mają własne licencje [Barlow Condensed](web/barlow-condensed-LICENSE.txt) i [Inter](web/inter-LICENSE.txt).
