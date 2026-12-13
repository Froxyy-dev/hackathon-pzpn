# Uruchomienie i diagnostyka solvera

Wszystkie polecenia wykonaj w katalogu zawierającym plik `solver.py`. Kod obliczeniowy używa OR-Tools CP-SAT i NumPy. Nie wymaga połączenia z API, klucza ani aplikacji operatora.

## Jedno polecenie

Na Linuksie lub macOS z [uv](https://docs.astral.sh/uv/) uruchom

```sh
./run --input examples/base.json --output out/base.json
```

Powstanie plik UTF-8 ze statusem `FEASIBLE` i 28 meczami w siedmiu kolejkach. Katalog wyniku powstaje automatycznie. Kontrolę poprawności wykonasz poleceniem `python3 check.py examples/base.json out/base.json`. Dla przykładu z konfliktem użyj `./run --input examples/conflict.json --output out/conflict.json`. Oczekiwany konflikt obejmuje TV1–TV4.

Skrypt [run](../run) dobiera Python 3.12 i instaluje brakujące zależności w pamięci podręcznej uv. W gotowym środowisku Python 3.12 wystarczy raz wykonać `python -m pip install -r requirements.txt`, a następnie używać programu bez uv i bez sieci.

```sh
python solver.py --input examples/base.json --output out/base.json
```

## Kontener dla jury

Na Linuksie z Dockerem, Pythonem 3 i GNU `timeout` uruchom **`./test-container`**. [Skrypt](../test-container) buduje obraz i wywołuje jego punkt wejścia bez sieci, z UID 10000, 2 CPU, 1 GB pamięci, limitem 128 procesów i systemem plików tylko do odczytu. Sprawdza plan 28 meczów i konflikt TV1–TV4. Katalog wyników w teście lokalnym nie narzuca limitu 4 MB.

Kontekstem budowania jest katalog `solver/`. [Dockerfile](../Dockerfile) instaluje [zależności](../requirements.txt) podczas budowy. [Lista plików](../.dockerignore) ogranicza kontekst do programu i plików budowania. Obraz nie zawiera przykładów, testów, odpowiedzi ani serwera.

```sh
docker build -t kolejka .
```

Przykład dla ligi ośmiu drużyn na Linuksie z narzędziem `setfacl`

```sh
mkdir -p out/docker && setfacl -m u:10000:rwx out/docker
docker run --rm --network none --read-only --user 10000:10000 \
  --cpus 2 --memory 1g --pids-limit 128 --tmpfs /tmp:rw,size=64m \
  -v "$PWD/examples:/input:ro" -v "$PWD/out/docker:/output:rw" kolejka \
  --input /input/base.json --output /output/base.json
```

Własny katalog wyjściowy musi być zapisywalny przez UID 10000. Powyższy przykład udostępnia do zapisu wyłącznie wydzielony katalog wyników i tymczasowy system plików. Jury ogranicza katalog wyników do 4 MB i mierzy czas procesu od startu. Limity to 20 s dla K3, K4 i K23, 10 s dla pozostałych lig ośmiu drużyn i 60 s w pozostałych testach. Funkcja `time_budget` zostawia margines na start i zapis.

## Testy i wyniki

W głównym repozytorium po zmianach w katalogu solvera GitHub Actions uruchamia test kontenera, a potem testy własne w tym samym obrazie. Pliki testów i przykładów są montowane tylko do odczytu. Obraz nie zawiera kluczy ani aplikacji demo.

| Polecenie | Zakres |
|---|---|
| `./run test` | Testy własne K33, bez pobierania danych PZPN. Odpowiednik w gotowym środowisku to `python -m unittest discover -s tests -v`. |
| `./run verify` | Walidacja plików z [results/](../results/) bez uruchamiania solvera. |
| `./run public` | Przeliczenie 45 wejść w osobnych procesach i ocena nowych wyników w `out/public/`. |

Dwa ostatnie polecenia pobierają [pakiet etapu 2](https://hackathon-api.laczynaspilka.pl/pzpn2026-pakiet.zip) i sprawdzają SHA-256 przed użyciem walidatora. Z lokalnym ZIP-em użyj `PZPN_ZIP=/ścieżka/pakiet.zip ./run verify` lub `PZPN_ZIP=/ścieżka/pakiet.zip ./run public`. Gdy masz rozpakowany pakiet i Python 3.12, wystarczy `python score_public.py /ścieżka/pzpn2026 results`.

[Raport](../report.json) obejmuje wszystkie 45 wyników z [results/](../results/), w tym pięć kwalifikacyjnych. Osiągnięto 195/195 punktów na danych jawnych. [Opis testów K33](../docs/TESTY.md) podaje ziarna oraz kryteria zaliczenia.

## Jak czytać kod

| Pytanie | Gdzie zajrzeć |
|---|---|
| Jak uruchamiany jest solver? | [solver.py](../solver.py) wywołuje [cli.py](../kolejka/cli.py). Plik tymczasowy powstaje obok wyniku, a `os.replace` atomowo zastępuje poprzednią odpowiedź. |
| Skąd wiadomo, jaki model uruchomić? | [planning.py](../kolejka/planning.py) czyta `mode` i `scored`, wybiera konstrukcję oraz uruchamia pełny model, gdy konstrukcja zawodzi. |
| Które warunki są sprzeczne? | [model.py](../kolejka/model.py) zawiera `Season.add_inputs` i `hard_search`. [conflicts.py](../kolejka/conflicts.py) sprawdza warunki konieczne. |
| Jak oceniany jest terminarz? | [check.py](../check.py) odtwarza mecze niezależnie od CP-SAT. [quality.py](../kolejka/quality.py) porównuje plany i zapisuje poprawę. |
| Gdzie są duże ligi? | [k3.py](../kolejka/k3.py) ogranicza przerwy, [matchings.py](../kolejka/matchings.py) uzgadnia terminy z pauzami, [repairs.py](../kolejka/repairs.py) naprawia sezon w trakcie rozgrywek. |

[Model matematyczny, ścieżki obliczeń i przykład dodania reguły](../docs/ALGORYTM.md) · [Licencja MIT](../LICENSE)

## Diagnostyka

- Błędny JSON daje komunikat na standardowym wyjściu błędów z numerem wiersza i kolumny. Sprawdź też uprawnienia katalogu wyniku. Wejście i wynik muszą być różnymi plikami.
- [Kontrola wejścia](../kolejka/input_checks.py) sprawdza m.in. listę drużyn, typy pól i numery kolejek. Przykładowo błędna kolejka wyboru TV o ID T7 daje `INVALID_INPUT` z opisem `tv_picks[T7]` i zakresem numerów.
- `INVALID_INPUT` występuje m.in. dla nieparzystej ligi bez zgody na pauzy. Podaj `allow_byes=true`, jeśli regulamin je dopuszcza.
- `INFEASIBLE_PROVEN` oznacza udowodnioną sprzeczność. Porównaj identyfikatory z pola `conflict` z regułami wejściowymi. Przy krótkim limicie zbiór może zawierać zbędne ID.
- `UNKNOWN` oznacza brak rozstrzygnięcia. Sprawdź limit i zgodność trybu z kartą. Przykład odtwarzający wyczerpanie czasu to `./run --input examples/base.json --output out/timeout.json --seconds 0`.
- `check.py` służy wyłącznie do sprawdzania terminarzy `FEASIBLE`. Do oceny statusów, konfliktów oraz punktacji na zadaniach jawnych służy `./run verify`.
