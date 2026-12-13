# LockedIn · planowanie rozgrywek

Uruchom `./demo/run --show` z głównego katalogu repozytorium. W Firefoksie otworzą się dwa okna. Udostępniaj tylko [demo](http://127.0.0.1:8765/?show#0). W [pulpicie prezentera](http://127.0.0.1:8765/prezenter.html) włącz stoper. Oba okna muszą używać tego samego adresu i portu w jednym profilu przeglądarki.

## Pokaz w pięć minut

1. Zacznij od pytania, jak wybrać lepszy z dwóch poprawnych terminarzy.
2. Ustaw warunki sezonu w formularzu i czacie. Sprawdź terminarz oraz przerwy reprezentacyjne.
3. Dobierz pasma dla dwóch hitów i sprawdź warunek oświetlenia.
4. Porównaj dojazdy arbitrów i szacunkowe emisje.
5. Pokaż reakcję na dobrą formę Motoru i zmianę terminu spotkania.

[Scenariusz](prezentacja/Scenariusz.pdf) · [Kadry awaryjne](prezentacja/Kadry.pdf)

## Jak działa aplikacja

Stronę główną tworzą `index.html`, `public/` i `ui/`. Gotowy pakiet React jest w repozytorium. Po zmianie JSX uruchom `cd demo/ui && npm ci && npm run build` z katalogu repozytorium. Po zmianie tekstu wystąpienia uruchom `cd demo && python3 build.py` z zainstalowanymi ReportLab i fontami Lato.

Serwer obsługuje plan sezonu przez `planner.py` i klasę Season z `../solver/kolejka/model.py`. Formularz i parser działają bez klucza.

### Opcjonalny czat OpenAI

1. W katalogu głównym skopiuj [`.env.example`](../.env.example) jako `.env`, jeśli jeszcze go nie masz.
2. Uzupełnij `OPENAI_API_KEY` własnym kluczem. Pole `PZPN_API_KEY` możesz zostawić puste. Na Linuksie z Zenity można też użyć `python3 demo/configure-openai.py`.
3. Uruchom `./demo/run --show` lub odśwież otwartą stronę. W czacie sezonu sprawdź nazwę modelu.

Czat wysyła do OpenAI treść prośby i listę klubów. Test `python3 demo/check_demo.py` i używanie API mogą naliczać opłaty. Nie wysyłaj pliku `.env` innym osobom.

[Założenia i źródła danych](docs/scenariusz.md)

## Narzędzia poza pięciominutowym pokazem

Na dolnym pasku wybierz **Narzędzia**. Przycisk **Wróć do demo** lub Esc zamyka widok bez zmiany kroku prezentacji. Kopia sezonu jest tymczasowa. Zmiany w niej znikają po zamknięciu narzędzi.

- **Macierz dom–wyjazd** pokazuje 34 kolejki. Kliknięcie komórki otwiera mecze danej kolejki.
- **Terminarz i wybory TV** pozwala przypisać mecz do kolejki, przeliczyć plan i pobrać CSV z oznaczeniami transmisji.
- **Raport sprzeczności** pokazuje reguły wskazane przez solver. Przycisk „Pokaż sprzeczność” wprowadza dwa wykluczające się wymagania Motoru. Usuń jedno i przelicz.
- **Własna liga · JSON** otwiera [panel importu](http://127.0.0.1:8765/classic). Wczytaj plik jury lub wybierz przykład z karty. Ten panel działa na oddzielnym zestawie danych.

Dodatkowy [przykład wycofania klubu](http://127.0.0.1:8765/bonus) pozostaje dostępny pod własnym adresem.

## Granica aplikacji

[server.py](server.py) obsługuje formularze i wywołuje `solve` z sąsiedniego [katalogu solvera](../solver/). Panel ma krótszy czas na obliczenia niż CLI, więc jakość planów może się różnić. Serwer sprawdza proponowaną korektę na pełnym sezonie, zanim pokaże ją operatorowi. Aplikacja nie trafia do obrazu ocenianego przez jury.

Kod aplikacji jest na [licencji MIT](LICENSE). Pliki fontów mają własne licencje [Barlow Condensed](web/barlow-condensed-LICENSE.txt) i [Inter](web/inter-LICENSE.txt).
