# Kolejka · LockedIn

**Hackathon PZPN Innovation Hub, 11–13 grudnia 2026.** Kolejka układa terminarz piłkarski z uwzględnieniem transmisji, bezpieczeństwa i serii dom–wyjazd. Gdy warunki się wykluczają, wskazuje ich identyfikatory. W panelu operator może sprawdzić zmianę decyzji TV i wyeksportować sezon do CSV.

[**Kontekst i decyzje zespołu**](KONTEKST.md) · [Algorytm](docs/ALGORYTM.md) · [Pokaz](docs/DEMO.md) · [Literatura](docs/Literatura.md)

| Co sprawdziliśmy | Wynik | Dane |
|---|---:|---|
| Testy jawne, walidator jury etap 2 | 45/45, w tym 5/5 bazowych | [Ocena lokalna](reports/public-stage2.json) |
| Treningowe API PZPN | **85/85 · 195/195 pkt** | [Stan zespołu z API](reports/api-stage2.json) |
| Etap 1 · zmiany nazw, identyfikatorów i kolejności | 195/195 z pełną oceną | [Log](reports/shuffle.log) |

Na ostateczną ocenę składają się testy ukryte i do 55 pkt za aplikację, kod, dokumentację i testy. Wynik z API ma charakter treningowy.

![Terminarz w panelu operatora](docs/screens/operator.png)

W etapie 2 solver minimalizuje przerwy (K3), uwzględnia pauzy (K4) i naprawia terminarz po zmianach w trakcie sezonu (K23). Zachowuje rozegrane mecze i minimalizuje liczbę par, którym zmieniono kolejkę lub gospodarza. API pokazuje najlepsze wyniki z prób. Jeden test K3 osiągnął pełną ocenę po ponowieniu. Kolejność danych może wpłynąć na jakość osiągniętą w limicie czasu.

## Jak czytać kod solvera

Zacznij od [`solve()`](solver/planning.py#L21). Funkcja zwraca ostatnią zapisaną odpowiedź. Kiedy znajdzie się lepszy plan, `on_result` pozwala go od razu zapisać. [Mapa pakietu](solver/README.md) opisuje moduły i zmienne modelu.

| Pytanie | Gdzie zajrzeć |
|---|---|
| Jak para klubów dostaje termin i gospodarza? | [`Season`](solver/model.py#L10) buduje zmienne, [`add_inputs`](solver/model.py#L69) dodaje wymagania z JSON. |
| Co dzieje się po nieudanej próbie? | [`schedule_season`](solver/planning.py#L46) przechodzi od konstrukcji do pełnego modelu. [`hard_search`](solver/model.py#L146) sprawdza wykonalność i redukuje konflikt. |
| Jak minimalizujemy serie dom–dom i wyjazd–wyjazd w K3? | [`solve_k3`](solver/planning.py#L201) wybiera sposób szukania planu. [K3Quality](solver/k3.py) nakłada limity przerw. [`Quality.consider`](solver/quality.py#L30) sprawdza, czy nowy wynik jest lepszy. |
| Jak przydzielamy pauzy w K4? | [`restricted_schedule`](solver/matchings.py#L228) traktuje pauzę jako mecz z dodatkowym klubem. Pełny model ma osobne zmienne pauz. |
| Jak chronimy rozegrane mecze w K23? | [`repair`](solver/repairs.py#L272) zamraża historię i liczy zmiany w przyszłych kolejkach. |

[Opis modelu z przykładem transmisji TV](docs/ALGORYTM.md) · [Weryfikacja i ograniczenia wyników](docs/TESTY.md)

## Interaktywny terminarz

[Lokalne demo](http://127.0.0.1:8765/) pokazuje sezon po wycofaniu Lecha. Porównaj 13. kolejkę przed zmianami i po nich albo wybierz **Bonus**, żeby zobaczyć wszystkie osiem zmian i uzasadnienie minimum. Publikacja na GitHub Pages jest wyłączona.

Po uruchomieniu lokalnym przycisk **Ułóż terminarz** pozwala przeliczyć przykłady i własne pliki z listą `teams`. Osobny [panel decyzji TV](http://127.0.0.1:8765/classic) umożliwia edycję warunków oraz sprawdzanie proponowanych korekt.

## Pierwsze uruchomienie

Polecenia wykonuj w katalogu `LockedIn-PZPN-repo`. Sprawdziliśmy Python 3.12. Instalacja zależności wymaga dostępu do pakietów. Solver i panel po instalacji działają lokalnie, bez klucza i bez internetu.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

Otwórz [127.0.0.1:8765](http://127.0.0.1:8765). Żeby użyć innego portu, uruchom `python server.py --port 8080`. Do zatrzymania użyj Ctrl+C. Na Windows można utworzyć środowisko przez `py -3.12 -m venv .venv` i aktywować je w PowerShell przez `.\.venv\Scripts\Activate.ps1`.

## Jedno polecenie dla jury

```bash
python solver.py --input examples/quality.json --output out/quality.json
```

Pliki wejściowe i wyjściowe to JSON w UTF-8. Kontrola gotowego terminarza i oddzielny przykład sprzeczności działają tak

```bash
python check.py examples/quality.json out/quality.json
python solver.py --input examples/conflict.json --output out/conflict.json
python solver.py --input examples/odd7.json --output out/odd7.json
```

`check.py` sprawdza terminarze `FEASIBLE`. Do oceny sprzeczności na testach jawnych służy walidator jury. [Przykłady](examples/) i [przykładowe wyniki](sample-results/) mają te same nazwy plików. W przypadku `base.json` pole `scored` jest pominięte, więc program kończy po znalezieniu poprawnego terminarza. Klasyczny panel domyślnie włącza minimalizację przerw.

## Sprawdzenie rozwiązania offline

Wersja z GitHuba nie zawiera paczki organizatora ani katalogu wygenerowanych odpowiedzi. Do testów z walidatorem rozpakuj etap 2 w lokalnym katalogu `pzpn2026/`, tak aby zawierał `validator/` oraz `tests/`. Wariant `--full` tworzy odpowiedzi od zera. Jeżeli chcesz korzystać także z wariantu skróconego, najpierw wygeneruj lokalne wyniki poleceniem `python batch.py pzpn2026/tests results`.

```bash
python verify.py --full
```

Pełna kontrola uruchamia testy jednostkowe, porównanie z pełnym przeglądem dla czterech drużyn, 60 nowych testów, ponowne obliczenie i ocenę 45 publicznych instancji oraz 225 permutacji. Zapisuje nowe wyniki w osobnym katalogu pod `out/`. Bez `--full` korzysta z lokalnych odpowiedzi jawnych i pomija permutacje. Obie wersje zgłaszają błąd przy spadku względem punktacji bazowej projektu.

Do szybkiej kontroli samych zapisanych wyników wystarczy standardowa biblioteka Pythona i lokalny walidator

```bash
python score_public.py pzpn2026 results
```

Każdy krok można wykonać osobno

```bash
python -m unittest -v
python verify_small.py
python verify_fresh.py --seed 2026
python batch.py pzpn2026/tests out/public
python score_public.py pzpn2026 out/public --report out/report.json
python shuffle_tests.py pzpn2026 --seeds 5
```

Weryfikacja pojedynczej odpowiedzi oryginalnym programem jury z katalogu głównego

```bash
(cd pzpn2026 && python -m validator --input tests/L5/L5_02.input.json --output ../results/L5/L5_02.output.json --expected tests/L5/L5_02.expected.json)
```

## Docker

Obraz zawiera zależności, pakiet `solver/` i pliki `solver.py` oraz `check.py`. Katalogi z odpowiedziami i narzędzia sieciowe są wyłączone z kontekstu budowania. Przykład dla Linuksa wymaga zapisu w katalogu wyjściowym dla UID 10000. Polecenie `setfacl` pochodzi z pakietu `acl`.

```bash
docker build -t kolejka .
mkdir -p out/docker
setfacl -m u:10000:rwx out/docker
docker run --rm --network none --cpus 2 --memory 1g --pids-limit 128 --user 10000:10000 \
  -v "$PWD/examples:/in:ro" -v "$PWD/out/docker:/out" kolejka \
  --input /in/league16.json --output /out/league16.json
python check.py examples/league16.json out/docker/league16.json
```

Podstawowy budżet CLI wraz z importami wynosi 9,1 s dla maksymalnie ośmiu drużyn dla etapu 1, 18,5 s dla K3 i K4, 17 s dla K23 oraz 55 s dla pozostałych większych lig. `--seconds` zmienia go do prób lokalnych. Wynik jest zapisywany atomowo. W środowisku przygotowania paczki sprawdziliśmy procesy Pythona. Uruchomienie samego obrazu Docker pozostaje do potwierdzenia.

## Gdzie zajrzeć

| Ścieżka | Rola |
|---|---|
| [KONTEKST.md](KONTEKST.md) | Stan prac, decyzje, zakres i pomysły na kolejne iteracje |
| [solver/](solver/), [check.py](check.py) | Model CP-SAT, dowodzenie sprzeczności, niezależna kontrola terminarzy |
| [web/](web/), [server.py](server.py), [index.html](index.html) | Lokalny panel operatora, sugestie korekt i CSV |
| `pzpn2026/` | Oryginalny pakiet PZPN po rozpakowaniu, w tym indeks testów |
| [reports/](reports/), `results/` | Raporty i lokalnie wygenerowane wyniki |
| [docs/API.md](docs/API.md) | Odczyt stanu oraz opcjonalne wysyłanie wyników do jury |
| [docs/TESTY.md](docs/TESTY.md) | Metody weryfikacji, wyniki i granice wniosków |

Kod zespołu jest udostępniony na [licencji MIT](LICENSE). Biblioteka Google OR-Tools ma licencję Apache 2.0. Oryginalne materiały PZPN w `pzpn2026/` i zdjęcia z wydarzenia pochodzą spoza projektu. Licencja MIT zespołu ich nie obejmuje.
