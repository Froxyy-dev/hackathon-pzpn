# LockedIn · Solver terminarza PZPN

## Jak czytać kod

**Zacznij od [`planning.py → solve()`](kolejka/planning.py#L23).** To główna funkcja solvera. Wybiera jedną z dwóch ścieżek.

- [`schedule_season()`](kolejka/planning.py#L52) układa nowy sezon. Reguły CP-SAT dodaje [`Season.add_inputs()`](kolejka/model.py#L70).
- [`repair()`](kolejka/repairs.py#L232) naprawia terminarz w trakcie sezonu.

**Uruchomienie z terminala** · [`solver.py`](solver.py#L7) wywołuje [`cli.main()`](kolejka/cli.py#L16), która czyta JSON, uruchamia `solve()` i zapisuje wynik.

**Weryfikacja** · [`check.validate()`](check.py#L7) niezależnie sprawdza poprawność terminarza.

## Uruchomienie i testy

Uruchom w katalogu z tym README. Wymagany [uv](https://docs.astral.sh/uv/).

```sh
./run --input examples/base.json --output out/base.json
./run test
```

**Docker** · `docker build -t kolejka .` · [Test kontenera](docs/START.md#kontener-dla-jury)

**K32** · [Dockerfile](Dockerfile) · [Uruchomienie i diagnostyka](docs/START.md) · [Dodanie reguły](docs/ALGORYTM.md#jak-dodać-regułę-na-przykładzie-k15) · [MIT](LICENSE)

**K33** · [Testy](tests/) · [Kryteria zaliczenia](docs/TESTY.md)

**Zadania jawne** · [45 odpowiedzi](results/) · [Raport 195/195](report.json) · `./run verify`
